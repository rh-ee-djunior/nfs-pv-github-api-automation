import base64
import csv
import os
import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

import requests


class GitHubApiError(RuntimeError):
    pass


@dataclass
class GitHubClient:
    token: str
    api_url: str = "https://api.github.com"

    @classmethod
    def from_env(cls):
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set")
        return cls(token=token)

    @property
    def headers(self):
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def request(self, method: str, path: str, **kwargs):
        url = path if path.startswith("http") else f"{self.api_url}{path}"
        response = requests.request(method, url, headers=self.headers, timeout=60, **kwargs)

        if response.status_code == 403 and "X-RateLimit-Remaining" in response.headers:
            remaining = response.headers.get("X-RateLimit-Remaining")
            if remaining == "0":
                reset = int(response.headers.get("X-RateLimit-Reset", "0"))
                sleep_for = max(1, reset - int(time.time()) + 2)
                print(f"Rate limit reached. Sleeping {sleep_for}s...")
                time.sleep(sleep_for)
                return self.request(method, path, **kwargs)

        if response.status_code >= 400:
            raise GitHubApiError(f"{method} {url} failed: {response.status_code} {response.text[:500]}")

        if response.status_code == 204:
            return None

        return response.json()

    def paginated(self, path: str, params: Optional[Dict] = None) -> Iterable[Dict]:
        params = dict(params or {})
        params.setdefault("per_page", 100)
        page = 1
        while True:
            params["page"] = page
            data = self.request("GET", path, params=params)
            if not data:
                break
            for item in data:
                yield item
            if len(data) < params["per_page"]:
                break
            page += 1

    def list_user_repos(self, owner: str) -> List[Dict]:
        return list(self.paginated(f"/users/{owner}/repos", params={"type": "all", "sort": "full_name"}))

    def get_repo(self, owner: str, repo: str) -> Dict:
        return self.request("GET", f"/repos/{owner}/{repo}")

    def get_tree_recursive(self, owner: str, repo: str, branch: str) -> List[Dict]:
        data = self.request("GET", f"/repos/{owner}/{repo}/git/trees/{branch}", params={"recursive": "1"})
        return data.get("tree", [])

    def get_file_content(self, owner: str, repo: str, path: str, ref: str) -> Dict:
        return self.request("GET", f"/repos/{owner}/{repo}/contents/{path}", params={"ref": ref})

    def decode_content(self, content_response: Dict) -> str:
        content = content_response["content"]
        encoding = content_response.get("encoding")
        if encoding != "base64":
            raise GitHubApiError(f"Unsupported content encoding: {encoding}")
        return base64.b64decode(content).decode("utf-8")

    def get_branch_sha(self, owner: str, repo: str, branch: str) -> str:
        ref = self.request("GET", f"/repos/{owner}/{repo}/git/ref/heads/{branch}")
        return ref["object"]["sha"]

    def create_branch(self, owner: str, repo: str, branch: str, source_sha: str):
        return self.request("POST", f"/repos/{owner}/{repo}/git/refs", json={
            "ref": f"refs/heads/{branch}",
            "sha": source_sha,
        })

    def update_file(self, owner: str, repo: str, path: str, branch: str, message: str, new_content: str, sha: str):
        encoded = base64.b64encode(new_content.encode("utf-8")).decode("ascii")
        return self.request("PUT", f"/repos/{owner}/{repo}/contents/{path}", json={
            "message": message,
            "content": encoded,
            "sha": sha,
            "branch": branch,
        })

    def create_pull_request(self, owner: str, repo: str, title: str, body: str, head: str, base: str):
        return self.request("POST", f"/repos/{owner}/{repo}/pulls", json={
            "title": title,
            "body": body,
            "head": head,
            "base": base,
        })


def write_csv(path: str, rows: List[Dict], fieldnames: List[str]):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def read_repo_csv(path: str) -> List[Dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
