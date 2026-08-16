"""Volatile validated experience storage for CONTINUUM Stage 6."""
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
import re, threading, unicodedata
from types import MappingProxyType
from typing import Any

class MemoryError(Exception): pass
class DuplicateMemoryError(MemoryError): pass
class MemoryValidationError(MemoryError): pass

_SECRET=re.compile(r"secret|password|token|credential|authorization|cookie",re.I)
def _freeze(v: Any, depth: int=0, count: list[int]|None=None) -> Any:
    count=[0] if count is None else count
    if depth > 16: raise MemoryValidationError("depth")
    count[0]+=1
    if count[0]>4096: raise MemoryValidationError("nodes")
    if type(v) in (type(None), bool, int, str):
        if type(v) is str and len(v)>8192: raise MemoryValidationError("string")
        return v
    if isinstance(v, Mapping):
        copied={}
        for k,x in v.items():
            if type(k) is not str or _SECRET.search(k): raise MemoryValidationError("key")
            copied[k]=_freeze(x,depth+1,count)
        return MappingProxyType(copied)
    if type(v) in (list,tuple): return tuple(_freeze(x,depth+1,count) for x in v)
    raise MemoryValidationError("value")

@dataclass(frozen=True, slots=True)
class MemoryRecord:
    memory_id: str; source: str; kind: str; created_at: datetime; data: Mapping[str, Any]
    def __post_init__(self) -> None:
        if type(self.memory_id) is not str or not re.fullmatch(r"mem_[0-9a-f]{32}", self.memory_id): raise MemoryValidationError("memory_id")
        if any(type(x) is not str or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", x) for x in (self.source,self.kind)): raise MemoryValidationError("label")
        if type(self.created_at) is not datetime or self.created_at.tzinfo is None or self.created_at.utcoffset()!=timedelta(0): raise MemoryValidationError("created_at")
        if not isinstance(self.data, Mapping): raise MemoryValidationError("data")
        object.__setattr__(self,"data",_freeze(self.data))

@dataclass(frozen=True, slots=True)
class ConsolidationReport:
    input_count:int; output_count:int; duplicate_count:int

class MemoryManager:
    def __init__(self)->None: self._lock=threading.RLock(); self._records: list[MemoryRecord]=[]; self._ids:set[str]=set()
    def store(self, record: MemoryRecord)->None:
        if type(record) is not MemoryRecord: raise TypeError("record")
        with self._lock:
            if record.memory_id in self._ids: raise DuplicateMemoryError()
            self._records.append(record); self._ids.add(record.memory_id)
    def retrieve(self, source: str|None=None, kind: str|None=None)->tuple[MemoryRecord,...]:
        if source is not None and type(source) is not str: raise TypeError("source")
        if kind is not None and type(kind) is not str: raise TypeError("kind")
        with self._lock: return tuple(r for r in self._records if (source is None or r.source==source) and (kind is None or r.kind==kind))
    def consolidate(self)->ConsolidationReport:
        with self._lock:
            before=len(self._records); kept=[]; seen=set()
            for r in self._records:
                key=(r.source,r.kind,repr(r.data))
                if key not in seen: seen.add(key); kept.append(r)
            self._records=kept; self._ids={r.memory_id for r in kept}
            return ConsolidationReport(before,len(kept),before-len(kept))
