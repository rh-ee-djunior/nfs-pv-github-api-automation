# nfs-pv-github-api-automation

Kit de simulação para usar a API do GitHub na descoberta e preparação de PRs para migração de PVs estáticos NFS.

## Objetivo

Este projeto automatiza a parte de Git em escala:

1. listar repositórios de um owner;
2. varrer arquivos YAML em busca de `kind: PersistentVolume` com `spec.nfs.server`;
3. gerar inventário CSV dos PVs encontrados;
4. criar branch por repositório;
5. alterar somente `spec.nfs.server`;
6. abrir Pull Requests automaticamente.

A etapa de recriação de PV/PVC no OpenShift continua sendo uma etapa operacional separada, porque o backend do PV deve ser recriado para apontar ao novo NFS.

## Pré-requisitos

- Python 3.10+
- Token GitHub em `GITHUB_TOKEN`
- Permissões do token:
  - leitura de metadata/repos;
  - contents read/write nos repositórios alvo;
  - pull requests read/write nos repositórios alvo.

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure o token:

```bash
export GITHUB_TOKEN="ghp_xxxxxxxxxxxxxxxxx"
```

## 1. Listar repositórios

```bash
python scripts/list_repos.py \
  --owner rh-ee-djunior \
  --out inventory/repos.csv
```

## 2. Escanear PVs NFS nos repositórios

```bash
python scripts/scan_pvs.py \
  --owner rh-ee-djunior \
  --repos inventory/repos.csv \
  --old-nfs 10.0.0.10 \
  --out inventory/pvs-from-github.csv
```

## 3. Simular criação de PRs

Por padrão, rode em dry-run:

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

## 4. Criar PRs de verdade

```bash
python scripts/create_nfs_prs.py \
  --owner rh-ee-djunior \
  --repos inventory/repos.csv \
  --old-nfs 10.0.0.10 \
  --new-nfs 10.0.0.20 \
  --branch migration/change-nfs-server \
  --base main
```

## Segurança da alteração

O script só altera arquivos que contenham documentos YAML com:

```yaml
kind: PersistentVolume
spec:
  nfs:
    server: <old_nfs>
```

E valida que o diff gerado altera apenas linhas de `server:`.

## Saída esperada

- `inventory/repos.csv`: repositórios encontrados
- `inventory/pvs-from-github.csv`: PVs NFS encontrados
- Pull Requests por repositório alterado

## Fluxo recomendado

```text
GitHub API:
  listar repos -> localizar PVs -> abrir PRs -> merge

Janela OpenShift:
  parar app -> rsync final -> deletar PV/PVC -> recriar PV/PVC do Git -> subir app -> validar dados
```
