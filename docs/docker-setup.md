# Running Task Tracker with Docker Compose

## Prerequisites

Install Docker Engine and the Compose plugin using the [official Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/).

For an existing deployment created before the database-role split, follow [Upgrade Docker database roles](docker-role-upgrade.md). Do not replace its existing password file or database volume.

Verify installation:

```bash
sudo docker run --rm hello-world
docker compose version
```

Run the remaining commands from the cloned repository directory. Python 3 is needed for password generation; a Python virtual environment is not required.

## Prepare configuration

The PostgreSQL container must be able to read the migration scripts:

```bash
chmod 755 migrations
chmod 644 migrations/001_create_tasks.sql migrations/002_add_task_created_at.sql
chmod 755 deploy/docker/init-schema.sh deploy/docker/create-runtime-role.sh
```

Generate separate administrator and runtime passwords:

```bash
umask 077
python3 - <<'PY'
import secrets

with open(".env.compose", "x") as config:
    config.write(f"COMPOSE_DB_PASSWORD={secrets.token_hex(24)}\n")
    config.write(f"COMPOSE_APP_DB_PASSWORD={secrets.token_hex(24)}\n")
PY
```

Run this only during initial setup. The command refuses to overwrite an existing file.

Keep `.env.compose` private and outside Git. Reuse it when restarting the services. Changing the file does not automatically change the password in an existing database.

Verify exclusions, permissions, and configuration:

```bash
git check-ignore -v .env.compose
stat -c '%a %U:%G %n' .env.compose
sudo docker compose --env-file .env.compose config --quiet
```

Expect the file to be ignored, permissions of `600`, and no validation errors. Use `--quiet` because ordinary `config` output includes resolved passwords.

## Start the application

```bash
sudo docker compose --env-file .env.compose up -d --build --wait --wait-timeout 120
sudo docker compose --env-file .env.compose ps
```

Both `api` and `db` should show healthy.

The API runs as a non-root user. Its health check calls `/ready`, which verifies database connectivity.

Check the API from inside the Ubuntu VM:

```bash
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/tasks
```

Both should return HTTP 200. A fresh database returns an empty task list.

Interactive API documentation is available at `http://127.0.0.1:8080/docs` in the VM's browser.

Port 8080 is bound to the VM's loopback address. It is not directly accessible from Windows. The existing Nginx deployment on port 80 remains separate.

## Database initialization and storage

Compose creates a separate database named `task_tracker_docker`. The API connects using the service hostname `db`.

On first startup with empty storage, PostgreSQL runs `init-schema.sh` to apply the numbered SQL migrations, then `create-runtime-role.sh` to create the restricted API account and grant its permissions. Existing storage skips initialization; future migrations and role changes require deliberate application.

Database files are stored in the named `postgres_data` volume. This deployment does not use the PostgreSQL database installed directly on the VM.

The Docker database uses two separate accounts:

- `task_tracker_app` is the existing administrator and object owner. Its password comes from `COMPOSE_DB_PASSWORD`.
- `task_tracker_runtime` is the API login. Its separate password comes from `COMPOSE_APP_DB_PASSWORD`. It can read, insert, update, and delete tasks and use their ID sequence. It cannot create roles, create tables in `public`, alter the tasks table, or truncate it.

The API container receives only the runtime password.

## Verify persistence

Create a task:

```bash
curl -i -X POST http://127.0.0.1:8080/tasks \
  -H "Content-Type: application/json" \
  -d '{"title":"Verify Docker volume persistence"}'
```

Record its ID, then recreate the containers:

```bash
sudo docker compose --env-file .env.compose down
sudo docker compose --env-file .env.compose up -d --wait --wait-timeout 120
curl -i http://127.0.0.1:8080/tasks
```

The task should retain its ID and values.

Ordinary `down` preserves the database volume. Adding `--volumes` or `-v` deletes it and its database contents. A volume provides persistence, not a backup.

## Troubleshooting and shutdown

Inspect recent logs:

```bash
sudo docker compose --env-file .env.compose logs --tail=80 db api
```

The Dockerfile explicitly makes application source files readable with `COPY --chmod=644`. If database initialization reports permission errors, check the migration directory and SQL-file permissions.

If port 8080 is already occupied, stop the conflicting application or container before starting Compose.

To shut down while retaining database data:

```bash
sudo docker compose --env-file .env.compose down
```

Run the startup command again after a VM reboot. This configuration does not define automatic container restart policies.

## Automated checks

GitHub Actions runs two workflows:

- Python tests against an isolated PostgreSQL database.
- A Docker Compose build and startup check, followed by API readiness, task creation, readback, and restricted database-permission checks.

The Compose workflow uses disposable CI passwords and deletes its temporary containers and volumes after the run.
