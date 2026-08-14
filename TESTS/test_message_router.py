"""Registry sealing checks for the Stage 4 router."""

from __future__ import annotations

import unittest

from MESSAGE_SYSTEM.message_core import DuplicateEndpointError
from MESSAGE_SYSTEM.router import MessageRouter
from MESSAGE_SYSTEM.validator import MessageValidator


class MessageRouterTests(unittest.TestCase):
    def test_registration_is_unique_and_sealed(self) -> None:
        router = MessageRouter(MessageValidator())
        router.register_endpoint("module.a", lambda value: None)
        with self.assertRaises(DuplicateEndpointError): router.register_endpoint("module.a", lambda value: None)
        router.seal()
        with self.assertRaisesRegex(Exception, "REGISTRY_SEALED"):
            router.register_endpoint("module.b", lambda value: None)


if __name__ == "__main__": unittest.main()
