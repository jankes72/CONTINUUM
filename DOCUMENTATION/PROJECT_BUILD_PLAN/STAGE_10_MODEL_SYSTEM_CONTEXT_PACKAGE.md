# Stage 10 — Model System Context Package

Binding scope: `MODEL_SYSTEM/model_loader.py`, `model_router.py` and
`model_registry.py`; goal: integrate AI models; outcome: SSI manages models.

Observed local inventory contains `qwen2.5:14b` (9 GB), `qwen2.5:7b`, and
`qwen2.5-coder:7b`. `qwen2.5:14b` remains the exact 00B
LOCAL_HEAVY_FALLBACK entry; it must not be replaced by a 7B model. The two 7B
models are separate registry entries: general local analysis and local coding.
Routing must be explicit by profile and must never silently substitute a 7B
model for the 14B fallback.

The public Ollama catalogue is treated as remote metadata only. It is not a
request to download hundreds of model weights. Local execution is restricted
to `qwen2.5:7b` for general ant work, `qwen2.5-coder:7b` for programming-ant
work, and `qwen2.5:14b` as the retained heavy fallback. No other catalogue
entry may be pulled, selected, or run automatically.

The implementation must be stdlib-only and testable with an injected HTTP
transport. It may read a controlled registry and call the local Ollama
`/api/generate` endpoint only after explicit invocation. It must not download
models, start/stop Ollama, execute model output, expose secrets, or connect
agents/tasks/workflows automatically. Network failure must be a typed local
error, not a fallback to a remote provider.
