# Runbook de Simulação

## Objetivo

Simular o cenário real com múltiplos repositórios contendo PVs estáticos NFS.

## Repositórios sugeridos

- `rh-ee-djunior/ocp-static-nfs-pv-git-demo`
- `rh-ee-djunior/ocp-static-nfs-pv-git-demo-app2`
- `rh-ee-djunior/nfs-pv-github-api-automation`

## Passo 1 — subir o segundo app repo

```bash
cd ocp-static-nfs-pv-git-demo-app2
git init
git branch -M main
git add .
git commit -m "Add second static NFS PV demo app"
gh repo create rh-ee-djunior/ocp-static-nfs-pv-git-demo-app2 --public --source=. --remote=origin --push
```

## Passo 2 — subir o repo de automação

```bash
cd ../nfs-pv-github-api-automation
git init
git branch -M main
git add .
git commit -m "Add GitHub API automation for NFS PV migration"
gh repo create rh-ee-djunior/nfs-pv-github-api-automation --public --source=. --remote=origin --push
```

## Passo 3 — executar a descoberta via API

```bash
export GITHUB_TOKEN="ghp_xxxxx"

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python scripts/list_repos.py --owner rh-ee-djunior --out inventory/repos.csv

python scripts/scan_pvs.py \
  --owner rh-ee-djunior \
  --repos inventory/repos.csv \
  --old-nfs 10.0.0.10 \
  --out inventory/pvs-from-github.csv
```

## Passo 4 — simular PRs

```bash
python scripts/create_nfs_prs.py \
  --owner rh-ee-djunior \
  --repos inventory/repos.csv \
  --old-nfs 10.0.0.10 \
  --new-nfs 10.0.0.20 \
  --branch migration/change-nfs-server \
  --base main \
  --dry-run
```

## Passo 5 — criar PRs de verdade

```bash
python scripts/create_nfs_prs.py \
  --owner rh-ee-djunior \
  --repos inventory/repos.csv \
  --old-nfs 10.0.0.10 \
  --new-nfs 10.0.0.20 \
  --branch migration/change-nfs-server \
  --base main
```
