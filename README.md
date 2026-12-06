# Task Tracker

A small FastAPI application built to learn Python APIs, PostgreSQL, Linux operations, Git, automated testing, and Docker.

Tasks persist in PostgreSQL. The application can run directly on Ubuntu using systemd and Nginx, or as separate API and PostgreSQL containers using Docker Compose.

## Getting started

Clone the repository and enter its directory:

```bash
git clone https://github.com/LyyneheymN74/Task-tracker.git
cd Task-tracker
```

Choose a setup guide:

- [Docker Compose setup](docs/docker-setup.md): build and run the API and a separate PostgreSQL database.
- [Ubuntu setup](docs/linux-setup.md): configure Python, PostgreSQL, systemd, and Nginx.
- [Database backup and restore](docs/database-backup.md): create a backup and verify recovery in a practice database.

The Docker guide includes private password generation, database initialization, health checks, and persistence verification. A Python virtual environment is not required for the containerized API.

## Task data

API responses contain:

- `id`: a generated integer.
- `title`: a nonblank string.
- `completed`: a boolean, initially false.

The database also stores `created_at`, a time-zone-aware timestamp. This field is not currently included in API responses.

## API endpoints

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/health` | Returns 200 with `{"status":"ok"}`. Checks that the API responds without querying PostgreSQL. |
| GET | `/ready` | Returns 200 with `{"status":"ok","ready":true}` when a database query succeeds; returns 503 with `{"detail":"Database unavailable"}` on a database error. |
| POST | `/tasks` | Creates a task from a title; returns 201 and the task. |
| GET | `/tasks` | Returns all tasks ordered by ID. |
| GET | `/tasks/{id}` | Returns one task, or 404 if missing. |
| PATCH | `/tasks/{id}` | Updates supplied fields while preserving omitted fields; returns 404 if missing. |
| DELETE | `/tasks/{id}` | Deletes a task and returns 204 with no response body; returns 404 if missing. |

Invalid input returns a validation error. Blank titles and non-boolean values for `completed` are rejected.

Use `/health` for application liveness and `/ready` for database connectivity. The readiness check does not validate the database schema.

Interactive API documentation is available at `/docs`.

Task endpoints return HTTP 503 with `{"detail":"Database unavailable"}` for operational errors without a server error code, connection-class errors, and recognized database shutdown conditions. These responses log `database_connection_failed`. Other database errors, including missing tables and deadlocks, remain server errors rather than being reported as connection outages.

## Task pagination

`GET /tasks` returns a JSON list ordered by ascending task ID.

| Query parameter | Default | Validation |
|---|---:|---|
| `limit` | 20 | Integer from 1 to 100 |
| `offset` | 0 | Integer from 0 to 9223372036854775807 |

For example, `/tasks?limit=2&offset=1` skips the first task and returns up to two tasks. Omitting both parameters returns the first 20 tasks. A page beyond the available rows returns `[]`.

Each task still contains only `id`, `title`, and `completed`. Invalid pagination parameters return HTTP 422 before the repository is called.

Pages reflect the data available when each query runs. Inserts or deletions between requests can affect subsequent pages.

## Request logging

Each HTTP request receives a server-generated UUID returned in the `X-Request-ID` response header. Incoming request IDs are not reused. Application database warnings and task-created, task-updated, and task-deleted events include the same ID for correlation.

The `task_tracker.requests` logger emits one INFO-level `request_completed` record after the final response-body message has been sent to the ASGI server. It includes the request ID, method, path, response status, and `duration_ms`. Duration uses a monotonic performance counter and measures application response delivery, not the client's total network time.

Completion records omit query strings and request/response bodies. Tests cover successful responses and 404, 422, 503, and 500 responses. Uvicorn also emits its own separate access logs.

## Deployment addresses

| Deployment | Address | Database |
| --- | --- | --- |
| Ubuntu with Nginx | `http://<VM-IP>` | `task_tracker` |
| Docker Compose, from inside the VM | `http://127.0.0.1:8080` | `task_tracker_docker` |

The Compose API is bound to the VM's loopback address and is not directly accessible from Windows. The two deployments use separate databases and storage.

## Tests and continuous integration

The project currently has 61 automated tests covering API behavior, validation, persistence, timestamps, readiness responses, migration upgrades, request logging, and pagination.

The migration-upgrade test applies migration 001 in a temporary schema, inserts tasks, then applies migration 002. It verifies that existing IDs, titles, and completion values survive, timestamps are populated, and new inserts receive the expected defaults and generated ID. The test rolls back its changes and verifies that the temporary schema is removed.

Follow the Ubuntu setup guide to prepare `task_tracker_test`, apply its migrations, and set the database password before running:

```bash
source .venv/bin/activate
python -m pytest -q
```

Most database-backed tests explicitly request a fixture that clears the test database's tasks table before each such test. Use that database only for tests. Liveness and simulated database-failure tests run independently of PostgreSQL.

GitHub Actions runs on pushes and pull requests:

- **Task tracker tests:** runs all 61 tests with a temporary PostgreSQL database, plus a separate job for 32 isolated health, database-error, request-logging, and pagination-validation cases without database credentials.
- **Docker Compose check:** builds the image, waits for healthy services, verifies a readiness response and request ID, creates and reads back a task, and checks restricted database permissions.

## Database migrations

- `001_create_tasks.sql` creates the original tasks table.
- `002_add_task_created_at.sql` adds the timestamp column.

Fresh databases need both scripts in order. Existing databases need only unapplied migrations. Migration history is managed manually.

Existing tasks received the timestamp migration's execution time as a fallback because their original creation times were not recorded.

Compose initialization scripts run only when database storage is empty. Restarting an existing database does not apply new migrations automatically.

## Verified behavior

- Tasks survive API restarts.
- Docker database data survives container recreation using the named volume.
- A database backup was restored into a separate database, with task values and generated IDs verified.
- During a database outage, `/health` remained available while `/ready` returned 503.
- Readiness and task queries recovered after PostgreSQL restarted without restarting the API.
- Both Python tests and Docker Compose checks passed in GitHub Actions.

## Project scope

This is a learning API without user accounts or a web frontend. Docker separates database administration from the restricted API login. The direct Ubuntu deployment also uses a non-superuser application role, although that role owns its application database and table.

Keep credentials and database backups outside Git. See the setup guides for configuration, logs, recovery procedures, and deployment limitations.
