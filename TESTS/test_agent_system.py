"""Tests for the bounded static Stage 8 role registry."""
import unittest
from AGENT_SYSTEM.agent_core import AgentNotFoundError, AgentRole, AgentSnapshot, AgentStatus, AgentValidationError, DuplicateAgentError
from AGENT_SYSTEM.agent_manager import AgentManager, default_agents


class AgentSystemTests(unittest.TestCase):
    def test_default_roles_are_exact_and_ordered(self):
        agents = default_agents()
        self.assertEqual(("director", "planner", "researcher", "developer", "validator"), tuple(item.agent_id for item in agents))
        self.assertEqual(tuple(AgentRole), tuple(item.role for item in agents))

    def test_registration_snapshot_and_status(self):
        manager = AgentManager()
        registered = manager.register(default_agents()[0])
        self.assertIsNot(registered, manager.get("director"))
        self.assertEqual(AgentStatus.AVAILABLE, registered.status)
        self.assertEqual(AgentStatus.DISABLED, manager.set_status("director", AgentStatus.DISABLED).status)
        self.assertEqual(AgentStatus.DISABLED, manager.get("director").status)

    def test_invalid_duplicate_and_unknown_are_rejected(self):
        manager = AgentManager()
        agent = default_agents()[0]
        manager.register(agent)
        with self.assertRaises(DuplicateAgentError): manager.register(agent)
        with self.assertRaises(AgentNotFoundError): manager.get("missing")
        with self.assertRaises(AgentValidationError): manager.set_status("director", "AVAILABLE")  # type: ignore[arg-type]
        with self.assertRaises(AgentValidationError): AgentSnapshot(" ", AgentRole.DIRECTOR, "name", ("cap",))


if __name__ == "__main__": unittest.main()
