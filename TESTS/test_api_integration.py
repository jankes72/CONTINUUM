"""Stage 5 controlled in-process API acceptance tests."""

from __future__ import annotations

import unittest

from API.api_core import ApiCore, ApiState
from API.interfaces.contracts import ApiRequest, ApiResponse, ApiStatus


def request(identifier: str = "a") -> ApiRequest:
    return ApiRequest(1, "api_" + identifier * 32, "module.a", "module.b", "echo", {"value": "x"})


class ApiIntegrationTests(unittest.TestCase):
    def test_modules_have_controlled_connection(self) -> None:
        core = ApiCore()
        core.register("module.b", "echo", lambda item: ApiResponse(1, item.request_id, ApiStatus.OK, {"result": item.payload["value"]}))
        core.start()
        response = core.call(request())
        self.assertEqual((ApiStatus.OK, "x"), (response.status, response.payload["result"]))
        core.close(); self.assertEqual(ApiState.CLOSED, core.state)

    def test_unknown_route_and_handler_failure_are_closed_responses(self) -> None:
        core = ApiCore(); core.start()
        self.assertEqual("UNKNOWN_ROUTE", core.call(request()).payload["code"])
        core.close()
        core = ApiCore(); core.register("module.b", "echo", lambda item: (_ for _ in ()).throw(ValueError("secret"))); core.start()
        self.assertEqual("HANDLER_FAILED", core.call(request()).payload["code"])


if __name__ == "__main__": unittest.main()
