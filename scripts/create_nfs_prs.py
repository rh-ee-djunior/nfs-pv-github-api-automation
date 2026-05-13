#!/usr/bin/env python3
import argparse
import difflib
import re
import sys
from collections import defaultdict

import yaml

from github_api_client import GitHubApiError, GitHubClient, read_repo_csv


def contains_target_pv(text, old_nfs):
    try:
        docs = list(yaml.safe_load_all(text))
    except yaml.YAMLError:
        return False
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        if doc.get("kind") != "PersistentVolume":
            continue
        spec = doc.get("spec") or {}
        nfs = spec.get("nfs") or {}
        if nfs.get("server") == old_nfs:
            return True
    return False


def update_nfs_server_preserve_format(text, old_nfs, new_nfs):
    # Preserves the original YAML formatting by changing only scalar lines:
    # server: <old_nfs>
    pattern = re.compile(rf"^(\s*server:\s*)['\"]?{re.escape(old_nfs)}['\"]?\s*$", re.MULTILINE)
    return pattern.sub(rf"\g<1>{new_nfs}", text)


def diff_only_server_lines(old, new):
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    diff = list(difflib.unified_diff(old_lines, new_lines, fromfile="old", tofile="new"))
    changed = [line for line in diff if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]
    if not changed:
        return False
    return all(re.match(r"^[+-]\s*server:\s*", line) for line in changed)


def find_candidate_yaml_files(gh, owner, repo, branch):
    tree = gh.get_tree_recursive(owner, repo, branch)
    return [
        item["path"]
        for item in tree
        if item.get("type") == "blob" and item.get("path", "").lower().endswith((".yaml", ".yml"))
    ]


def main():
    parser = argparse.ArgumentParser(description="Create PRs that update static NFS PV server values via GitHub API.")
    parser.add_argument("--owner", required=True)
    parser.add_argument("--repos", required=True)
    parser.add_argument("--old-nfs", required=True)
    parser.add_argument("--new-nfs", required=True)
    parser.add_argument("--branch", default="migration/change-nfs-server")
    parser.add_argument("--base", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    gh = GitHubClient.from_env()
    repos = read_repo_csv(args.repos)

    changed_by_repo = defaultdict(list)

    for repo_row in repos:
        repo = repo_row["repo"]
        base_branch = args.base or repo_row.get("default_branch") or "main"
        print(f"\nProcessing {args.owner}/{repo} base={base_branch}")

        try:
            yaml_files = find_candidate_yaml_files(gh, args.owner, repo, base_branch)
        except Exception as exc:
            print(f"  WARN: cannot list files: {exc}")
            continue

        file_updates = []

        for path in yaml_files:
            try:
                content_response = gh.get_file_content(args.owner, repo, path, base_branch)
                old_text = gh.decode_content(content_response)
            except Exception as exc:
                print(f"  WARN: cannot read {path}: {exc}")
                continue

            if not contains_target_pv(old_text, args.old_nfs):
                continue

            new_text = update_nfs_server_preserve_format(old_text, args.old_nfs, args.new_nfs)

            if old_text == new_text:
                print(f"  WARN: {path} contains target PV but no line was changed")
                continue

            if not diff_only_server_lines(old_text, new_text):
                print(f"  ERROR: unsafe diff in {path}. Skipping.")
                continue

            file_updates.append({
                "path": path,
                "sha": content_response["sha"],
                "old": old_text,
                "new": new_text,
            })

        if not file_updates:
            print("  No matching PV files.")
            continue

        print(f"  Files to update: {len(file_updates)}")
        for item in file_updates:
            print(f"    - {item['path']}")

        if args.dry_run:
            print("  DRY-RUN: no branch, file update, or PR created.")
            changed_by_repo[repo] = [item["path"] for item in file_updates]
            continue

        try:
            base_sha = gh.get_branch_sha(args.owner, repo, base_branch)
            try:
                gh.create_branch(args.owner, repo, args.branch, base_sha)
                print(f"  Created branch {args.branch}")
            except GitHubApiError as exc:
                if "Reference already exists" in str(exc):
                    print(f"  Branch {args.branch} already exists; continuing")
                else:
                    raise

            for item in file_updates:
                gh.update_file(
                    args.owner,
                    repo,
                    item["path"],
                    args.branch,
                    "Change static NFS PV server",
                    item["new"],
                    item["sha"],
                )
                print(f"  Updated {item['path']}")

            pr = gh.create_pull_request(
                args.owner,
                repo,
                "Change static NFS PVs to new NFS server",
                (
                    "Atualiza somente `spec.nfs.server` dos `PersistentVolume` estáticos NFS.\n\n"
                    f"- NFS antigo: `{args.old_nfs}`\n"
                    f"- NFS novo: `{args.new_nfs}`\n\n"
                    "Não altera `spec.nfs.path`, `claimRef`, `capacity`, `accessModes`, `metadata.name` ou PVCs."
                ),
                args.branch,
                base_branch,
            )
            print(f"  PR created: {pr.get('html_url')}")
            changed_by_repo[repo] = [item["path"] for item in file_updates]

        except Exception as exc:
            print(f"  ERROR: failed to create PR for {repo}: {exc}")

    print("\nSummary:")
    for repo, files in changed_by_repo.items():
        print(f"- {repo}: {len(files)} file(s)")


if __name__ == "__main__":
    main()
