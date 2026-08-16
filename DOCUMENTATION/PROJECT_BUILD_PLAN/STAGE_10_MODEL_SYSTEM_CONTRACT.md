# Stage 10 Local Model System Contract v1.0

`model_registry.py` owns three immutable local profiles: `ant_general` →
`qwen2.5:7b`, `ant_programmer` → `qwen2.5-coder:7b`, and
`heavy_fallback` → `qwen2.5:14b`. `model_router.py` selects only an exact
known profile. `model_loader.py` invokes Ollama only through an injected
stdlib HTTP transport. It never downloads, starts, stops or discovers models.
Remote catalogue entries are metadata, not runnable profiles. Failures are
typed and prompt/response contents are never logged.
