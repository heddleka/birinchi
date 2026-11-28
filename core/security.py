"""Security policy: path sandboxing, command allowlists and redaction.

The language model never produces shell strings that are executed directly.
Every action passes through this module first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

RISK_LOW = "low"
RISK_MEDIUM = "medium"
RISK_HIGH = "high"

SENSITIVE_NAMES = {
    ".env", ".env.local", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa",
    "credentials.json", "token.json", "secrets.yaml", "secrets.yml",
    "private_key.pem", ".netrc", ".htpasswd", "shadow", "sudoers",
}
SENSITIVE_PARTS = {".ssh", ".gnupg", ".aws", ".kube", ".docker", ".password-store"}
SHELL_METACHARACTERS = re.compile(r"[;&|`$<>\\\n\r]")

# executable -> (allowed flags, risk, maximum positional arguments)
ALLOWED_COMMANDS: dict[str, tuple[set[str], str, int]] = {
    "pwd": (set(), RISK_LOW, 0),
    "date": ({"-u", "-I", "+%Y-%m-%d", "+%H:%M:%S"}, RISK_LOW, 0),
    "whoami": (set(), RISK_LOW, 0),
    "uname": ({"-a", "-s", "-r", "-m"}, RISK_LOW, 0),
    "uptime": (set(), RISK_LOW, 0),
    "hostname": (set(), RISK_LOW, 0),
    "id": (set(), RISK_LOW, 0),
    "df": ({"-h", "-T"}, RISK_LOW, 1),
    "free": ({"-h", "-m"}, RISK_LOW, 0),
    "ls": ({"-l", "-a", "-h", "-t", "-r"}, RISK_LOW, 1),
    "cat": (set(), RISK_LOW, 1),
    "head": ({"-n"}, RISK_LOW, 2),
    "tail": ({"-n"}, RISK_LOW, 2),
    "wc": ({"-l", "-w", "-c"}, RISK_LOW, 1),
    "du": ({"-h", "-s"}, RISK_MEDIUM, 1),
    "find": ({"-maxdepth", "-name", "-type"}, RISK_MEDIUM, 3),
    "git": (set(), RISK_LOW, 3),  # restricted to safe subcommands below
    "python3": ({"--version", "-V"}, RISK_LOW, 0),
}
SAFE_GIT_SUBCOMMANDS = {"status", "log", "branch", "diff", "remote", "show"}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = "allowed"
    risk: str = RISK_LOW
    confirmation: bool = False

    @classmethod
    def deny(cls, reason: str, risk: str = RISK_HIGH) -> "Decision":
        return cls(False, reason, risk, False)


class SecurityPolicy:
    """Central authorization rules for all computer-control tools."""

    def __init__(self, allowed_roots: Iterable[str | Path] | None = None,
                 confirm_destructive: bool = True) -> None:
        roots = list(allowed_roots or [Path.home()])
        self.allowed_roots = [self._expand(root) for root in roots]
        self.confirm_destructive = confirm_destructive

    @staticmethod
    def _expand(path: str | Path) -> Path:
        return Path(path).expanduser().resolve()

    def resolve_path(self, path: str | Path, *, must_exist: bool = False) -> Path:
        """Expand and resolve a path without enforcing the sandbox."""
        candidate = Path(path).expanduser()
        if must_exist and not candidate.exists():
            raise FileNotFoundError(f"Path does not exist: {path}")
        return candidate.resolve()

    def in_sandbox(self, path: str | Path) -> bool:
        try:
            resolved = self.resolve_path(path)
        except (OSError, RuntimeError):
            return False
        return any(resolved == root or root in resolved.parents for root in self.allowed_roots)

    def is_sensitive(self, path: str | Path) -> bool:
        resolved = self.resolve_path(path)
        if resolved.name in SENSITIVE_NAMES:
            return True
        return any(part in SENSITIVE_PARTS for part in resolved.parts)

    def check_file_operation(self, operation: str, path: str | Path,
                             destination: str | Path | None = None) -> Decision:
        operation = operation.lower()
        if operation in {"delete", "remove", "rm", "unlink"}:
            return Decision.deny("Direct deletion is disabled; use recoverable trash with confirmation")
        if operation not in {"read", "write", "create_dir", "move", "rename", "trash", "organize", "search"}:
            return Decision.deny(f"Unknown file operation: {operation}")

        for candidate in (path, destination):
            if candidate is None:
                continue
            try:
                resolved = self.resolve_path(candidate)
            except (OSError, RuntimeError) as exc:
                return Decision.deny(f"Invalid path: {exc}")
            if self.is_sensitive(resolved):
                return Decision.deny(f"Access to sensitive path refused: {resolved.name}")
            if not self.in_sandbox(resolved):
                return Decision.deny(f"Path is outside the allowed roots: {resolved}")

        confirmation = operation in {"trash", "move", "organize"} and self.confirm_destructive
        risk = RISK_MEDIUM if confirmation else RISK_LOW
        return Decision(True, "allowed", risk, confirmation)

    def validate_command(self, argv: Iterable[str]) -> Decision:
        args = [str(arg) for arg in argv]
        if not args or not args[0]:
            return Decision.deny("Empty command")
        executable = Path(args[0]).name
        if executable != args[0] and "/" in args[0]:
            return Decision.deny("Absolute or relative executable paths are not allowed")
        definition = ALLOWED_COMMANDS.get(executable)
        if definition is None:
            return Decision.deny(f"Command is not in the allowlist: {executable}")
        allowed_flags, risk, max_positional = definition

        if executable == "git":
            if len(args) < 2 or args[1] not in SAFE_GIT_SUBCOMMANDS:
                return Decision.deny("Only read-only git subcommands are allowed")
            if any(arg.startswith("-") for arg in args[2:]) and "--" not in args:
                return Decision.deny("Git options are not allowed")

        positional = 0
        for arg in args[1:]:
            if SHELL_METACHARACTERS.search(arg) or "\x00" in arg:
                return Decision.deny("Shell metacharacters are not allowed")
            if arg.startswith("-"):
                if arg not in allowed_flags:
                    return Decision.deny(f"Flag is not allowed: {arg}")
                continue
            positional += 1
            if positional > max_positional:
                return Decision.deny(f"Too many arguments for {executable}")
            needs_path_check = executable in {"ls", "cat", "head", "tail", "wc", "du", "find", "df"}
            # For `find`, only the first positional argument is a path; later
            # arguments are values for -name/-type/-maxdepth.
            path_argument = executable != "find" or positional == 1
            if needs_path_check and path_argument and not self.in_sandbox(arg):
                return Decision.deny(f"Argument is outside the allowed roots: {arg}")
            if executable == "find" and arg.startswith("-"):
                return Decision.deny("Invalid find arguments")

        confirmation = risk == RISK_HIGH or (risk == RISK_MEDIUM and self.confirm_destructive)
        return Decision(True, "allowed", risk, confirmation)

    def validate_url(self, url: str) -> Decision:
        try:
            parsed = urlparse(url.strip())
        except ValueError as exc:
            return Decision.deny(f"Invalid URL: {exc}")
        if parsed.scheme not in {"http", "https"}:
            return Decision.deny("Only http and https URLs are allowed")
        if not parsed.netloc or parsed.username or parsed.password:
            return Decision.deny("URL must contain a host and no embedded credentials")
        if any(char in url for char in "\n\r\t "):
            return Decision.deny("Malformed URL")
        return Decision(True, "allowed", RISK_LOW, False)

    @staticmethod
    def redact(text: str) -> str:
        """Remove common credential patterns from anything shown or logged."""
        patterns = [
            (re.compile(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*\S+"), r"\1=[REDACTED]"),
            (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED]"),
            (re.compile(r"\bBearer\s+[A-Za-z0-9._-]{12,}\b", re.I), "Bearer [REDACTED]"),
            (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
             "[REDACTED PRIVATE KEY]"),
        ]
        result = str(text)
        for pattern, replacement in patterns:
            result = pattern.sub(replacement, result)
        return result
