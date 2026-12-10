# Deployment

Path from local development to production on a single VM.

```text
Development  →  Tests  →  Production compose  →  Traefik + TLS  →  Running service
```

## Prerequisites

- Ubuntu VM with Docker
- DNS A records: `@`, `api` → VM IP
- External Docker network (once per VM): `docker network create traefik-public`

## Configure

Set these in the production `.env`. For an SSH deploy, write them in `__ctrl__/safe/<server>-env.env` (copy the `.example` next to it); `__ctrl__` uploads it as the VM's `.env`.

| Variable | Value |
|----------|-------|
| `DOMAIN` | The domain your DNS points at. Every URL and CORS origin follows it. Required. |
| `ACME_EMAIL` | Where Let's Encrypt writes if a certificate cannot be renewed. Required. |
| `SECRET_KEY` | At least 32 random characters: `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `FIRST_SUPERUSER`, `FIRST_SUPERUSER_PASSWORD` | The first account. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | The database. Pick your own password. |

The API refuses to start with a `SECRET_KEY` that is short or ships in this repository, or with an example superuser password.

Optional:

| Variable | Default | Meaning |
|----------|---------|---------|
| `EXPOSE_API_DOCS` | `false` | Publish `/docs`, `/sdoc` and the OpenAPI document |
| `POSTGRES_MAX_POOL_SIZE` | `20` | Most database connections one process opens |
| `POSTGRES_COMMAND_TIMEOUT` | `60` | Seconds before a statement is cancelled; `0` for never |
| `REDIS_MAXMEMORY` | `256mb` | Redis memory limit |
| `BACKUP_KEEP_DAYS` | `14` | Days the nightly database dumps are kept |

A server that is already running needs `DOMAIN` and `ACME_EMAIL` in its env file, and its example secrets replaced, before its next deploy.

## First deploy (SSH from laptop)

```bat
__ctrl__\fast-native-ctrl.bat setup
__ctrl__\fast-native-ctrl.bat pubkey
__ctrl__\fast-native-ctrl.bat clone
__ctrl__\fast-native-ctrl.bat env
__ctrl__\fast-native-ctrl.bat start
```

On VM (bootstrap):

```bash
bash __ctrl__/remote/setup-ubuntu.sh
bash __ctrl__/remote/start-prod.sh
```

## Production stack

`compose.yml` includes:

- Postgres, Redis, backend, worker (ARQ), frontend (the installed kit in `frontend/web`), Traefik (Let's Encrypt)
- `db-backup`: nightly database dumps into `./backups`

Traefik routes:

- `https://<domain>` → frontend
- `https://api.<domain>` → backend

## What is public

Ports 80 and 443, nothing else. There is no Traefik dashboard, and `/docs`, `/sdoc` and the OpenAPI document answer 404 unless `EXPOSE_API_DOCS=true`. Every HTTPS response carries the security headers (HSTS, no content-type sniffing, no framing).

## Database console

Adminer runs only when you start it, and listens only on the VM itself.

On the VM:

```bash
docker compose --profile admin up -d adminer
```

On your machine, then open http://localhost:8081 and log in with server `db` and the `POSTGRES_*` values:

```bash
ssh -L 8081:127.0.0.1:8081 <user>@<VM IP>
```

On the VM, when you are done (the next deploy removes it too):

```bash
docker compose --profile admin rm -sf adminer
```

## Backups

`db-backup` writes `backups/<database>-<UTC time>.dump` when it starts and once a day, and deletes dumps older than `BACKUP_KEEP_DAYS`. **A dump that stays on the VM is not a backup**, so copy them somewhere else:

```bash
scp "<user>@<VM IP>:projects/fast-svelte/backups/*.dump" .
```

To restore, on the VM. This replaces the current data:

```bash
docker compose stop backend worker
docker compose exec -T db sh -c 'pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backups/<file>.dump
docker compose start backend worker
```

## Redis memory

Redis is capped at `REDIS_MAXMEMORY`. When it is full it drops only keys that have an expiry, the closest to expiring first (`volatile-ttl`). So the cache goes first, and ARQ's queue, which has no expiry, is never dropped. The data of a waiting job does expire (after one day), so raise the limit if you let large backlogs build up.

## Day-2 operations

```bat
__ctrl__\fast-native-ctrl.bat update
__ctrl__\fast-native-ctrl.bat status
__ctrl__\fast-native-ctrl.bat stop
__ctrl__\fast-native-ctrl.bat backup-acme
```

Reset (wipes DB/Redis volumes, keeps SSL): see `__ctrl__/remote/reset-prod.sh`

## Local prod smoke

Windows Docker Desktop only:

```bat
__ctrl__\fast-native-ctrl.bat prod start
```

It runs the production compose file, so `.env` needs `DOMAIN`, `ACME_EMAIL` and your own secrets first.

Scripts: [`__ctrl__/remote/`](../__ctrl__/remote/README.md)

## Web kit in production

`compose.yml` builds `frontend/web`. JS kits use `npm run build`. Set the API URL for the kit you committed:

| Kit | Build/runtime variable |
|-----|------------------------|
| Svelte, Rio | `PUBLIC_API_BASE_URL` |
| Next | `NEXT_PUBLIC_API_BASE_URL` |
| Nuxt | `NUXT_PUBLIC_API_BASE_URL` |

Production `clone` does not run `web use`. Commit `frontend/web` and `frontend/kit.lock.json` before you deploy.

Windows and Android are built on a developer machine (`native build win` / `native build android`). They are not part of the VM compose stack.
