# Architecture and engineering decisions

## Runtime model

- One process owns the assistant state, event bus, memory connection, voice pipeline and UI
  (when the UI is used). The daemon runs the same engine headlessly.
- Background threads handle wake listening, speech synthesis and health checks. Qt signals
  carry bus events from those threads into the GUI main thread; no worker touches widgets.
- Models are lazy-loaded: only the tiny int8 wake/STT model is active while idle. The larger
  command STT model loads on the first utterance; the LLM lives in a separate Ollama server
  process and is not loaded at boot.

## Request flow

```text
microphone → VAD → tiny STT → wake phrase match
                                  ↓
                          assistant.wake()
                                  ↓
                     VAD → command STT → text
                                  ↓
             Planner (deterministic split on "then", "keyin", "затем")
                                  ↓
     IntentRouter: safety rules → shortcuts → LLM structured tool choice
                                  ↓
        Assistant confirmation gate (if tool.risk / needs_confirmation)
                                  ↓
       ToolRegistry.execute → SecurityPolicy → computer/ or skills/ module
                                  ↓
        ToolResult → assistant response → memory + event bus → Piper TTS
```

## Why deterministic rules first

Safety-critical phrases (sleep, shutdown, cancel, pause) must work even when Ollama is
offline and must not depend on probabilistic interpretation. The LLM only proposes a tool
name and literal arguments; `IntentRouter` accepts it only if the tool exists in the registry.

## Modules

| Module | Responsibility |
|---|---|
| `core/security.py` | sandbox, command allowlist, URL validation, redaction |
| `core/tooling.py` | typed tool registry, result type, argument validation |
| `core/assistant.py` | state machine, confirmations, dialogue memory, planning |
| `core/brain.py` | Ollama chat + structured tool selection, honest offline fallback |
| `voice/audio.py` | `arecord`, optional `sounddevice`, WAV file and mock sources |
| `voice/voice_activity.py` | adaptive energy VAD, utterance segmentation |
| `voice/wake_word.py` | fuzzy configurable phrase matching on tiny-model transcripts |
| `voice/pipeline.py` | wake loop, conversation loop, interruption, UI commands |
| `memory/` | SQLite schema and high-level memory API |
| `computer/` | sandboxed computer-control tools |
| `interface/` | Qt UI, custom visualizer, settings dialog |
| `services/` | startup integration, health monitor |
| `skills/` | search, productivity and coding helpers |

## Data model

SQLite tables: `preferences`, `conversations`, `memories`, `shortcuts`, `command_stats`,
`audit_log`. WAL mode and short-lived connections keep writes safe across threads. Audio is
never stored by default. Secrets are rejected from preferences and redacted in audit entries.

## Extension points

- Add a tool in `computer/` or `skills/`, return `ToolResult`, register it in `bootstrap.py`.
- Add wake aliases in `voice/wake_word.py`.
- Add languages by extending `Settings.supported_languages`, the brain system prompt and a
  Piper/STT model choice.
- Swap TTS or STT engines by implementing the same method signatures used by the pipeline.
