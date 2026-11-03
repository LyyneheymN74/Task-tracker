from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, field_validator, StrictBool
import logging, os

log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()

if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
    raise ValueError(
        "LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL"
    )

logging.basicConfig(
    level=log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("task_tracker")

app = FastAPI(
    title="Task Tracker API",
    version="1.0.0",
    description="A task tracking application built with FastAPI",
)

@app.get("/health", tags=["system"])
def health_check() -> dict:
    return {"status": "ok", "ready": False}

tasks = []
next_task_id = 1
@app.get("/tasks")
def get_tasks():
    return tasks

class TaskCreate(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def reject_blank_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Title must not be blank")
        return value

@app.post("/tasks", status_code=201)
def create_task(task: TaskCreate):
    global next_task_id 

    new_task = {
        "id": next_task_id,
        "title": task.title,
        "completed": False,
    }

    tasks.append(new_task)
    next_task_id += 1
    logger.info("task_created id=%s", new_task["id"])
    return new_task

@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
            return task

    raise HTTPException(status_code=404, detail="Task not found")

@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int):
    for index, task in enumerate(tasks):
        if task["id"] == task_id:
            tasks.pop(index)
            logger.info("task_deleted id=%s", task_id)
            return 
            
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, 
        detail="Task not found"
    )

class TaskUpdate(BaseModel):
    title: str | None = None
    completed: StrictBool = False

    @field_validator("title")
    @classmethod
    def reject_blank_title(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError("Title must not be blank")
        return value

@app.patch("/tasks/{task_id}")
def update_task(task_id: int, update: TaskUpdate):
    task = get_task(task_id)

    changes = update.model_dump(exclude_unset=True)
    task.update(changes)
    logger.info("task_updated id=%s", task_id)
    return task