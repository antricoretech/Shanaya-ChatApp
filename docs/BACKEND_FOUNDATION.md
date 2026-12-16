# FastAPI Backend Foundation

This page records the approved Task 002 baseline. Task 003 extends it with accounts, conversations, required outbox encryption, Mailpit and explicit workers. Task 004 additionally provides private persona preview metadata and disabled inference contracts. Follow the current [README](../README.md) and [account architecture](AUTH_CONVERSATIONS.md) for current setup, security behavior and [verification results](TASK_003_COMPLETION.md).

## Scope and structure

Next.js remains at the root. `apps/api/src/shanaya_api/main.py` constructs FastAPI without opening connections. Lifespan creates resources once per process and closes them on shutdown. No migrations execute during application startup.

| Path | Responsibility |
| --- | --- |
| `apps/api/pyproject.toml`, `uv.lock` | Python dependencies and reproducible lock |
| `src/shanaya_api/core/` | Settings, resource lifecycle, errors, request context, JSON logging |
| `src/shanaya_api/api/v1/` | Operational endpoints |
| `src/shanaya_api/db/` | ORM base, migration heads, session dependency |
| `src/shanaya_api/cache/` | Redis availability handling |
| `src/shanaya_api/schemas/` | Validated health/readiness/error schemas |
| `apps/api/migrations/` | Alembic async environment and empty baseline |
| `apps/api/tests/` | Unit and real-service integration tests |
| `compose.yaml` | PostgreSQL 17 and Redis; digest-pinned images |
| `contracts/openapi.json` | Exported FastAPI contract |
| `lib/api/generated/transport.d.ts` | Generated TypeScript transport types |

Task 002 introduced no authentication or business endpoints. Task 003 adds approved accounts and user-message persistence; Task 004 adds private persona-preview metadata. Live inference, retrieval, memory, entitlement, payment and admin endpoints remain excluded. The frontend localStorage provider and domain models remain independent.

## macOS prerequisites

Use Apple Silicon-native Node.js 20+, Homebrew, uv, and a working Docker engine with Compose. The backend pins Python 3.12; uv installs the tested interpreter. Docker Desktop works, or install CLI tools and use an isolated Colima profile:

```bash
brew install uv colima docker docker-compose docker-buildx
colima start shanaya-task002 --activate=false --ssh-config=false --cpu 2 --memory 2 --disk 20 --mount none
export DOCKER_HOST="unix://${HOME}/.colima/shanaya-task002/docker.sock"
```

Homebrew provides the `docker-compose` command directly. If using Docker Desktop, `docker compose` can be used in place of `docker-compose` below. Do not change your existing Docker context just for this project.

For Homebrew's Buildx/Compose plugins, or if an old Docker Desktop configuration references an unavailable credential helper, use a separate temporary CLI configuration rather than replacing your existing configuration:

```bash
export DOCKER_CONFIG="$(mktemp -d)"
printf '{"cliPluginsExtraDirs":["/opt/homebrew/lib/docker/cli-plugins"]}\n' > "$DOCKER_CONFIG/config.json"
docker compose version
```

From the repository root:

```bash
uv python install 3.12.16
uv sync --project apps/api --locked
npm ci
uv run --project apps/api --locked python apps/api/scripts/local_env.py
uv run --project apps/api --locked python apps/api/scripts/local_env.py --test
```

The helper creates `apps/api/.env` and `.env.test` with separate random credentials and mode 0600. It refuses to replace existing files and never displays passwords. Both files and the virtual environment are ignored by `apps/api/.gitignore`. Examples contain placeholders only. Do not commit environment files or expose credentials through `NEXT_PUBLIC_` variables.

The same environment file configures Compose and the API. `SHANAYA_POSTGRES_PASSWORD` belongs to the container bootstrap superuser; the application uses a separate non-superuser role created during initial database setup. That local role owns its development schema for migrations. Production runtime/migration privilege separation is a later deployment requirement.

## Start development services and API

