"""In-memory registry for static internal Agent System roles."""

from __future__ import annotations

from threading import RLock

from .agent_core import AgentNotFoundError, AgentSnapshot, AgentStatus, AgentValidationError, DuplicateAgentError


class AgentManager:
    def __init__(self) -> None:
        self._lock = RLock()
        self._agents: dict[str, AgentSnapshot] = {}

    @staticmethod
    def _copy(agent: AgentSnapshot) -> AgentSnapshot:
        return AgentSnapshot(agent.agent_id, agent.role, agent.name, tuple(agent.capabilities), agent.status)

    def register(self, agent: AgentSnapshot) -> AgentSnapshot:
        if not isinstance(agent, AgentSnapshot):
            raise AgentValidationError("agent must be AgentSnapshot")
        with self._lock:
            if agent.agent_id in self._agents:
                raise DuplicateAgentError("duplicate agent")
            self._agents[agent.agent_id] = self._copy(agent)
            return self._copy(agent)

    def get(self, agent_id: str) -> AgentSnapshot:
        with self._lock:
            if type(agent_id) is not str or agent_id not in self._agents:
                raise AgentNotFoundError("unknown agent")
            return self._copy(self._agents[agent_id])

    def agents(self) -> tuple[AgentSnapshot, ...]:
        with self._lock:
            return tuple(self._copy(agent) for agent in self._agents.values())

    def set_status(self, agent_id: str, status: AgentStatus) -> AgentSnapshot:
        if not isinstance(status, AgentStatus):
            raise AgentValidationError("invalid status")
        with self._lock:
            agent = self.get(agent_id)
            updated = AgentSnapshot(agent.agent_id, agent.role, agent.name, agent.capabilities, status)
            self._agents[agent_id] = updated
            return self._copy(updated)


def default_agents() -> tuple[AgentSnapshot, ...]:
    from .agents.developer_agent import DEVELOPER_AGENT
    from .agents.director_agent import DIRECTOR_AGENT
    from .agents.planner_agent import PLANNER_AGENT
    from .agents.researcher_agent import RESEARCHER_AGENT
    from .agents.validator_agent import VALIDATOR_AGENT
    return (DIRECTOR_AGENT, PLANNER_AGENT, RESEARCHER_AGENT, DEVELOPER_AGENT, VALIDATOR_AGENT)
