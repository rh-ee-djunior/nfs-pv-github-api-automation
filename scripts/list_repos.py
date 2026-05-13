#!/usr/bin/env python3
import argparse

from github_api_client import GitHubClient, write_csv


def main():
    parser = argparse.ArgumentParser(description="List GitHub repositories for a user/owner.")
    parser.add_argument("--owner", required=True, help="GitHub owner/user, e.g. rh-ee-djunior")
    parser.add_argument("--out", default="inventory/repos.csv")
    parser.add_argument("--name-contains", default="", help="Optional filter by repository name substring")
    args = parser.parse_args()

    gh = GitHubClient.from_env()
    repos = gh.list_user_repos(args.owner)

    rows = []
    for repo in repos:
        name = repo["name"]
        if args.name_contains and args.name_contains not in name:
            continue
        rows.append({
            "owner": args.owner,
            "repo": name,
            "full_name": repo["full_name"],
            "default_branch": repo.get("default_branch") or "main",
            "private": repo.get("private", False),
            "archived": repo.get("archived", False),
            "html_url": repo.get("html_url", ""),
        })

    write_csv(args.out, rows, ["owner", "repo", "full_name", "default_branch", "private", "archived", "html_url"])
    print(f"Wrote {len(rows)} repositories to {args.out}")


if __name__ == "__main__":
    main()
