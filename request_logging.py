from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

import logging
from time import perf_counter

logger = logging.getLogger("task_tracker.requests")

class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started_at = perf_counter()
        status_code = None

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_logging(message: Message) -> None:
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id

            await send(message)

            if (
                message["type"] == "http.response.body"
                and not message.get("more_body", False)
            ):
                duration_ms = (perf_counter() - started_at) * 1000

                logger.info(
                    "request_completed method=%s path=%r status=%s "
                    "duration_ms=%.3f request_id=%s",
                    scope["method"],
                    scope["path"],
                    status_code,
                    duration_ms,
                    request_id,
                    extra={
                        "request_id": request_id,
                        "http_method": scope["method"],
                        "path": scope["path"],
                        "status_code": status_code,
                        "duration_ms": duration_ms,
                    },
                )

        await self.app(scope, receive, send_with_logging)
