# Upgrade an existing Docker database to a restricted API role

Use this procedure for a database created before the administrator/runtime role split. Fresh installations should follow [Docker setup](docker-setup.md).

Run commands from the repository directory after obtaining the updated Compose configuration and scripts. Stop and investigate if a command fails.

The existing administrator remains `task_tracker_app`. The API will use `task_tracker_runtime` with a separate password. Existing tasks and the database volume are retained.

## Confirm existing storage

```bash
sudo docker volume inspect task-tracker-compose_postgres_data \
  --format '{{.Name}}'
```

If this volume is missing, stop and locate the existing deployment's storage before continuing. Do not create an empty replacement or run `down --volumes`.

## Add the runtime password

Preserve the existing `COMPOSE_DB_PASSWORD`. Append a runtime password only if one is not already present:

```bash
python3 - <<'PY'
from pathlib import Path
import secrets

path = Path(".env.compose")
content = path.read_text()
path.chmod(0o600)

if any(
    line.strip().startswith("COMPOSE_APP_DB_PASSWORD=")
    for line in content.splitlines()
):
    print("Existing runtime password preserved.")
else:
    with path.open("a") as config:
        if content and not content.endswith("\n"):
            config.write("\n")
        config.write(f"COMPOSE_APP_DB_PASSWORD={secrets.token_hex(24)}\n")
    print("Runtime password added without displaying it.")
PY
```

Do not regenerate this value after the runtime role has been created.

Validate the configuration:

```bash
sudo docker compose --env-file .env.compose config --quiet
```

## Update the database container and back up

Start or recreate only the database service:

```bash
sudo docker compose --env-file .env.compose up -d --wait --wait-timeout 120 db
```

This loads `APP_DB_PASSWORD` into the container. Existing initialized storage skips the initialization scripts. Database requests may briefly be unavailable during recreation.

Record the current tasks:

```bash
sudo docker compose --env-file .env.compose exec -T db \
  psql -U task_tracker_app -d task_tracker_docker \
  -c "SELECT id, title, completed, created_at FROM tasks ORDER BY id;"
```

Create a private backup:

```bash
mkdir -p "$HOME/task-tracker-backups"
chmod 700 "$HOME/task-tracker-backups"
umask 077
DOCKER_DB_BACKUP="$HOME/task-tracker-backups/docker_before_roles_$(date +%Y%m%d_%H%M%S).dump"

sudo docker compose --env-file .env.compose exec -T db \
  pg_dump -U task_tracker_app -d task_tracker_docker -Fc \
  > "$DOCKER_DB_BACKUP"
```

Immediately run `echo $?` and require an exit status of `0`.

Check that the archive can be read using the container's PostgreSQL tools:

```bash
sudo docker compose --env-file .env.compose exec -T db \
  pg_restore --file=/dev/null < "$DOCKER_DB_BACKUP"
```

Require exit status `0`. Reading the archive checks readability; it is not a full restore test.

## Create the runtime role

Check whether the role already exists:

```bash
sudo docker compose --env-file .env.compose exec -T db \
  psql -U task_tracker_app -d task_tracker_docker \
  -c "SELECT rolname FROM pg_roles WHERE rolname = 'task_tracker_runtime';"
```

If the role exists, do not rerun its creation script. Verify the existing role and password configuration before proceeding.

If the query returns no rows, create it:

```bash
sudo docker compose --env-file .env.compose exec -T db \
  bash -s < deploy/docker/create-runtime-role.sh
```

The script creates the login, assigns its password from the container environment, and grants task CRUD and sequence usage permissions in one transaction.

It does not transfer ownership or modify task records.

## Switch the API and verify

The updated Compose file configures the API to use `task_tracker_runtime` and `COMPOSE_APP_DB_PASSWORD`.

Apply it:

```bash
sudo docker compose --env-file .env.compose up -d --build --wait --wait-timeout 120
```

Verify the actual API account and its permissions:

```bash
sudo docker compose --env-file .env.compose exec -T api \
  python - < scripts/check_runtime_permissions.py
```

Expect verification to pass, including denied table creation, table alteration, and role creation.

Check the API:

```bash
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/tasks
```

Expect HTTP 200 and the original task IDs and values.

Verify create, update, and delete using a new disposable task, leaving existing tasks untouched.

Keep both passwords private and outside Git. The API container receives only the runtime password; administration and migrations continue to use the administrator.
