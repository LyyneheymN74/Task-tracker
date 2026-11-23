# Running Task Tracker on Linux

## Environment

- Ubuntu 24.04
- Python 3.12
- Application server: Uvicorn
- Service manager: systemd

## Prepare the Python environment

From the cloned repository directory:

```bash
sudo apt install python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Set up PostgreSQL

Install PostgreSQL 16:

```bash
sudo apt install postgresql-16
sudo systemctl enable --now postgresql
```

Create the application role and two databases. Run these commands only during initial setup:

```bash
sudo -u postgres createuser --pwprompt task_tracker_app
sudo -u postgres createdb --owner=task_tracker_app task_tracker
sudo -u postgres createdb --owner=task_tracker_app task_tracker_test
```

Choose a password for the database role when prompted. Keep it private and outside Git.

From the repository directory, apply the schema to each database:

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

The numbered SQL scripts run in order: `001` creates the tasks table, and `002` adds the `created_at` timestamp. The commands above apply both scripts in one transaction to each fresh database.

For an existing database, apply only migrations that have not already been applied. These scripts do not automatically track migration history.

Existing tasks receive the migration timestamp as their `created_at` fallback; their original creation times were not recorded. New tasks receive a timestamp automatically when inserted.

## Run tests

Activate the virtual environment and enter the database role password:

```bash
source .venv/bin/activate
read -rs -p "Database password: " DB_PASSWORD
printf '\n'
export DB_PASSWORD
python -m pytest -q
```

The test fixture selects `task_tracker_test`, checks the connected database name, and clears the tasks table before each test. Use this database only for tests.

The shell password setting must be entered again in a new terminal session. It does not configure the systemd service.

GitHub Actions creates its own temporary PostgreSQL 16 database, applies the schema, and runs the tests using a separate CI password.

## Configure the service database connection

Create a private configuration file outside the repository:

```bash
sudo install -d -m 700 /etc/task-tracker
sudo touch /etc/task-tracker/database.env
sudo chmod 600 /etc/task-tracker/database.env
sudo nano /etc/task-tracker/database.env
```

Enter these settings, replacing the password placeholder with the PostgreSQL role password:

```ini
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=task_tracker
DB_USER=task_tracker_app
DB_PASSWORD="your actual database password"
```

Keep the double quotes around the password. Inside them, escape a literal backslash as `\\` and a literal double quote as `\"`.

Use the application database `task_tracker` for the live service. Keep the password file outside Git.

Check its permissions without displaying its contents:

```bash
sudo stat -c '%a %U:%G %n' /etc/task-tracker/database.env
```

Expected output:

```text
600 root:root /etc/task-tracker/database.env
```

The service definition must contain this line inside `[Service]`:

```ini
EnvironmentFile=/etc/task-tracker/database.env
```

systemd reads this file when starting the service. After changing its contents, restart the service:

```bash
sudo systemctl restart task-tracker
```

After changing the service definition itself, run `sudo systemctl daemon-reload` before restarting.

If `/tasks` returns HTTP 500, inspect the service logs. A password authentication error means PostgreSQL rejected the supplied credentials. Verify the role password interactively:

```bash
psql -h 127.0.0.1 -U task_tracker_app -d task_tracker -W
```

After a successful login, enter `\q` to exit. Correct the password in the private configuration file, then restart the service.

## Install the systemd service

Edit `deploy/task-tracker.service` to match the machine:

- `User`: the Linux account running the application.
- `WorkingDirectory`: the absolute repository path.
- `ExecStart`: the absolute `.venv/bin/python` path and Uvicorn arguments.

Then install and start it:

```bash
sudo cp deploy/task-tracker.service /etc/systemd/system/task-tracker.service
sudo systemctl daemon-reload
sudo systemctl enable --now task-tracker
```

## Manage the service

```bash
systemctl status task-tracker --no-pager -l
sudo systemctl restart task-tracker
sudo systemctl stop task-tracker
sudo systemctl start task-tracker
```

Restart the service after changing application code.

## Read logs

```bash
sudo journalctl -u task-tracker -n 30 --no-pager
sudo journalctl -u task-tracker -f
```

Press Ctrl+C to stop following logs.

## Check the API

Find the VM's IP:

```bash
hostname -I
```

From Windows, open:

- `http://<VM-IP>/health`
- `http://<VM-IP>/docs`

Expected health response:

```json
{"status": "ok", "ready": true}
```

## Check database readiness

The API exposes two checks:

- `/health` checks that the API responds. Its `ready` field is hardcoded and does not indicate database readiness.
- `/ready` opens a database connection and executes `SELECT 1`. It returns HTTP 200 on success or HTTP 503 with `{"detail":"Database unavailable"}` on a database error.

The readiness check verifies connectivity and a simple query. It does not validate the application schema.

```bash
curl -i http://127.0.0.1/health
curl -i http://127.0.0.1/ready
```

### Practice a database outage

This exercise temporarily makes database-backed requests unavailable. Run it only when an interruption is acceptable.

Stop the PostgreSQL cluster:

```bash
sudo pg_ctlcluster 16 main stop
```

Check the API:

```bash
systemctl is-active task-tracker
curl -i http://127.0.0.1/health
curl -i http://127.0.0.1/ready
```

Expect the API service to remain active, `/health` to return 200, and `/ready` to return 503.

Start PostgreSQL again, including if a check produced an unexpected result:

```bash
sudo pg_ctlcluster 16 main start
curl -i http://127.0.0.1/ready
curl -i http://127.0.0.1/tasks
```

Both endpoints should return 200 without restarting the API.

Inspect the logs:

```bash
sudo journalctl -u task-tracker --since "10 minutes ago" --no-pager
```

A failed readiness check logs `database_readiness_failed`.

## Verified behavior and limitations

- The service starts automatically after a VM reboot.
- After a forced process failure, systemd waits three seconds before restarting it.
- The VM's IP address may change.
- Tasks are stored in PostgreSQL and survive application restarts.
- Create, read, update, and delete operations were verified through Nginx.
- `/health` checks that the API responds; it does not check database connectivity.

## Configure Nginx

Nginx accepts requests on port 80 and forwards them to Uvicorn at
`127.0.0.1:8000` inside the VM.

On a fresh Ubuntu VM, run these commands from the cloned repository:

```bash
sudo apt install nginx
sudo cp deploy/task-tracker.nginx /etc/nginx/sites-available/task-tracker
sudo ln -s /etc/nginx/sites-available/task-tracker /etc/nginx/sites-enabled/task-tracker
sudo unlink /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

The `unlink` command disables Ubuntu's default welcome site. The last
command reloads Nginx only if the configuration check passes.
