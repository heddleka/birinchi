# Hardware, performance and power management

## Tested machine

- Acer Nitro V 15, Intel Core i5-13420H (12 logical CPUs), 16 GB RAM.
- NVIDIA GeForce RTX 2050 (4 GB) detected on PCI, but **no NVIDIA kernel driver / device
  nodes** are present (`nvidia-smi` unavailable, `/dev/nvidia*` absent). Inference therefore
  runs on CPU with int8 quantization.
- Microphones: `sof-hda-dsp` analog and DMIC/DMIC16kHz capture devices.
- Ubuntu 26.04, Wayland/GNOME, ALSA + PipeWire utilities present.

## Idle resource strategy

- Wake loop uses 16 kHz mono, 20 ms energy VAD frames and a tiny int8 Whisper model only when
  sound is present. No LLM is loaded while idle.
- The command STT model (`small` by default) and Piper voice are loaded lazily on first use.
- Health checks run once a minute; the Qt visualizer runs at 25 fps only while the UI is open.
- `Settings.stt_device = "auto"` currently resolves to CPU because no NVIDIA runtime exists.
  Install proprietary drivers and set `"cuda"` with a compatible model to use the GPU.

## Sleep / wake reality check

- BIRINCHI is an always-ready assistant **while the laptop is powered on and logged in**.
  A fully shut-down computer cannot run any software or listen to a microphone.
- On modern Linux laptops, suspend freezes user-space processes. The wake listener stops and
  resumes after the machine wakes; it does not detect speech during suspend.
- Voice wake from sleep would require one of:
  - a DSP/always-on audio subsystem with a vendor wake-word firmware and driver, or
  - RTC/alarm or dedicated GPIO wake, followed by resume and a post-resume verification step.
  Neither is available on this machine, so BIRINCHI does **not** claim this capability.
- `sleep_system` uses logind's D-Bus `Suspend` method (with `systemctl suspend` fallback).
  A polkit agent may ask for authentication. BIRINCHI does not disable automatic sleep or
  hold wake locks without user consent.

## Recommended settings for lower-end machines

```json
{
  "stt_model": "tiny",
  "wake_model": "tiny",
  "stt_device": "cpu",
  "wake_chunk_seconds": 2.0,
  "conversation_timeout": 30.0,
  "tts_engine": "auto"
}
```
