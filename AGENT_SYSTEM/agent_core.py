"""Immutable local role descriptors for the minimal Agent System."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AgentValidationError(ValueError): pass
class AgentNotFoundError(LookupError): pass
class DuplicateAgentError(AgentValidationError): pass


class AgentRole(str, Enum):
    DIRECTOR = "DIRECTOR"
    PLANNER = "PLANNER"
    RESEARCHER = "RESEARCHER"
    DEVELOPER = "DEVELOPER"
    VALIDATOR = "VALIDATOR"


class AgentStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    DISABLED = "DISABLED"


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise AgentValidationError(f"invalid {field}")
    return value


@dataclass(frozen=True, slots=True)
class AgentSnapshot:
    agent_id: str
    role: AgentRole
    name: str
    capabilities: tuple[str, ...]
    status: AgentStatus = AgentStatus.AVAILABLE

    def __post_init__(self) -> None:
        _text(self.agent_id, "agent id")
        _text(self.name, "agent name")
        if not isinstance(self.role, AgentRole) or not isinstance(self.status, AgentStatus):
            raise AgentValidationError("invalid role or status")
        if not isinstance(self.capabilities, tuple) or not self.capabilities:
            raise AgentValidationError("invalid capabilities")
        for capability in self.capabilities:
            _text(capability, "capability")
