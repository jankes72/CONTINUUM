"""Ordering and capacity checks for the Stage 4 queue."""

from __future__ import annotations

from datetime import datetime, timezone
import unittest

from MESSAGE_SYSTEM.message_core import Message, MessagePriority, MessageQueueFullError, MessageType
from MESSAGE_SYSTEM.queue import MessageQueue


def make(identifier: str, priority: MessagePriority) -> Message:
    return Message(1, "msg_" + identifier * 32, MessageType.EVENT, "module.a", None, "system.changed", None, datetime.now(timezone.utc), priority, {})


class MessageQueueTests(unittest.TestCase):
    def test_priority_then_fifo_and_backpressure(self) -> None:
        queue = MessageQueue(2)
        queue.put(make("a", MessagePriority.NORMAL)); queue.put(make("b", MessagePriority.HIGH))
        with self.assertRaises(MessageQueueFullError): queue.put(make("c", MessagePriority.LOW))
        self.assertEqual("msg_" + "b" * 32, queue.get().message.message_id)
        self.assertEqual("msg_" + "a" * 32, queue.get().message.message_id)


if __name__ == "__main__": unittest.main()
