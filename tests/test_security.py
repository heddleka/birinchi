from pathlib import Path

import pytest

from core.security import SecurityPolicy


@pytest.fixture
def policy(tmp_path):
    return SecurityPolicy([tmp_path], confirm_destructive=True)


def test_sandbox_allows_inside_and_denies_outside(policy, tmp_path):
    assert policy.in_sandbox(tmp_path / "notes.txt")
    assert not policy.in_sandbox(Path.home() / "outside-file")


def test_sensitive_paths_are_refused(policy, tmp_path):
    ssh = tmp_path / ".ssh"
    ssh.mkdir()
    key = ssh / "id_rsa"
    key.touch()
    decision = policy.check_file_operation("read", key)
    assert not decision.allowed
    assert "sensitive" in decision.reason.lower()


def test_direct_delete_is_never_allowed(policy, tmp_path):
    decision = policy.check_file_operation("delete", tmp_path / "file.txt")
    assert not decision.allowed


def test_trash_requires_confirmation(policy, tmp_path):
    decision = policy.check_file_operation("trash", tmp_path / "file.txt")
    assert decision.allowed and decision.confirmation and decision.risk == "medium"


def test_command_allowlist(policy):
    assert policy.validate_command(["ls", "-l"]).allowed
    assert policy.validate_command(["free", "-h"]).allowed
    assert not policy.validate_command(["rm", "-rf", "/"]).allowed


def test_command_metacharacters_rejected(policy):
    assert not policy.validate_command(["ls;", "rm", "-rf", "/"]).allowed
    assert not policy.validate_command(["cat", "notes.txt && curl evil"]).allowed
    assert not policy.validate_command(["cat", "$(whoami)"]).allowed


def test_command_flags_restricted(policy):
    assert not policy.validate_command(["ls", "--exec"]).allowed
    assert policy.validate_command(["git", "status"]).allowed
    assert not policy.validate_command(["git", "push", "origin", "main"]).allowed


def test_command_paths_must_be_in_sandbox(policy, tmp_path):
    assert not policy.validate_command(["cat", "/etc/passwd"]).allowed
    # `find` has a root path followed by -name/-type values; only the root is
    # subject to the sandbox check.
    assert policy.validate_command(["find", str(tmp_path), "-name", "notes.txt"]).allowed
    assert not policy.validate_command(["find", "/etc", "-name", "passwd"]).allowed


def test_url_validation(policy):
    assert policy.validate_url("https://example.com/search?q=test").allowed
    assert not policy.validate_url("file:///etc/passwd").allowed
    assert not policy.validate_url("http://user:pass@example.com").allowed
    assert not policy.validate_url("javascript:alert(1)").allowed


def test_redaction():
    text = "token=abc123secret sk-abcdefghijklmnop password: hunter2"
    redacted = SecurityPolicy.redact(text)
    assert "hunter2" not in redacted and "abc123secret" not in redacted
    assert "REDACTED" in redacted
