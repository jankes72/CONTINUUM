"""Lifecycle facade for volatile memory."""
from __future__ import annotations
import os,threading
from MEMORY_SYSTEM.memory_manager import MemoryManager,MemoryRecord,ConsolidationReport
class MemoryCore:
    def __init__(self)->None: self._pid=os.getpid(); self._lock=threading.RLock(); self._state="CREATED"; self._manager=MemoryManager()
    @property
    def state(self)->str: self._pid_gate(); return self._state
    def _pid_gate(self)->None:
        if os.getpid()!=self._pid: raise RuntimeError("PROCESS_VIOLATION")
    def start(self)->None:
        self._pid_gate(); self._state="RUNNING"
    def _run(self)->None:
        self._pid_gate()
        if self._state!="RUNNING": raise RuntimeError("NOT_RUNNING")
    def store(self,r:MemoryRecord)->None:
        with self._lock: self._run(); self._manager.store(r)
    def retrieve(self,source:str|None=None,kind:str|None=None)->tuple[MemoryRecord,...]:
        with self._lock: self._run(); return self._manager.retrieve(source,kind)
    def consolidate(self)->ConsolidationReport:
        with self._lock: self._run(); return self._manager.consolidate()
    def close(self)->None: self._pid_gate(); self._state="CLOSED"
