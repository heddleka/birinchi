# BIRINCHI

**O‘zbekcha qo‘llanma: [README.UZ.md](README.UZ.md)**

**A free, open-source, local-first personal AI voice assistant for computer control.**

BIRINCHI runs on your laptop, listens for **“Hey Birinchi”**, understands natural voice
commands in Uzbek, English and Russian, replies with offline speech synthesis and performs
authorized computer operations. It starts automatically after login, keeps skills and
conversation history in SQLite, and never requires a paid API.

> Honest scope: BIRINCHI listens whenever the computer is powered on and the user session is
> running. It **cannot** listen after a full shutdown or in modern sleep (S3/s2idle) states
> unless specific hardware firmware support exists. See [docs/hardware.md](docs/hardware.md).

---

## Highlights

- **Wake word**: configurable phrase, tiny local STT model + energy VAD, low idle CPU/RAM.
- **Voice pipeline**: ALSA `arecord` capture → faster-whisper → structured routing → Ollama →
  Piper TTS with an offline `spd-say` fallback. Barge-in interruption is supported.
- **AI brain**: local Ollama model (`qwen2.5:3b-instruct` by default). The model returns
  *structured tool choices*; it never produces shell strings that are executed directly.
- **Computer control**: applications, files, browser, system telemetry, volume/brightness,
  power actions and a strictly allowlisted terminal tool.
- **Memory**: SQLite persistence for preferences, conversation context, facts, tasks,
  shortcuts, command statistics and an audit log.
- **Safety**: path sandbox, sensitive-file denial, recoverable Trash only, explicit
  confirmations for destructive/reboot/shutdown actions, secret redaction.
- **Interface**: custom PySide6 “nebula” UI with animated circular visualizer, telemetry,
  conversation panel, live status, settings and system tray.
- **Automation**: systemd **user** service with automatic restart, optional UI autostart,
  Windows startup architecture, safe sleep command.

---

## Quick start (Ubuntu)

Tested on Ubuntu 26.04 with Python 3.12 (uv-managed), i5-13420H, 16 GB RAM.

```bash
git clone https://github.com/<your-user>/birinchi-ai.git
cd birinchi-ai
./install.sh
```

The installer is non-destructive: it preserves existing `config.json`, creates an isolated
`.venv`, installs dependencies and downloads Piper voices. It never uses `sudo`.

Install Ollama (choose one):

```bash
# With sudo available:
curl -fsSL https://ollama.com/install.sh | sh

# Without sudo (installs into ~/.local):
BIRINCHI_INSTALL_OLLAMA=1 ./install.sh
export PATH="$HOME/.local/bin:$PATH"
```

Then start the local model server and pull a model once:

```bash
ollama serve &
ollama pull qwen2.5:3b-instruct
```

Launch:

```bash
./run.sh              # desktop interface
./run.sh daemon       # headless background listener
./run.sh startup enable   # start assistant + local Ollama automatically after login
./run.sh diagnose     # environment checks
```

See [docs/installation.md](docs/installation.md) for Windows notes, microphone permissions,
GPU setup and offline operation. Publishing to GitHub: [docs/github.md](docs/github.md).

---

## Using BIRINCHI

Say **“Hey Birinchi”**, then a command. The response is spoken and shown in the UI.
You can also type commands into the interface.

| Say | Action |
|---|---|
| `open firefox` / `open the file manager` | Launch an allowlisted app |
| `close firefox` | Close an app (asks confirmation) |
| `search the web for python tips` | Open a browser search |
| `find file report` | Search files in allowed folders |
| `read file ~/notes/todo.md` | Read a UTF-8 text file |
| `set volume to 40` / `set brightness to 70` | Adjust output volume / display brightness |
| `show cpu usage` / `what is my battery status` | System telemetry |
| `remember that I prefer tea` / `show my memories` | Persistent memory |
| `add a task to call the dentist` / `list my tasks` | Task skill |
| `git status` | Read-only repository status |
| `Birinchi, sleep mode` | Request suspend |
| `stop listening` / `resume listening` | Pause / resume microphone |
| `Birinchi, sleep mode` → `yes` | Confirm a protected power action |

Full list: [docs/commands.md](docs/commands.md).

---

## Architecture

```text
main.py              CLI: ui, daemon, status, diagnose, startup, tests
config.py            JSON config + BIRINCHI_* environment overrides
core/                brain (Ollama), router, planner, security, assistant, tooling
voice/               audio backends, VAD, wake word, STT, TTS, pipeline
computer/            applications, files, browser, system, terminal
memory/              SQLite database and high-level memory manager
interface/           PySide6 window, animated components, settings, theme
skills/              search, productivity, coding
services/            startup integration, health monitor/logging
scripts/             install, voice download, Ollama bootstrap, environment check
tests/               70+ unit/integration tests with mocked hardware
docs/                installation, architecture, commands, security, hardware, troubleshooting
```

Detailed decisions: [docs/architecture.md](docs/architecture.md).

---

## Security and privacy

- Microphone audio is processed **locally** and is never uploaded. Audio is not saved by
  default (`store_audio = false`).
- Only explicit tool calls are executed. The LLM selects a tool name plus literal arguments;
  a deterministic router and `core/security.py` validate everything first.
- Terminal commands are restricted to an allowlist of read-only utilities; shell
  metacharacters and arbitrary executables are rejected.
- Paths are confined to `allowed_roots` (home by default); SSH keys, `.env` files and other
  secrets are denied. Deletions use recoverable `gio trash` with confirmation.
- Reboot/shutdown, destructive file moves and closing applications require spoken or typed
  confirmation that expires after 60 seconds.
- Credentials are redacted from logs and chat history.

Threat model and limitations: [docs/security.md](docs/security.md).

---

## Configuration

Settings live at `~/.config/birinchi/config.json`. Environment variables
(`BIRINCHI_MODEL`, `BIRINCHI_WAKE_PHRASE`, `BIRINCHI_AUDIO_BACKEND`,
`BIRINCHI_TTS_VOICE`, …) override file values at runtime. Copy `.env.example` for reference.
The Settings button in the UI edits the same live configuration safely.

---

## Tests

```bash
.venv/bin/python -m pytest
# or
./run.sh tests
```

Hardware-dependent parts (microphone, model downloads, speaker playback) are mocked in tests;
integration with real devices is verified with `./run.sh diagnose`.

---

## Known limitations

- Piper has no Uzbek voice; Uzbek replies use the Russian voice as a fallback or `spd-say`
  when available. Recognition supports Uzbek via faster-whisper.
- This test machine has an RTX 2050 but **no NVIDIA driver runtime**, so inference runs on CPU
  with int8 quantization. Install proprietary drivers to use GPU inference.
- Window focus switching needs `wmctrl` or `xdotool` (`sudo apt install wmctrl`).
- Voice wake-up from full shutdown or laptop sleep is not possible on this hardware;
  [docs/hardware.md](docs/hardware.md) explains what would be required.
- Command routing is deterministic-first; the LLM fallback needs Ollama to be running. With
  Ollama offline, core computer commands still work and conversation replies say so honestly.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Issues and pull requests are welcome.

## License

MIT — see [LICENSE](LICENSE). BIRINCHI’s logo/visualizer artwork is original and not derived
from any copyrighted assistant or film property.
