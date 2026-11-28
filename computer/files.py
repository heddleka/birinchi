"""Sandboxed file operations. Destructive actions are recoverable and confirmed."""

from __future__ import annotations

import fnmatch
import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

from core.security import SecurityPolicy
from core.tooling import ToolResult

TEXT_EXTENSIONS = {
    ".txt", ".md", ".rst", ".py", ".json", ".jsonl", ".yaml", ".yml", ".toml",
    ".ini", ".cfg", ".conf", ".csv", ".log", ".sh", ".js", ".ts", ".jsx", ".tsx",
    ".html", ".css", ".xml", ".sql", ".env.example",
}
SKIP_DIRS = {
    ".git", ".svn", ".hg", ".venv", "venv", "node_modules", "__pycache__",
    ".cache", ".ssh", ".gnupg", ".aws", ".kube", ".local", ".mozilla", ".thunderbird",
}
MAX_READ_BYTES = 1_000_000
MAX_WALK_SECONDS = 20.0


class FileManager:
    def __init__(self, policy: SecurityPolicy) -> None:
        self.policy = policy

    def _check(self, operation: str, path: str | Path,
               destination: str | Path | None = None):
        decision = self.policy.check_file_operation(operation, path, destination)
        if not decision.allowed:
            return decision, ToolResult.fail(decision.reason)
        return decision, None

    def search(self, query: str, root: str = "~", limit: int = 30,
               extension: str = "") -> ToolResult:
        decision, error = self._check("search", root)
        if error:
            return error
        start = Path(root).expanduser().resolve()
        if not start.is_dir():
            return ToolResult.fail(f"Search root is not a directory: {start}")
        pattern = f"*{str(query).strip().lower()}*"
        ext = extension.strip().lower().lstrip(".")
        results: list[str] = []
        import time
        deadline = time.monotonic() + MAX_WALK_SECONDS
        for dirpath, dirnames, filenames in os.walk(start):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            if time.monotonic() > deadline or len(results) >= limit:
                break
            for filename in filenames:
                full = Path(dirpath) / filename
                if ext and not filename.lower().endswith(f".{ext}"):
                    continue
                if fnmatch.fnmatch(filename.lower(), pattern):
                    results.append(str(full))
                    if len(results) >= limit:
                        break
        return ToolResult.ok(f"Found {len(results)} file(s).", {"files": results})

    def read_file(self, path: str, max_chars: int = 6000) -> ToolResult:
        decision, error = self._check("read", path)
        if error:
            return error
        target = Path(path).expanduser().resolve()
        if not target.is_file():
            return ToolResult.fail(f"Not a file: {target}")
        if target.suffix.lower() not in TEXT_EXTENSIONS and target.suffix != "":
            return ToolResult.fail(f"Unsupported text file type: {target.suffix}")
        if target.stat().st_size > MAX_READ_BYTES:
            return ToolResult.fail("File is too large to read (1 MB limit)")
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return ToolResult.fail(f"Could not read {target}: {exc}")
        from core.security import SecurityPolicy
        text = SecurityPolicy.redact(text[:max_chars])
        return ToolResult.ok(f"Contents of {target.name}:", {"path": str(target), "content": text})

    def create_folder(self, path: str) -> ToolResult:
        decision, error = self._check("create_dir", path)
        if error:
            return error
        target = Path(path).expanduser().resolve()
        if target.exists():
            return ToolResult.fail(f"Already exists: {target}")
        try:
            target.mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            return ToolResult.fail(f"Could not create folder: {exc}")
        return ToolResult.ok(f"Created folder {target}.", {"path": str(target)})

    def create_document(self, path: str, content: str = "") -> ToolResult:
        decision, error = self._check("write", path)
        if error:
            return error
        target = Path(path).expanduser().resolve()
        if target.exists() and self.policy.confirm_destructive:
            return ToolResult(success=True, confirm=True,
                              message=f"{target} already exists. Overwrite it?",
                              data={"path": str(target), "content": content})
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except OSError as exc:
            return ToolResult.fail(f"Could not write document: {exc}")
        return ToolResult.ok(f"Created document {target}.", {"path": str(target)})

    def move_file(self, source: str, destination: str, confirmed: bool = False) -> ToolResult:
        decision, error = self._check("move", source, destination)
        if error:
            return error
        src = Path(source).expanduser().resolve()
        dst = Path(destination).expanduser().resolve()
        if not src.exists():
            return ToolResult.fail(f"Source does not exist: {src}")
        if dst.exists() and not confirmed:
            return ToolResult(success=True, confirm=True,
                              message=f"{dst} already exists. Replace it?",
                              data={"source": str(src), "destination": str(dst)})
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
        except OSError as exc:
            return ToolResult.fail(f"Could not move file: {exc}")
        return ToolResult.ok(f"Moved {src.name} to {dst}.", {"from": str(src), "to": str(dst)})

    def rename_file(self, path: str, new_name: str, confirmed: bool = False) -> ToolResult:
        clean = Path(str(new_name).strip()).name
        if clean in {"", ".", ".."} or "/" in str(new_name) or "\\" in str(new_name):
            return ToolResult.fail("Invalid file name")
        source = Path(path).expanduser().resolve()
        destination = source.with_name(clean)
        return self.move_file(str(source), str(destination), confirmed=confirmed)

    def trash_file(self, path: str) -> ToolResult:
        decision, error = self._check("trash", path)
        if error:
            return error
        target = Path(path).expanduser().resolve()
        if not target.exists():
            return ToolResult.fail(f"Not found: {target}")
        gio = shutil.which("gio")
        if not gio:
            return ToolResult.fail("gio is required for recoverable trash operations")
        try:
            result = subprocess.run([gio, "trash", str(target)], capture_output=True,
                                    text=True, timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ToolResult.fail(f"Trash operation failed: {exc}")
        if result.returncode != 0:
            return ToolResult.fail(f"Trash operation failed: {result.stderr.strip()}")
        return ToolResult.ok(f"Moved {target.name} to Trash (recoverable).", {"path": str(target)})

    def organize_folder(self, path: str, by: str = "extension",
                        confirmed: bool = False) -> ToolResult:
        decision, error = self._check("organize", path)
        if error:
            return error
        folder = Path(path).expanduser().resolve()
        if not folder.is_dir():
            return ToolResult.fail(f"Not a directory: {folder}")
        if by not in {"extension", "type"}:
            return ToolResult.fail("Supported organization modes: extension, type")
        groups: dict[str, list[Path]] = {}
        for entry in folder.iterdir():
            if entry.name.startswith(".") or not entry.is_file():
                continue
            key = entry.suffix.lower().lstrip(".") or "other"
            groups.setdefault(key, []).append(entry)
        if not groups:
            return ToolResult.ok("Nothing to organize.")
        preview = {key: [item.name for item in items] for key, items in groups.items()}
        if not confirmed:
            total = sum(len(items) for items in groups.values())
            return ToolResult(
                success=True, confirm=True,
                message=f"Organize {total} file(s) into {len(groups)} folders?",
                data={"path": str(folder), "preview": preview, "operation": "organize_folder"},
            )
        moved = 0
        for key, items in groups.items():
            target_dir = folder / (key.upper() if by == "extension" else key)
            target_dir.mkdir(exist_ok=True)
            for item in items:
                destination = target_dir / item.name
                if destination.exists():
                    continue
                shutil.move(str(item), str(destination))
                moved += 1
        return ToolResult.ok(f"Organized {moved} file(s) in {folder}.", {"moved": moved})


def register_tools(registry, policy: SecurityPolicy) -> None:
    from core.tooling import Tool
    manager = FileManager(policy)

    def search_files(query: str, root: str = "~", limit: int = 30, extension: str = "") -> ToolResult:
        return manager.search(query, root, int(limit), extension)

    registry.register(Tool(
        "search_files", "Search for files by name inside allowed folders.",
        search_files,
        {"query": {"type": "string", "description": "File name or fragment"},
         "root": {"type": "string", "description": "Folder to search", "default": "~"},
         "limit": {"type": "integer", "description": "Maximum results", "default": 30},
         "extension": {"type": "string", "description": "Optional extension filter", "default": ""}},
        examples=["find my report file", "search files namednotes"],
    ))
    registry.register(Tool(
        "read_file", "Read a supported UTF-8 text file from an allowed folder.",
        manager.read_file,
        {"path": {"type": "string", "description": "File path"},
         "max_chars": {"type": "integer", "description": "Character limit", "default": 6000}},
    ))
    registry.register(Tool(
        "create_folder", "Create a folder inside an allowed root.",
        manager.create_folder, {"path": {"type": "string", "description": "Folder path"}},
    ))
    registry.register(Tool(
        "create_document", "Create a UTF-8 text document at the given path.",
        manager.create_document,
        {"path": {"type": "string", "description": "File path"},
         "content": {"type": "string", "description": "Text to write", "default": ""}},
    ))
    registry.register(Tool(
        "move_file", "Move a file to another location.",
        manager.move_file,
        {"source": {"type": "string", "description": "Source path"},
         "destination": {"type": "string", "description": "Destination path"},
         "confirmed": {"type": "boolean", "description": "Set only after user confirmation", "default": False}},
        risk="medium", needs_confirmation=True,
    ))
    registry.register(Tool(
        "rename_file", "Rename a file in place.",
        manager.rename_file,
        {"path": {"type": "string", "description": "File path"},
         "new_name": {"type": "string", "description": "New file name"},
         "confirmed": {"type": "boolean", "description": "Set only after user confirmation", "default": False}},
        risk="medium", needs_confirmation=True,
    ))
    registry.register(Tool(
        "trash_file", "Move a file to Trash (recoverable, never permanent).",
        manager.trash_file, {"path": {"type": "string", "description": "File path"}},
        risk="medium", needs_confirmation=True,
    ))
    registry.register(Tool(
        "organize_folder", "Group files into subfolders by extension.",
        manager.organize_folder,
        {"path": {"type": "string", "description": "Folder path"},
         "by": {"type": "string", "description": "extension or type", "default": "extension"},
         "confirmed": {"type": "boolean", "description": "Set only after user confirmation", "default": False}},
        risk="medium", needs_confirmation=True,
    ))
