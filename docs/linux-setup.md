# Running Task Tracker on Linux

These instructions target Ubuntu 24.04 with Python 3.12 and PostgreSQL 16. Run commands from the cloned repository directory unless stated otherwise.

The installation sections assume a fresh machine. For an existing installation, use the maintenance instructions and apply only changes that are needed.

## Prepare Python

```bash
sudo apt update
sudo apt install python3-venv curl
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

`requirements.txt` installs the API's runtime dependencies. Before running tests, install `requirements-dev.txt`, which includes the runtime requirements plus pytest and the HTTP client used by TestClient.

## Set up PostgreSQL

```bash
sudo apt install postgresql-16
sudo systemctl enable --now postgresql
```

Create the application role and databases once during initial setup:

```bash
sudo -u postgres createuser --pwprompt task_tracker_app
sudo -u postgres createdb --owner=task_tracker_app task_tracker
sudo -u postgres createdb --owner=task_tracker_app task_tracker_test
```

Choose a private password for the database role when prompted.

Apply both migrations to each fresh database:

```bash
psql -h 127.0.0.1 -U task_tracker_app -d task_tracker -W \
  -v ON_ERROR_STOP=1 --single-transaction \
  -f migrations/001_create_tasks.sql \
  -f migrations/002_add_task_created_at.sql

psql -h 127.0.0.1 -U task_tracker_app -d task_tracker_test -W \
  -v ON_ERROR_STOP=1 --single-transaction \
  -f migrations/001_create_tasks.sql \
  -f migrations/002_add_task_created_at.sql
```

Migration `001` creates the table; `002` adds `created_at`. Each command applies both scripts in one transaction.

For existing databases, apply only migrations not already applied. These scripts do not track migration history automatically.

Existing tasks receive the timestamp migration's execution time as a fallback because their original creation times were not recorded. New tasks receive timestamps automatically.

## Configure the service environment

Create the private configuration file outside Git:

```bash
sudo install -d -m 700 /etc/task-tracker
sudo touch /etc/task-tracker/database.env
sudo chmod 600 /etc/task-tracker/database.env
sudo nano /etc/task-tracker/database.env
```

Enter the following, replacing the password placeholder:

```ini
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=task_tracker
DB_USER=task_tracker_app
DB_PASSWORD="your actual database password"
```

Inside the double quotes, escape a literal backslash as `\\` and a literal double quote as `\"`.

Check permissions without displaying the password:

```bash
sudo stat -c '%a %U:%G %n' /etc/task-tracker/database.env
```

Expect `600 root:root /etc/task-tracker/database.env`.

The live service uses `task_tracker`, not `task_tracker_test`.

## Install and start the service

Edit `deploy/task-tracker.service` for this machine:

- `User`: the Linux account running the application.
- `WorkingDirectory`: the absolute repository path.
- `ExecStart`: the absolute virtual-environment Python path, running Uvicorn on `127.0.0.1:8000`.
- `EnvironmentFile`: `/etc/task-tracker/database.env`, inside `[Service]`.

Install and start it:

```bash
sudo cp deploy/task-tracker.service /etc/systemd/system/task-tracker.service
sudo systemctl daemon-reload
sudo systemctl enable --now task-tracker
systemctl status task-tracker --no-pager -l
```

Expect `active (running)`. If startup fails, inspect the logs before proceeding:

```bash
sudo journalctl -u task-tracker -n 50 --no-pager
```

## Verify the direct API

From the Ubuntu VM, check Uvicorn directly:

```bash
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/ready
curl -i http://127.0.0.1:8000/tasks
```

Expect HTTP 200 from all three:

- `/health` returns `{"status":"ok"}` and checks that the API responds.
- `/ready` returns `{"status":"ok","ready":true}` after a successful database query.
- `/tasks` queries the tasks table; a fresh database returns `[]`.

A database error makes `/ready` return HTTP 503 with `{"detail":"Database unavailable"}`.

Readiness checks connectivity using `SELECT 1`; they do not validate the application schema.

## Configure Nginx

Nginx accepts requests on port 80 and forwards them to Uvicorn at `127.0.0.1:8000`.

On a fresh installation:

```bash
sudo apt install nginx
sudo cp deploy/task-tracker.nginx /etc/nginx/sites-available/task-tracker
sudo ln -s /etc/nginx/sites-available/task-tracker /etc/nginx/sites-enabled/task-tracker
sudo unlink /etc/nginx/sites-enabled/default
sudo nginx -t
```

