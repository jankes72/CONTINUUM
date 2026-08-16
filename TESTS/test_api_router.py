"""Sealed API routing tests."""

from __future__ import annotations

import unittest
from API.interfaces.contracts import ApiRoutingError
from API.router import ApiRouter


class ApiRouterTests(unittest.TestCase):
    def test_routes_are_unique_and_sealed(self) -> None:
        router = ApiRouter(); handler = lambda request: request
        router.register("module.b", "echo", handler)
        with self.assertRaises(ApiRoutingError): router.register("module.b", "echo", handler)
        router.seal()
        with self.assertRaises(ApiRoutingError): router.register("module.b", "other", handler)


if __name__ == "__main__": unittest.main()
