# Troubleshooting

## `./run.sh diagnose` shows local AI failed

- Start Ollama: `ollama serve` (check `systemctl --user status ollama` if installed as service).
- Pull the configured model: `ollama pull qwen2.5:3b-instruct`.
- Check the host in Settings (`http://127.0.0.1:11434` by default).

## Wake phrase is not detected

- Verify capture: `arecord -l` and `arecord -r 16000 -c 1 -f S16_LE -d 2 test.wav`.
- The tiny STT model sometimes hears the name as "buren chee" or "biren chee"; these variants
  are recognized automatically. Check the UI conversation panel for the actual transcript.
- Increase `mic_sensitivity` (0.1–10) or reduce `wake_similarity` (default 0.72).
- Change `audio_device` to the correct ALSA device (for example `hw:1,6` for DMIC16kHz).
- Check that the daemon is running: `./run.sh startup status` or `./run.sh status`.

## No spoken responses

- Piper voices download on first use; check `~/.local/share/birinchi/voices`.
- Re-download: `.venv/bin/python scripts/fetch_voices.py --languages en ru`.
- If Piper is unavailable, `spd-say` is used. Set `tts_engine: "espeak"` to force it.
- Check `aplay -l` for an output device; use headphones or a speaker.

## Speech recognition errors

- First STT use downloads a model into `~/.local/share/birinchi/models`.
- For low RAM use `stt_model: "tiny"` and `wake_model: "tiny"`.
- Ensure the model download completed; delete a `.part` file and retry if interrupted.

## UI does not appear

- The assistant can run headless: `./run.sh daemon`.
- For Qt display errors on Wayland, try `QT_QPA_PLATFORM=xcb ./run.sh`.
- The system tray may be unavailable; the window still works.

## Startup service not active

```bash
./run.sh startup status
./run.sh startup disable
./run.sh startup enable
journalctl --user -u birinchi.service -f
```

## Confirmation prompts keep expiring

Speak or type `yes` within 60 seconds, or repeat the command. Do not pass `confirmed=true` in
a typed command — it is intentionally stripped unless the confirmation flow was completed.

## File operations are refused

Paths must be under `allowed_roots` (home by default), and files such as `.env` or SSH keys
are denied intentionally. Use a path inside your home directory.
