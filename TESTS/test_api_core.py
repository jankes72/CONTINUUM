"""Lifecycle tests for ApiCore."""

from __future__ import annotations

import unittest
from API.api_core import ApiCore, ApiStateError


class ApiCoreTests(unittest.TestCase):
    def test_start_and_close_are_idempotent(self) -> None:
        core = ApiCore(); core.start(); core.start(); core.close(); core.close()
        with self.assertRaises(ApiStateError): core.start()


if __name__ == "__main__": unittest.main()
