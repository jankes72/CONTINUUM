# Stage 11 Workflow Engine Context
Binding files are `workflow_manager.py` and `execution_engine.py`; the minimal
scope is in-memory ordered workflow definitions and explicit synchronous
registered-step execution. No task, agent, model, command, filesystem,
database or background-worker integration is introduced.
