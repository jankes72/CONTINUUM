"""Lifecycle checks for the Stage 4 MessageBus facade."""

from __future__ import annotations

import unittest

from MESSAGE_SYSTEM.message_core import MessageBus, MessageBusState, MessageBusStateError


class MessageBusLifecycleTests(unittest.TestCase):
    def test_created_running_closed_state_table(self) -> None:
        bus = MessageBus(); self.assertEqual(MessageBusState.CREATED, bus.state)
        bus.start(); bus.start(); self.assertEqual(MessageBusState.RUNNING, bus.state)
        bus.close(); bus.close(); self.assertEqual(MessageBusState.CLOSED, bus.state)
        with self.assertRaises(MessageBusStateError): bus.start()


if __name__ == "__main__": unittest.main()
