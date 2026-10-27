# Stage 15 Bounded Autonomous Operation Contract v1.0

The first final-operation slice is an opt-in, single-threaded control cycle.
It must accept a pre-registered task and agent, use only an injected local
model transport, store an immutable outcome record and emit a validated local
message. It may not invoke shell commands, filesystem writes, migrations or
network transport other than the injected Ollama request. A failed model call
must fail the task without executing model output. The implementation path is
`WORKFLOW_ENGINE/autonomous_operation.py`; it is controller-authorized as the
smallest composition boundary. Tests must use fakes for every external edge.