The `unlink` command disables Ubuntu's default welcome site. If the configuration check succeeds, start Nginx and load the configuration:

```bash
sudo systemctl enable --now nginx
sudo systemctl reload nginx
```

## Verify the proxy

From the Ubuntu VM:

```bash
curl -i http://127.0.0.1/health
curl -i http://127.0.0.1/ready
curl -i http://127.0.0.1/tasks
```

Expect HTTP 200 from all three through Nginx.

Find the VM's IP:

```bash
hostname -I
```

From Windows, open:

- `http://<VM-IP>/health`
- `http://<VM-IP>/ready`
- `http://<VM-IP>/docs`

Use the VM's reachable network address. Its IP may change after a restart.

## Run tests

Activate the virtual environment, install test dependencies, and enter the database role password:

```bash
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
read -rs -p "Database password: " DB_PASSWORD
printf '\n'
export DB_PASSWORD
python -m pytest -q
```

Most database-backed tests explicitly request the `test_database` fixture, either through a function argument or a module-level marker. The fixture selects `task_tracker_test`, checks the connected database name, and clears the tasks table before each test that requests it.

Use that database only for tests.

The liveness and simulated database-failure tests do not request this fixture. Run them independently, without a database password:

```bash
env -u DB_PASSWORD python -m pytest -q \
  tests/test_health.py::test_health_check \
  tests/test_health.py::test_readiness_database_unavailable
```

These two tests also work when PostgreSQL is stopped.

Terminal environment variables disappear when the session ends. Activating the virtual environment does not restore `DB_PASSWORD`. The systemd service gets its password separately from its environment file.

GitHub Actions uses a temporary PostgreSQL database and a separate CI password for database-backed tests.

## Maintain an existing service

After application code or the private environment file changes:

```bash
sudo systemctl restart task-tracker
```

After editing the repository's service definition, reinstall it and reload systemd:

```bash
sudo cp deploy/task-tracker.service /etc/systemd/system/task-tracker.service
sudo systemctl daemon-reload
sudo systemctl restart task-tracker
```

After changing Nginx configuration, install the updated file and validate before reloading:

```bash
sudo cp deploy/task-tracker.nginx /etc/nginx/sites-available/task-tracker
sudo nginx -t && sudo systemctl reload nginx
```

Inspect or follow API logs:

```bash
sudo journalctl -u task-tracker -n 50 --no-pager
sudo journalctl -u task-tracker -f
```

Press Ctrl+C to stop following logs.

If the logs report password authentication failure, verify the role password interactively:

```bash
psql -h 127.0.0.1 -U task_tracker_app -d task_tracker -W
```

Enter `\q` after a successful login. Correct the private environment file if necessary, restart the API, and recheck `/ready` and `/tasks`.

## Practice database failure and recovery

This exercise temporarily interrupts database-backed requests. Run it only when an interruption is acceptable.

Stop PostgreSQL:

```bash
sudo pg_ctlcluster 16 main stop
```

Check the API through Nginx:

```bash
systemctl is-active task-tracker
curl -i http://127.0.0.1/health
curl -i http://127.0.0.1/ready
curl -i http://127.0.0.1/tasks
```

Expect the API service to remain active and `/health` to return 200. Both `/ready` and `/tasks` should return 503 with `{"detail":"Database unavailable"}`.

Restore PostgreSQL even if a check produced an unexpected result:

```bash
sudo pg_ctlcluster 16 main start
curl -i http://127.0.0.1/ready
curl -i http://127.0.0.1/tasks
```

Both endpoints should return 200 without restarting the API.

Inspect the readiness warning:

```bash
sudo journalctl -u task-tracker --since "10 minutes ago" --no-pager
```

A failed readiness check logs `database_readiness_failed`. A task request that encounters a recognized database connection failure logs `database_connection_failed`.

See [Database backup and restore](database-backup.md) for recovery from a saved backup.

## Verified behavior

- The systemd service starts automatically after a VM reboot.
- After a forced process failure, systemd waits three seconds before restarting the API.
- PostgreSQL tasks survive API restarts.
- Create, read, update, and delete operations were verified through Nginx.
- Database readiness and task queries recover after PostgreSQL restarts.
