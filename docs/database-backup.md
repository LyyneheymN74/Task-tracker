# PostgreSQL backup and restore

Run these commands in an Ubuntu terminal. A Python virtual environment is not required.

## Create a backup

Prepare a private directory outside the repository:

```bash
mkdir -p "$HOME/task-tracker-backups"
chmod 700 "$HOME/task-tracker-backups"
umask 077
```

Choose a timestamped filename and back up the application database:

```bash
TASK_BACKUP="$HOME/task-tracker-backups/task_tracker_$(date +%Y%m%d_%H%M%S).dump"

pg_dump -h 127.0.0.1 -U task_tracker_app -d task_tracker \
  -W -Fc -f "$TASK_BACKUP"
```

Enter the PostgreSQL role password when prompted.

Immediately check the exit status:

```bash
echo $?
```

An exit status of `0` indicates success. Stop and investigate any error before continuing.

The custom-format archive contains the database schema, table data, and sequence state. Inspect its contents:

```bash
pg_restore --list "$TASK_BACKUP"
```

Listing the archive does not prove that restoration works; test a restore separately.

## Select an existing backup after reopening the terminal

Shell variables do not survive closing the terminal. List the saved files:

```bash
ls -lh "$HOME/task-tracker-backups"
```

Replace `ACTUAL_FILENAME.dump` with an existing filename:

```bash
TASK_BACKUP="$HOME/task-tracker-backups/ACTUAL_FILENAME.dump"
ls -lh "$TASK_BACKUP"
```

## Restore into a practice database

Create a fresh database:

```bash
sudo -u postgres createdb \
  --owner=task_tracker_app \
  --template=template0 \
  task_tracker_restore_practice
```

Run this creation command only once. If the database already exists, stop and inspect it before deciding whether to reuse or replace it.

Restore into the practice database:

```bash
pg_restore -h 127.0.0.1 -U task_tracker_app \
  -d task_tracker_restore_practice \
  -W --exit-on-error --single-transaction \
  "$TASK_BACKUP"
```

Immediately check the exit status:

```bash
echo $?
```

Expect `0`. The restore runs as one transaction and stops on errors. These commands do not restore into the live `task_tracker` database.

## Verify the restored database

Read the recovered records:

```bash
psql -h 127.0.0.1 -U task_tracker_app \
  -d task_tracker_restore_practice -W \
  -c "SELECT id, title, completed FROM tasks ORDER BY id;"
```

Compare them with the records present when the backup was created.

Verify that generated IDs work by adding a task to the practice database:

```bash
psql -h 127.0.0.1 -U task_tracker_app \
  -d task_tracker_restore_practice -W \
  -c "INSERT INTO tasks (title) VALUES ('Test restored ID sequence') RETURNING id, title, completed;"
```

The insert should succeed with a new ID and `completed` set to false. Gaps in IDs are normal because deleting tasks does not reset the sequence.

## Scope

This procedure backs up one database. It does not back up PostgreSQL roles, passwords, or systemd and Nginx configuration.

The backup remains inside the VM. Keep an additional copy outside the VM to recover from loss of the VM itself. Keep database backups and credentials outside Git.
