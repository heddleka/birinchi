# Voice and text command reference

Speak the wake phrase first unless the UI is already in conversation mode. Russian and Uzbek
variants are accepted for most patterns (for example `och firefox`, `открой firefox`).

## Conversation

| Command | Result |
|---|---|
| any question | Answered by the local Ollama model in the detected language |
| `stop listening` | Pause wake and microphone processing |
| `resume listening` | Resume after a pause |
| `restart birinchi` | Restart the assistant process |
| `shut down birinchi` | Stop the assistant process |
| `cancel` / `no` | Cancel a pending confirmation |

## Applications

| Command | Tool |
|---|---|
| `open firefox`, `launch code`, `start the file manager` | `open_application` |
| `close firefox` | `close_application` (confirmation) |
| `switch to code`, `focus firefox` | `switch_application` |
| `is firefox running?` | `application_status` |

## Files (home directory by default)

| Command | Tool |
|---|---|
| `find file report`, `search files for notes` | `search_files` |
| `read file ~/notes/todo.md` | `read_file` |
| `create folder named ProjectX` | `create_folder` |
| `move a.txt to Documents` | `move_file` (confirmation) |
| `rename a.txt to b.txt` | `rename_file` (confirmation) |
| `organize folder ~/Downloads` | `organize_folder` (confirmation) |
| `delete file a.txt` | `trash_file` (recoverable, confirmation) |

## Browser

| Command | Tool |
|---|---|
| `open github.com`, `visit https://example.com` | `open_website` |
| `search the web for …`, `google …` | `search_web` |
| `open a new tab with https://…` | `open_new_tab` |

## System

| Command | Tool |
|---|---|
| `show cpu usage`, `what is my battery status`, `system status` | `system_info` |
| `network status` | `network_status` |
| `set volume to 40`, `what is the volume` | `set_volume` / `get_volume` |
| `set brightness to 70` | `set_brightness` |
| `lock the screen` | `lock_screen` |
| `Birinchi, sleep mode` | `sleep_system` |
| `restart the computer` | `restart_system` (confirmation) |
| `shut down the computer` | `shutdown_system` (confirmation) |

## Terminal and coding

| Command | Tool |
|---|---|
| `explain command ls -l` | `explain_command` (no execution) |
| `run command date` | `run_command` (allowlist + confirmation) |
| `git status` | `git_status` (read-only) |

Allowed commands: `pwd`, `date`, `whoami`, `uname`, `uptime`, `hostname`, `id`, `df`, `free`,
`ls`, `cat`, `head`, `tail`, `wc`, `du`, `find`, read-only `git`, `python3 --version`.
Everything else is refused.

## Memory and skills

| Command | Tool |
|---|---|
| `remember that I prefer tea` | `remember_fact` |
| `show my memories`, `what do you remember` | `inspect_memory` |
| `forget tea` | `forget_memory` (confirmation) |
| `note that the meeting is at 10` | `add_note` |
| `add a task to call the dentist`, `list my tasks` | `add_todo` / `list_todos` |
| `lookup fact …` (or ask the model) | `lookup_fact` |

## Custom shortcuts

Stored in SQLite via the memory API. A shortcut maps a phrase to another command string, for
example `focus mode → open code`. Say the phrase to trigger it.