```bash
docker-compose --env-file apps/api/.env -p shanaya-development up -d --build --wait
cd apps/api
uv run --locked alembic upgrade head
uv run --locked uvicorn shanaya_api.main:create_app --factory --reload --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Run `npm run dev` in a separate terminal at the repository root. The guest UI can run without the API; authenticated Chat/Profile need the API and configured local services. No inference server is required.

Development PostgreSQL and Redis ports default to 5432 and 6379, bound to 127.0.0.1. Change the corresponding environment ports if occupied. Integration services use a separate Compose project, volume, database, credentials, and ports 55432/56379.

Settings use the `SHANAYA_` prefix. Passwords are secret fields, CORS origins are a JSON array of exact HTTP(S) origins, and database/cache hosts must be loopback for this milestone. `SHANAYA_ENV_FILE` selects another settings file; relative paths are resolved from the API command's working directory. Invalid settings fail startup without showing submitted values. `environment=production` disables docs/OpenAPI serving but does not constitute a production deployment.

## Endpoints and errors

```bash
curl -i http://127.0.0.1:8000/v1/health
curl -i http://127.0.0.1:8000/v1/ready
curl -i -H 'X-Request-ID: 00000000-0000-4000-8000-000000000001' http://127.0.0.1:8000/v1/health
```

Health returns `{"status":"ok"}` without contacting dependencies. Readiness returns:

```json
{"status":"ready","checks":{"database":"ok","migrations":"ok","redis":"ok"}}
```

If optional Redis is unavailable, readiness returns 200 with `status=degraded` and `redis=unavailable`. PostgreSQL failure, incorrect migration revision, or required Redis failure returns 503 using the error envelope. Set `SHANAYA_REDIS_REQUIRED=true` when Redis must gate readiness.

```json
{"error":{"code":"not_ready","message":"Required services are unavailable.","details":[{"code":"not_current","location":["migrations"]}],"request_id":"..."}}
```

All API errors, including failed CORS preflights, are JSON. Validation issues contain locations/codes and omit submitted inputs. Internal exceptions produce a generic 500. Responses include `X-Request-ID`; valid UUID headers are preserved and invalid values replaced. Task 002 disabled CORS credentials. Task 003 enables credentialed CORS only for explicit configured origins and allows the approved mutation methods/CSRF header. CORS does not provide authorization.

Structured application logs contain allowlisted metadata and route templates, not bodies, query strings, connection URLs, passwords, or exception messages. Use `--no-access-log` to avoid Uvicorn's raw URL access log. The API's structured request log provides request duration and status.

## Sessions and migrations

`get_database_session` yields a separate AsyncSession and closes it after use. Callers explicitly commit successful writes. Unfinished transactions roll back, including exceptional exits. Concurrent operations use separate sessions. The engine has bounded pooling, pre-ping, timeouts, SQL echo disabled, and hidden parameters.

The only initial migration is `0001_foundation`. It establishes Alembic history without business tables or pgvector. `alembic_version` is the only application-schema table after upgrade. Alembic uses the async SQLAlchemy engine via `run_sync`; migrations are explicit commands, separate from worker startup.

```bash
cd apps/api
uv run --locked alembic current
uv run --locked alembic heads
```

Future changes require reviewed model/schema designs. Never use `create_all` in application startup or auto-stamp an existing database. Do not run downgrade commands on development or production data as a default rollback procedure.

## Automated verification

Unit tests require no running services:

```bash
cd apps/api
uv run --locked pytest tests/unit -q
```

From the repository root, start isolated integration services, then run all backend tests:

```bash
docker-compose --env-file apps/api/.env.test -p shanaya-task002-test up -d --build --wait
cd apps/api
uv run --locked pytest -q
```

Integration tests fail explicitly if configuration/services are unavailable; they are not silently skipped. Guards require test mode, a `_test` database, separate non-development ports, and connections different from the development file. Tests verify PostgreSQL 17 and the non-superuser role, migration up/down/up, explicit commit/rollback, concurrent session isolation and cleanup, Redis roundtrip/TTL, authentication failure, refused connections, real readiness, and dependency-independent health. Temporary test tables/keys are removed individually. Only the isolated test database is downgraded.

Frontend and contract checks, from the root:

```bash
npm test
npm run typecheck
npm run build
npm run api:check
```

This repository inherited tracked `.next` and dependency artifacts. Task 002 verifies npm install/tests/typecheck/build in a temporary source copy to preserve the existing working artifacts. See `GIT_SAFETY.md`; no blanket cleanup is performed.

## Contracts

```bash
npm run api:generate
npm run api:check
```

Generation exports OpenAPI from a factory with explicit offline settings, then runs locked `openapi-typescript`. No database, Redis, environment file, or running API is needed. The check generates into a new temporary directory and compares both committed artifacts byte-for-byte. Review and commit both generated files with schema changes; do not edit generated types manually.

Task 002 generated operational/error transport schemas. Current contracts also include approved Task 003 accounts/conversations and Task 004 persona-state metadata; private prompts and inference contracts are not exposed. `lib/types.ts` remains the UI domain model; `ShanayaApiClient` remains the future feature interface. Later features will introduce approved Pydantic transport models and small UI adapters rather than manually duplicating schemas.

## Stop and rollback

```bash
docker-compose --env-file apps/api/.env.test -p shanaya-task002-test down
docker-compose --env-file apps/api/.env -p shanaya-development down
colima stop shanaya-task002
```

`down` retains named PostgreSQL volumes. Do not add `-v` unless you intentionally authorize deleting disposable data. Restore code by reverting the backend commit or using the recorded frontend branch; do not reset the dirty workspace. Keep database data and secrets outside commits.

## Task 002 verification record

- Python 3.12.16; Docker Engine 29.5.2 in a dedicated Colima profile; PostgreSQL 17.11; Redis 8.10.3.
- Full backend suite: 51 passed, comprising 39 unit and 12 isolated-service integration tests; zero failed/skipped.
- Migration upgrade/downgrade/upgrade verified against the test database; final revision `0001_foundation`, with only `alembic_version` in the public schema.
- Development startup verified with live Uvicorn/curl: health 200 before migrations, readiness 503 before the baseline and 200 after explicit upgrade.
- Frontend: 10 tests passed, TypeScript passed, production build passed with all six approved routes. These ran against a fresh dependency installation in an isolated source copy.
- Production HTTP smoke checks returned 200 for all six routes and a 307 `/` redirect to `/home`.
- Contract export/generation/check passed without services; deliberate artifact drift was correctly rejected.
- Actual local credential files are ignored and retained locally, never included in commits. Existing root `.next` artifacts and staged user files are excluded from commits.
- Temporary API/frontend verification servers and task-specific containers/Colima profile were stopped after verification. Named PostgreSQL volumes and local environment files were retained. The user's existing Next.js development process was left running.
