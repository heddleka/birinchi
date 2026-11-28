"""System information and safe power/volume/brightness controls."""

from __future__ import annotations

import platform
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any

import psutil

from core.tooling import ToolResult


def _run(args: list[str], timeout: float = 10.0) -> tuple[bool, str]:
    if not shutil.which(args[0]):
        return False, f"{args[0]} is not installed"
    try:
        completed = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"Command failed: {exc}"
    output = (completed.stdout or completed.stderr or "").strip()
    return completed.returncode == 0, output


def system_info() -> ToolResult:
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(str(Path.home()))
    battery = psutil.sensors_battery()
    data: dict[str, Any] = {
        "os": f"{platform.system()} {platform.release()}",
        "hostname": platform.node(),
        "cpu_percent": psutil.cpu_percent(interval=0.3),
        "cpu_cores": psutil.cpu_count(logical=True),
        "ram_percent": memory.percent,
        "ram_used_gb": round(memory.used / (1024 ** 3), 2),
        "ram_total_gb": round(memory.total / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "battery_percent": round(battery.percent, 1) if battery else None,
        "charging": battery.power_plugged if battery else None,
        "uptime_seconds": int(time.time() - psutil.boot_time()),
    }
    return ToolResult.ok("System information collected.", data)


def network_status() -> ToolResult:
    interfaces = []
    for name, addresses in psutil.net_if_addrs().items():
        stats = psutil.net_if_stats().get(name)
        ips = [addr.address for addr in addresses if addr.family == socket.AF_INET]
        interfaces.append({"name": name, "up": bool(stats and stats.isup),
                           "ipv4": ips[:2]})
    online = False
    try:
        with socket.create_connection(("1.1.1.1", 53), timeout=1.5):
            online = True
    except OSError:
        pass
    return ToolResult.ok("Network status collected.",
                         {"online": online, "interfaces": interfaces})


def get_volume() -> ToolResult:
    if shutil.which("wpctl"):
        ok, output = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        if ok:
            match = re.search(r"([\d.]+)", output)
            if match:
                value = int(float(match.group(1)) * 100)
                return ToolResult.ok(f"Volume is {value}%.", {"volume": value})
    if shutil.which("amixer"):
        ok, output = _run(["amixer", "get", "Master"])
        if ok:
            match = re.search(r"(\d+)%", output)
            if match:
                return ToolResult.ok(f"Volume is {match.group(1)}%.",
                                     {"volume": int(match.group(1))})
    return ToolResult.fail("Could not read volume (wpctl/amixer unavailable)")


def set_volume(level: int) -> ToolResult:
    try:
        value = max(0, min(100, int(level)))
    except (TypeError, ValueError):
        return ToolResult.fail("Volume level must be a number from 0 to 100")
    if shutil.which("wpctl"):
        ok, output = _run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{value / 100:.2f}"])
        if ok:
            return ToolResult.ok(f"Volume set to {value}%.", {"volume": value})
    if shutil.which("amixer"):
        ok, output = _run(["amixer", "set", "Master", f"{value}%"])
        if ok:
            return ToolResult.ok(f"Volume set to {value}%.", {"volume": value})
    return ToolResult.fail(f"Could not set volume: {output}")


def _xrandr_output() -> str:
    if not shutil.which("xrandr"):
        return ""
    ok, output = _run(["xrandr", "--query"])
    return output if ok else ""


def get_brightness() -> ToolResult:
    if shutil.which("brightnessctl"):
        ok, current = _run(["brightnessctl", "get"])
        ok_max, maximum = _run(["brightnessctl", "max"])
        if ok and ok_max and current.isdigit() and maximum.isdigit():
            value = int(round(int(current) / int(maximum) * 100))
            return ToolResult.ok(f"Brightness is {value}%.", {"brightness": value})
    output = _xrandr_output()
    match = re.search(r"Brightness:\s*([\d.]+)", output)
    if match:
        value = int(round(float(match.group(1)) * 100))
        return ToolResult.ok(f"Brightness is {value}%.", {"brightness": value})
    return ToolResult.fail("Brightness control is not available on this display")


def set_brightness(level: int) -> ToolResult:
    try:
        value = max(0, min(100, int(level)))
    except (TypeError, ValueError):
        return ToolResult.fail("Brightness must be a number from 0 to 100")
    if shutil.which("brightnessctl"):
        ok, output = _run(["brightnessctl", "set", f"{value}%"])
        if ok:
            return ToolResult.ok(f"Brightness set to {value}%.", {"brightness": value})
    output = _xrandr_output()
    connected = re.findall(r"^(\S+) connected", output, re.M)
    if connected and shutil.which("xrandr"):
        ok, result = _run(["xrandr", "--output", connected[0], "--brightness", f"{value / 100:.2f}"])
        if ok:
            return ToolResult.ok(f"Brightness set to {value}% on {connected[0]}.",
                                 {"brightness": value})
    return ToolResult.fail("Brightness control is not available on this display")


def lock_screen() -> ToolResult:
    if shutil.which("dbus-send"):
        ok, output = _run([
            "dbus-send", "--session", "--type=method_call", "--dest=org.gnome.ScreenSaver",
            "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver.SetActive", "boolean:true",
        ])
        if ok:
            return ToolResult.ok("Screen locked.")
    if shutil.which("loginctl"):
        ok, output = _run(["loginctl", "lock-session"])
        if ok:
            return ToolResult.ok("Screen locked.")
    return ToolResult.fail("No supported screen-lock method was found")


def sleep_system() -> ToolResult:
    """Request suspend; the desktop polkit agent may ask for authentication."""
    if shutil.which("dbus-send"):
        ok, output = _run([
            "dbus-send", "--system", "--type=method_call", "--dest=org.freedesktop.login1",
            "/org/freedesktop/login1", "org.freedesktop.login1.Manager.Suspend", "boolean:true",
        ], timeout=5)
        if ok:
            return ToolResult.ok("Sleep mode requested. I will be here when you return.")
    if shutil.which("systemctl"):
        ok, output = _run(["systemctl", "suspend"], timeout=5)
        if ok:
            return ToolResult.ok("Sleep mode requested. I will be here when you return.")
    return ToolResult.fail(f"Could not request sleep mode: {output or 'no supported method'}")


def restart_system() -> ToolResult:
    ok, output = _run(["systemctl", "reboot"], timeout=8)
    return ToolResult.ok("Restart requested.") if ok else ToolResult.fail(f"Restart failed: {output}")


def shutdown_system() -> ToolResult:
    ok, output = _run(["systemctl", "poweroff"], timeout=8)
    return ToolResult.ok("Shutdown requested.") if ok else ToolResult.fail(f"Shutdown failed: {output}")


def register_tools(registry) -> None:
    from core.tooling import Tool
    registry.register(Tool("system_info", "Report CPU, RAM, disk, battery and OS status.",
                           system_info, {}))
    registry.register(Tool("network_status", "Report network interfaces and internet reachability.",
                           network_status, {}))
    registry.register(Tool("get_volume", "Read the current speaker volume.", get_volume, {}))
    registry.register(Tool("set_volume", "Set speaker volume (0-100).", set_volume,
                           {"level": {"type": "integer", "description": "Volume percentage"}}))
    registry.register(Tool("get_brightness", "Read the current screen brightness.", get_brightness, {}))
    registry.register(Tool("set_brightness", "Set screen brightness (0-100).", set_brightness,
                           {"level": {"type": "integer", "description": "Brightness percentage"}}))
    registry.register(Tool("lock_screen", "Lock the desktop session.", lock_screen, {},
                           risk="medium", needs_confirmation=False))
    registry.register(Tool("sleep_system", "Request system suspend (sleep mode).", sleep_system, {},
                           risk="high", needs_confirmation=False))
    registry.register(Tool("restart_system", "Restart the computer.", restart_system, {},
                           risk="high", needs_confirmation=True))
    registry.register(Tool("shutdown_system", "Shut down the computer.", shutdown_system, {},
                           risk="high", needs_confirmation=True))
