from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator, StrictBool
import logging, os
import task_repository as repository
import psycopg
from database import get_connection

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

@app.exception_handler(psycopg.OperationalError)
async def handle_database_connection_error(
    request: Request,
    exc: psycopg.OperationalError,
) -> JSONResponse:
    sqlstate = exc.sqlstate
    is_connection_error = (
        sqlstate is None
        or sqlstate.startswith("08")
        or sqlstate in {"57P01", "57P02", "57P03"}
    )

    if not is_connection_error:
        raise exc

    logger.warning(
        "database_connection_failed method=%s path=%s error_type=%s sqlstate=%s",
        request.method,
        request.url.path,
        type(exc).__name__,
        sqlstate,
    )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Database unavailable"},
    )

@app.get("/health", tags=["system"])
def health_check() -> dict:
    return {"status": "ok"}

@app.get("/ready", tags=["system"])
def readiness_check() -> dict:
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
    except psycopg.Error:
        logger.warning("database_readiness_failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from None

    return {"status": "ok", "ready": True}

class TaskCreate(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def reject_blank_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Title must not be blank")
        return value

class TaskUpdate(BaseModel):
    title: str | None = None
    completed: StrictBool = False

    @field_validator("title")
    @classmethod
    def reject_blank_title(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError("Title must not be blank")
        return value

@app.get("/tasks")
def get_tasks():
    return repository.list_tasks()


@app.post("/tasks", status_code=201)
def create_task(task: TaskCreate):
    new_task = repository.create_task(task.title)
    logger.info("task_created id=%s", new_task["id"])
    return new_task


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    task = repository.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    deleted = repository.delete_task(task_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="Task not found")
    logger.info("task_deleted id=%s", task_id)
    return


@app.patch("/tasks/{task_id}")
def update_task(task_id: int, update: TaskUpdate):
    changes = update.model_dump(exclude_unset=True)
    task = repository.update_task(task_id, **changes)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    logger.info("task_updated id=%s", task_id)
    return task
