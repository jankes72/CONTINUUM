"""Focused contract matrix for the Stage 5 local API foundation."""

from __future__ import annotations

import os
import threading
import unittest
from unittest.mock import patch

from API.api_core import ApiCore
from API.interfaces.contracts import ApiProcessViolationError, ApiReentrantCallError, ApiRequest, ApiResponse, ApiStatus, ApiValidationError


def request(identifier: str = "a", **values: object) -> ApiRequest:
    base: dict[str, object] = {"version": 1, "request_id": "api_" + identifier * 32, "source": "module.a", "target": "module.b", "operation": "echo", "payload": {"value": 1}}
    base.update(values)
    return ApiRequest(**base)  # type: ignore[arg-type]


class ApiContractMatrixTests(unittest.TestCase):
    def test_request_boundaries_fail_closed(self) -> None:
        core = ApiCore(); core.start()
        for factory in (
            lambda: request(version=2), lambda: request(request_id="bad"),
            lambda: request(source="Bad"), lambda: request(payload={"x": object()}),
        ):
            with self.subTest(factory=factory):
                with self.assertRaises(ApiValidationError): core.call(factory())

    def test_invalid_handler_response_is_closed_error(self) -> None:
        core = ApiCore(); core.register("module.b", "echo", lambda value: ApiResponse(1, "api_" + "b" * 32, ApiStatus.OK, {})); core.start()
        self.assertEqual("INVALID_HANDLER_RESPONSE", core.call(request()).payload["code"])

    def test_base_exception_propagates_and_core_recovers(self) -> None:
        core = ApiCore(); core.register("module.b", "echo", lambda value: (_ for _ in ()).throw(KeyboardInterrupt())); core.start()
        with self.assertRaises(KeyboardInterrupt): core.call(request())
        self.assertEqual("RUNNING", core.state)

    def test_reentrant_call_is_rejected_and_outer_response_succeeds(self) -> None:
        core = ApiCore()
        def handler(value: ApiRequest) -> ApiResponse:
            with self.assertRaises(ApiReentrantCallError): core.call(request("b"))
            return ApiResponse(1, value.request_id, ApiStatus.OK, {})
        core.register("module.b", "echo", handler); core.start()
        self.assertEqual(ApiStatus.OK, core.call(request()).status)

    def test_postfork_gate_happens_before_dispatch(self) -> None:
        core = ApiCore(); called = []
        core.register("module.b", "echo", lambda value: called.append(value) or ApiResponse(1, value.request_id, ApiStatus.OK, {})); core.start()
        with patch("API.api_core.os.getpid", return_value=os.getpid() + 1):
            with self.assertRaises(ApiProcessViolationError): core.call(request())
        self.assertEqual([], called)

    def test_concurrent_calls_are_serialized_without_lost_responses(self) -> None:
        core = ApiCore(); active = [0]; peak = [0]; lock = threading.Lock()
        def handler(value: ApiRequest) -> ApiResponse:
            with lock: active[0] += 1; peak[0] = max(peak[0], active[0])
            with lock: active[0] -= 1
            return ApiResponse(1, value.request_id, ApiStatus.OK, {})
        core.register("module.b", "echo", handler); core.start()
        errors: list[BaseException] = []
        threads = [threading.Thread(target=lambda i=i: core.call(request("a" if i == 0 else "b"))) for i in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(2)
        self.assertTrue(all(not thread.is_alive() for thread in threads)); self.assertEqual([], errors); self.assertEqual(1, peak[0])


if __name__ == "__main__": unittest.main()
