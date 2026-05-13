# Scripts

## list_repos.py

Lista repositórios do owner informado usando API do GitHub.

## scan_pvs.py

Varre arquivos `.yaml`/`.yml` nos repositórios listados e gera inventário de PVs NFS.

## create_nfs_prs.py

Cria branch, altera arquivos de PV e abre PRs via GitHub API.

Use primeiro com `--dry-run`.
