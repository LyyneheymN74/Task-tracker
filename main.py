from fastapi import FastAPI

app = FastAPI(
    title="Task Tracker API",
    version="1.0.0",
    description="A task tracking application built with FastAPI",
)


@app.get("/health", tags=["system"])
def health_check() -> dict:
  return {"status": "ok"}

tasks = []
@app.get("/tasks")
def get_tasks():
    return tasks
