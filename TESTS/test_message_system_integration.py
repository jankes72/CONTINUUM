"""Acceptance tests for the minimum Stage 4 communication outcome."""

from __future__ import annotations

from datetime import datetime, timezone
import unittest

from MESSAGE_SYSTEM.message_core import (
    CorrelationError,
    EventDeliveryError,
    Message,
    MessageBus,
    MessageBusState,
    MessagePriority,
    MessageType,
    ReentrantDispatchError,
    UnknownEndpointError,
)


def message(identifier: str, kind: MessageType, **overrides: object) -> Message:
    defaults: dict[str, object] = {
        "protocol_version": 1,
        "message_id": f"msg_{identifier * 32}",
        "message_type": kind,
        "sender": "module.a",
        "receiver": "module.b" if kind is not MessageType.EVENT else None,
        "topic": "system.changed" if kind is MessageType.EVENT else None,
        "correlation_id": None,
        "created_at": datetime.now(timezone.utc),
        "priority": MessagePriority.NORMAL,
        "payload": {"value": 1},
    }
    defaults.update(overrides)
    return Message(**defaults)  # type: ignore[arg-type]


class MessageSystemIntegrationTests(unittest.TestCase):
    def test_request_response_and_event_delivery_prove_module_communication(self) -> None:
        request = message("a", MessageType.REQUEST)
        response = message("b", MessageType.RESPONSE, sender="module.b", receiver="module.a", correlation_id=request.message_id)
        received: list[str] = []
        bus = MessageBus()
        bus.register_endpoint("module.b", lambda value: response)
        bus.subscribe("system.changed", "module.c", lambda value: received.append(value.message_id))
        bus.start()
        self.assertEqual(response, bus.request(request))
        report = bus.publish(message("c", MessageType.EVENT))
        self.assertEqual((1, 1, ()), (report.attempted, report.delivered, report.failures))
        self.assertEqual(["msg_" + "c" * 32], received)
        bus.close()
        self.assertEqual(MessageBusState.CLOSED, bus.state)

    def test_partial_event_failure_reports_and_continues(self) -> None:
        seen: list[str] = []
        bus = MessageBus()
        bus.subscribe("system.changed", "module.bad", lambda value: (_ for _ in ()).throw(ValueError("private")))
        bus.subscribe("system.changed", "module.good", lambda value: seen.append(value.message_id))
        bus.start()
        with self.assertRaises(EventDeliveryError) as caught:
            bus.publish(message("d", MessageType.EVENT))
        self.assertEqual((2, 1, 1), (caught.exception.report.attempted, caught.exception.report.delivered, len(caught.exception.report.failures)))
        self.assertEqual(["msg_" + "d" * 32], seen)

    def test_reentrant_dispatch_is_rejected_before_nested_mutation(self) -> None:
        request = message("e", MessageType.REQUEST)
        bus = MessageBus()
        def handler(value: Message) -> Message:
            with self.assertRaises(ReentrantDispatchError): bus.publish(message("f", MessageType.EVENT))
            return message("f", MessageType.RESPONSE, sender="module.b", receiver="module.a", correlation_id=value.message_id)
        bus.register_endpoint("module.b", handler); bus.start()
        self.assertEqual("msg_" + "f" * 32, bus.request(request).message_id)

    def test_unknown_endpoint_and_mismatched_response_do_not_leave_queue_work(self) -> None:
        request = message("a", MessageType.REQUEST)
        bus = MessageBus(); bus.start()
        with self.assertRaises(UnknownEndpointError):
            bus.request(request)
        self.assertEqual(0, bus.queue_depth)
        bus.close()

        bad_response = message(
            "b", MessageType.RESPONSE, sender="module.b", receiver="module.a",
            correlation_id="msg_" + "0" * 32,
        )
        bus = MessageBus(); bus.register_endpoint("module.b", lambda value: bad_response); bus.start()
        with self.assertRaises(CorrelationError) as caught:
            bus.request(request)
        self.assertEqual("CORRELATION_MISMATCH", caught.exception.reason_code)
        self.assertEqual(0, bus.queue_depth)
        bus.close()


if __name__ == "__main__":
    unittest.main()
