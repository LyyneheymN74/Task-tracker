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
python -m pytest -q
```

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

## Verified behavior and limitations

- The service starts automatically after a VM reboot.
- After a forced process failure, systemd waits three seconds before restarting it.
- Tasks are stored in memory and disappear when the application restarts.
- The VM's IP address may change.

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
