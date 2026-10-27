"""Controlled synchronous in-process API facade; it exposes no network listener."""

from __future__ import annotations

import logging
import os
import re
import threading
from collections.abc import Callable

from API.interfaces.contracts import ApiError, ApiProcessViolationError, ApiReentrantCallError, ApiRequest, ApiResponse, ApiRoutingError, ApiStateError, ApiStatus, ApiValidationError
from API.router import ApiHandler, ApiRouter

_REQUEST_ID = re.compile(r"api_[0-9a-f]{32}\Z")
_NAME = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")


class ApiState(str):
    CREATED = "CREATED"; RUNNING = "RUNNING"; CLOSED = "CLOSED"


class ApiCore:
    def __init__(self, *, logger: logging.Logger | None = None) -> None:
        if logger is not None and not isinstance(logger, logging.Logger): raise TypeError("logger")
        self._lock = threading.RLock(); self._pid = os.getpid(); self._logger = logger or logging.getLogger("continuum.api")
        self._router = ApiRouter(); self._state = ApiState.CREATED; self._active = False

    @property
    def state(self) -> str:
        self._pid_gate()
        with self._lock: return self._state

    def _pid_gate(self) -> None:
        if os.getpid() != self._pid: raise ApiProcessViolationError()

    def _gate(self, operation: str) -> None:
        if self._active: raise ApiReentrantCallError()
        if self._state == ApiState.CLOSED: raise ApiStateError("CLOSED")

    def register(self, target: str, operation: str, handler: ApiHandler) -> None:
        self._pid_gate()
        with self._lock:
            self._gate("register")
            if self._state != ApiState.CREATED: raise ApiStateError("ROUTER_SEALED")
            self._router.register(target, operation, handler)

    def start(self) -> None:
        self._pid_gate()
        with self._lock:
            self._gate("start")
            if self._state == ApiState.RUNNING: return
            self._router.seal(); self._state = ApiState.RUNNING

    def _validate(self, request: ApiRequest) -> None:
        if type(request) is not ApiRequest: raise TypeError("request")
        if type(request.version) is not int or request.version != 1: raise ApiValidationError("UNSUPPORTED_VERSION")
        if type(request.request_id) is not str or not _REQUEST_ID.fullmatch(request.request_id): raise ApiValidationError("INVALID_FORMAT")
        if any(type(value) is not str or not _NAME.fullmatch(value) for value in (request.source, request.target, request.operation)): raise ApiValidationError("INVALID_FORMAT")

    def call(self, request: ApiRequest) -> ApiResponse:
        self._pid_gate()
        with self._lock:
            self._gate("call")
            if self._state != ApiState.RUNNING: raise ApiStateError("NOT_RUNNING")
            self._validate(request); self._active = True
            try:
                try: response = self._router.dispatch(request)
                except ApiRoutingError as error: return ApiResponse(1, request.request_id, ApiStatus.ERROR, {"code": error.reason_code})
                except Exception: return ApiResponse(1, request.request_id, ApiStatus.ERROR, {"code": "HANDLER_FAILED"})
                if type(response) is not ApiResponse or response.version != 1 or response.request_id != request.request_id or response.status is not ApiStatus.OK: return ApiResponse(1, request.request_id, ApiStatus.ERROR, {"code": "INVALID_HANDLER_RESPONSE"})
                return response
            finally: self._active = False

    def close(self) -> None:
        self._pid_gate()
        with self._lock:
            if self._state == ApiState.CLOSED: return
            self._gate("close"); self._state = ApiState.CLOSED
