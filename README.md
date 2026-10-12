# Task Tracker: Python + Linux + Git project

Build one small HTTP service, then learn to run and troubleshoot it on Linux. This repository is a learning project: implement each checkpoint yourself, keep the code small, and record what you actually verified.

## Scope

Each task has an integer `id`, a nonempty `title`, and a `completed` boolean. Start with in-memory storage so the first version stays focused on HTTP behavior. Data will disappear when the process restarts; PostgreSQL is a later stage.

| Method | Path | Expected behavior |
| --- | --- | --- |
| `GET` | `/health` | Return `200` and `{"status":"ok"}` when the application can serve requests. |
| `POST` | `/tasks` | Create a task from a title; return `201` and the task. |
| `GET` | `/tasks` | Return all tasks; an empty list is valid. |
| `GET` | `/tasks/{id}` | Return one task, or `404` if it does not exist. |
| `PATCH` | `/tasks/{id}` | Change its title or completed state; return `404` for an unknown ID. |
| `DELETE` | `/tasks/{id}` | Remove a task; return `204`, or `404` for an unknown ID. |

Reject blank titles and invalid field types with a useful client error. Do not add accounts, a web frontend, or other features yet.

## Project checkpoints

1. **Start the API.** Create a local virtual environment and Git repository. Add a FastAPI app with `/health`, then verify it with a browser or `curl` and an automated test. Commit this working checkpoint.
2. **Build task operations.** Add one operation at a time, with success and failure tests. Add configuration and useful logs. Use your existing Python health checker against the running `/health` endpoint.
3. **Operate it on Linux.** Run the app with an ASGI server as a `systemd` service and put Nginx in front of it. Practice diagnosing a stopped app, a wrong upstream port, and missing configuration. Write down the commands and evidence you used.
4. **Add CI and persistence.** Run tests on pushes and pull requests as soon as tests exist. Then add PostgreSQL, migrations, and a verified backup/restore. These can be separate Git branches and commits.
5. **Package it.** Add Docker and Compose after the non-container version is understood. Verify a fresh checkout can start the stack and preserve database data across restarts.

The first three checkpoints combine the Linux, Python, and Git skills you have already studied. Later checkpoints follow the reference image without making the first version too large.

## First work session

Work in this directory (`D:\University\Programming\Project`):

1. Initialize Git and make a `.gitignore` for `.venv/`, Python cache files, test caches, and local secrets.
2. Create a virtual environment and install FastAPI, Uvicorn, pytest, and HTTPX. Keep dependencies in a project file so setup can be repeated.
3. Implement only `GET /health`. Its JSON response must be `{"status":"ok"}`.
4. Add one automated test for the response body and status code. Run it locally.
5. Run the service and check it over HTTP from a second terminal. Use your existing health checker's JSON mode against `/health`; its checker expects `{"status":"ok"}`. Record the exact command and result.
6. Inspect `git status` and `git diff`, then commit the working first checkpoint. Never commit the virtual environment or secrets.

For the first review, share your files, test output, `git status --short`, and the command/result of your live health check. Explain what `/health` proves and what it does not prove while storage is still in memory.

Useful documentation: [FastAPI first steps](https://fastapi.tiangolo.com/tutorial/first-steps/) and [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/).
