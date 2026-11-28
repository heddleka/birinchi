# Installation guide

## Ubuntu / Linux (tested: Ubuntu 26.04)

1. **Requirements**: Python 3.11+ (the installer bootstraps 3.12 with `uv`), a working ALSA
   microphone, 8+ GB RAM (16 GB recommended), and ~5 GB free disk for models/voices.
2. **Install**: `./install.sh`. The script:
   - installs `uv` into `~/.local/bin` if missing,
   - creates `.venv` with Python 3.12,
   - installs `requirements.txt`,
   - writes a default config **only when none exists**,
   - downloads Piper voices (English Amy, Russian Irina),
   - optionally installs Ollama and pulls a model when `BIRINCHI_INSTALL_OLLAMA=1` /
     `BIRINCHI_PULL_MODEL=1`.
3. **Ollama**: start `ollama serve` and run `ollama pull qwen2.5:3b-instruct`.
   Without a model, deterministic commands still work; conversation replies explain the
   missing local model instead of inventing answers.
4. **Microphone check**: `arecord -l` lists capture devices. If the internal DMIC is selected
   incorrectly, set `audio_device` to an ALSA card such as `hw:1,6`.
5. **Launch**: `./run.sh` (UI), `./run.sh daemon` (headless), `./run.sh startup enable`
   (automatic start after login).

### Automatic startup details

`python main.py startup enable` writes a systemd **user** unit to
`~/.config/systemd/user/birinchi.service` with `Restart=always`, then enables and starts it.
When an Ollama binary is present, it also creates `birinchi-ollama.service` (bound to
`127.0.0.1:11434`) and links the assistant service to it, so both come back automatically.
No root access is needed. `startup disable` stops and removes both units but keeps data.
`startup enable-ui` optionally opens the full interface after graphical login via an XDG
autostart entry. Existing unit files are backed up with a timestamp before being replaced.

### Desktop integrations

- Volume: `wpctl` (PipeWire) or `amixer` (ALSA).
- Brightness: `brightnessctl`, falling back to `xrandr --brightness`.
- Window switching: install `wmctrl` or `xdotool`.
- Recoverable trash: `gio trash` (GNOME).

## Windows 11 (architecture ready, not validated on this machine)

Install Python 3.12, then:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\init_config.py
.venv\Scripts\python main.py ui
```

`python main.py startup enable` creates a Startup-folder batch file on Windows. Ollama and
Piper have official Windows builds. Audio capture uses the optional `sounddevice` backend
because `arecord` is Linux-only. WindowsPaths are validated by the same security policy.

## Offline operation

After the model and voices are downloaded, BIRINCHI needs no internet for wake word, STT,
LLM inference, TTS, memory or file control. Web search opens a browser and naturally needs
network access.

## Verify installation

```bash
./run.sh diagnose
.venv/bin/python -m pytest
```
