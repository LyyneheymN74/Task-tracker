from fastapi import FastAPI, HTTPException, Request, status, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator, StrictBool
import logging, os
import task_repository as repository
import psycopg
from database import get_connection
from request_logging import RequestLoggingMiddleware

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
        "database_connection_failed method=%s path=%r "
        "error_type=%s sqlstate=%s request_id=%s",
        request.method,
        request.url.path,
        type(exc).__name__,
        sqlstate,
        request.state.request_id,
        extra={"request_id": request.state.request_id},
    )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Database unavailable"},
    )

@app.get("/health", tags=["system"])
def health_check() -> dict:
    return {"status": "ok"}

@app.get("/ready", tags=["system"])
def readiness_check(request: Request) -> dict:
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
    except psycopg.Error:
        logger.warning(
            "database_readiness_failed request_id=%s",
            request.state.request_id,
            extra={"request_id": request.state.request_id},
        )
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
def get_tasks(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=2**63 - 1),
):
    return repository.list_tasks(limit=limit, offset=offset)


@app.post("/tasks", status_code=201)
def create_task(task: TaskCreate, request: Request):
    new_task = repository.create_task(task.title)
    logger.info(
        "task_created id=%s request_id=%s",
        new_task["id"],
        request.state.request_id,
        extra={"request_id": request.state.request_id},
    )
    return new_task


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    task = repository.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, request: Request):
    deleted = repository.delete_task(task_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="Task not found")
    logger.info(
        "task_deleted id=%s request_id=%s",
        task_id,
        request.state.request_id,
        extra={"request_id": request.state.request_id},
    )
    return


@app.patch("/tasks/{task_id}")
def update_task(task_id: int, update: TaskUpdate, request: Request):
    changes = update.model_dump(exclude_unset=True)
    task = repository.update_task(task_id, **changes)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    logger.info(
        "task_updated id=%s request_id=%s",
        task_id,
        request.state.request_id,
        extra={"request_id": request.state.request_id},
    )
    return task

# Wrap the complete app so generated error responses also receive request IDs.
app = RequestLoggingMiddleware(app)
