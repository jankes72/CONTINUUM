"""Bounded, stable priority queue for Stage 4 messages."""

from __future__ import annotations

import heapq
import threading
from dataclasses import dataclass

from MESSAGE_SYSTEM.message_core import (DuplicateQueuedMessageError, Message, MessageQueueClosedError, MessageQueueEmptyError, MessageQueueFullError, MessageQueueNotEmptyError)


@dataclass(frozen=True, slots=True)
class QueuedMessage:
    sequence: int
    message: Message


class MessageQueue:
    def __init__(self, capacity: int = 1024) -> None:
        if type(capacity) is not int: raise TypeError("capacity")
        if not 1 <= capacity <= 65536: raise ValueError("capacity")
        self._capacity, self._lock, self._heap = capacity, threading.RLock(), []
        self._sequence, self._ids, self._closed = 0, set(), False

    @property
    def capacity(self) -> int: return self._capacity
    @property
    def size(self) -> int:
        with self._lock: return len(self._heap)
    @property
    def is_closed(self) -> bool:
        with self._lock: return self._closed

    def put(self, message: Message) -> int:
        if type(message) is not Message: raise TypeError("message")
        with self._lock:
            if self._closed: raise MessageQueueClosedError()
            if len(self._heap) >= self._capacity: raise MessageQueueFullError()
            if message.message_id in self._ids: raise DuplicateQueuedMessageError()
            sequence = self._sequence
            heapq.heappush(self._heap, (int(message.priority), sequence, message))
            self._ids.add(message.message_id); self._sequence += 1
            return sequence

    def get(self) -> QueuedMessage:
        with self._lock:
            if not self._heap: raise MessageQueueEmptyError()
            _, sequence, message = heapq.heappop(self._heap)
            self._ids.remove(message.message_id)
            return QueuedMessage(sequence, message)

    def close(self) -> None:
        with self._lock:
            if self._closed: return
            if self._heap: raise MessageQueueNotEmptyError()
            self._closed = True
