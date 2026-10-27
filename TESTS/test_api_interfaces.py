"""API contract immutability tests."""

from __future__ import annotations

import unittest
from API.interfaces.contracts import ApiRequest, ApiValidationError


class ApiInterfacesTests(unittest.TestCase):
    def test_payload_is_defensively_frozen(self) -> None:
        source = {"nested": {"value": 1}}
        value = ApiRequest(1, "api_" + "a" * 32, "module.a", "module.b", "echo", source)
        source["nested"]["value"] = 2  # type: ignore[index]
        self.assertEqual(1, value.payload["nested"]["value"])  # type: ignore[index]
        with self.assertRaises(ApiValidationError): ApiRequest(1, "api_" + "b" * 32, "module.a", "module.b", "echo", {"x": b"forbidden"})

    def test_secret_key_names_and_bounds_are_rejected(self) -> None:
        for key in ("access_token", "clientSecret", "myAPIToken"):
            with self.subTest(key=key), self.assertRaises(ApiValidationError) as caught:
                ApiRequest(1, "api_" + "c" * 32, "module.a", "module.b", "echo", {key: "x"})
            self.assertEqual("FORBIDDEN_KEY_NAME", caught.exception.reason_code)
        with self.assertRaises(ApiValidationError):
            ApiRequest(1, "api_" + "d" * 32, "module.a", "module.b", "echo", {"x": "x" * 8193})


if __name__ == "__main__": unittest.main()
