"""Sealed local API route registry."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable

from API.interfaces.contracts import ApiRequest, ApiResponse, ApiRoutingError

ApiHandler = Callable[[ApiRequest], ApiResponse]
_NAME = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")


class ApiRouter:
    def __init__(self) -> None:
        self._lock = threading.RLock(); self._routes: dict[tuple[str, str], ApiHandler] = {}; self._sealed = False

    def register(self, target: str, operation: str, handler: ApiHandler) -> None:
        if type(target) is not str or type(operation) is not str or not _NAME.fullmatch(target) or not _NAME.fullmatch(operation): raise ApiRoutingError("INVALID_FORMAT")
        if not callable(handler): raise TypeError("handler")
        with self._lock:
            if self._sealed: raise ApiRoutingError("ROUTER_SEALED")
            key = (target, operation)
            if key in self._routes: raise ApiRoutingError("DUPLICATE_ROUTE")
            self._routes[key] = handler

    def seal(self) -> None:
        with self._lock: self._sealed = True

    def dispatch(self, request: ApiRequest) -> ApiResponse:
        with self._lock: handler = self._routes.get((request.target, request.operation))
        if handler is None: raise ApiRoutingError("UNKNOWN_ROUTE")
        return handler(request)
