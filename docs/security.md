# Security model and limitations

## Principles

1. **No raw command execution from language output.** The LLM may only choose a registered
   tool name and literal arguments. `core/security.py` validates commands against an
   allowlist, rejects shell metacharacters and confines paths to `allowed_roots`.
2. **Least authority.** GUI applications are launched only from a known binary allowlist.
   Git operations are read-only. Network access is limited to http(s) URLs passed to the
   desktop opener.
3. **No silent destruction.** Permanent deletion is disabled. File removal uses
   `gio trash` and requires confirmation. Moves/renames that would overwrite a destination
   also require confirmation. Sleep/reboot/shutdown and closing apps are confirmed actions.
4. **Secret protection.** `.env`, SSH keys, GPG/AWS/Kube directories and similarly named
   files are denied. Preferences reject credential-like keys. Logs, audit rows and chat
   responses pass through regex redaction.
5. **Local processing.** Microphone audio never leaves the machine and is not persisted.
6. **Skill arguments are validated too.** Note search and coding helpers apply the same path
   sandbox and sensitive-file deny list as the core computer tools; model-generated folder
   arguments cannot point at SSH keys or system directories.

## Confirmation flow

When a tool has `needs_confirmation` (or returns `confirm=True`), the assistant stores a
pending action containing the validated arguments. It expires after 60 seconds. Only
`yes`/`confirm`/`ha`/`да` executes it; `no`/`cancel` discards it. Model-generated `confirmed`
arguments are deleted before routing, so the LLM cannot approve its own action.

## Threat model

| Threat | Mitigation | Residual risk |
|---|---|---|
| Prompt injection via web/file text | Tools are schema-bound; no shell strings; path sandbox | A malicious app name could still launch an allowlisted binary |
| Accidental destructive command | No permanent delete; confirmations; audit log | User can explicitly confirm a mistake |
| Credential exfiltration | Sensitive paths denied, redaction, no uploads | Obscure secret filenames outside the deny list |
| Unauthorized terminal use | Allowlist of read-only commands, no shell | Allowlisted commands may print sensitive data in allowed folders |
| Malicious config/startup edits | Backups before replacing unit files, user-local only | Local attackers with user access can edit config |
| Microphone privacy | Pause command, status indicators, no uploads | Always-on mic while powered on unless paused |

## Operational limits

- BIRINCHI cannot disable or bypass disk encryption, firewall, sudo or application sandboxes.
- It will not perform financial transactions or account actions.
- The local model can still hallucinate conversational text; confirm tool results in the UI
  and audit log before trusting statements about the outside world.
- The XDG/systemd integration is user-scoped. It does not run as root.
