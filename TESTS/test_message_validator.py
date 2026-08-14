"""Boundary checks for Stage 4 validation and payload isolation."""

from __future__ import annotations

from datetime import datetime, timezone
import unittest

from MESSAGE_SYSTEM.message_core import Message, MessagePriority, MessageType, MessageValidationError
from MESSAGE_SYSTEM.validator import MessageValidator


def request(payload: dict[str, object]) -> Message:
    return Message(1, "msg_" + "a" * 32, MessageType.REQUEST, "module.a", "module.b", None, None, datetime.now(timezone.utc), MessagePriority.NORMAL, payload)


class MessageValidatorTests(unittest.TestCase):
    def test_payload_is_defensively_copied_and_validated(self) -> None:
        source = {"nested": {"value": 1}}
        value = request(source); source["nested"]["value"] = 2  # type: ignore[index]
        self.assertEqual(1, value.payload["nested"]["value"])  # type: ignore[index]
        MessageValidator().validate(value)

    def test_secret_key_spellings_are_rejected(self) -> None:
        for key in ("access_token", "clientSecret", "myAPIToken"):
            with self.subTest(key=key):
                with self.assertRaises(MessageValidationError) as caught:
                    MessageValidator().validate(request({key: "value"}))
            self.assertEqual("FORBIDDEN_KEY_NAME", caught.exception.reason_code)


if __name__ == "__main__":
    unittest.main()
