# new-session

Starts a fresh Claude Code session in a new terminal, with a first prompt. Used by `/new-session`.
The terminal target supports macOS and Linux Mint. Rider is available on macOS.

```bash
python3 Tools/new-session/new_session.py --in terminal "/small-task MR-20261016-01 from <tickets file>"
python3 Tools/new-session/new_session.py --in rider --model sonnet "/resume-work GameProgressSave"
python3 Tools/new-session/new_session.py --in rider --dry-run "<prompt>"   # print, run nothing
```

## How it works

1. Writes a private one-shot script under `~/.claude/new-session/`. It runs `cd <project root>`, then
   `exec claude [--model M] '<prompt>'`. The launcher deletes itself when it starts. The prompt is
   never typed as keystrokes, so quoting and keyboard layout cannot change it.
2. Runs `bash <launcher>` in the chosen target:
   - **terminal** opens a new window through Terminal.app on macOS or the system
     `x-terminal-emulator` alternative on Linux Mint. On Mint, start the CLI or server from a
     graphical desktop session with a terminal emulator that provides that alternative.
   - **rider** runs `open -a Rider <project root>` to bring the project's window to the front. System
     Events then presses Escape (focus back to the editor, so the next shortcut opens the terminal
     instead of hiding it), the terminal shortcut, the new-tab shortcut, and types the command.
     Run from inside Rider's terminal (`TERMINAL_EMULATOR=JetBrains-JediTerm`, e.g. Claude Code
     started there), it skips `open -a Rider` and presses only the new-tab shortcut: the window is
     already in front and the terminal already has focus. There, `open -a` started a second Rider
     instance, Escape goes to the shell, and the terminal shortcut hides the panel, sending ⌘T to
     the editor (Go to Class).

The project root is the main checkout of the current directory (`Tools/setup/project_root.py`),
so a call from a worktree still opens the session in the main checkout. Override with `--project`.

## Options

| Option | Default | Meaning |
|---|---|---|
| `--in terminal\|rider` | required | Where to open the session |
| `--model` | none | Passed to `claude --model` |
| `--project` | main checkout of the cwd | Directory the session starts in |
| `--terminal-keys` | `cmd+ctrl+1` | Rider: open the terminal tool window ("Visual Studio OSX" keymap; `alt+f12` in the default macOS keymap) |
| `--new-tab-keys` | `cmd+t` | Rider: new terminal tab |
| `--delay` | `0.8` | Rider: seconds between steps; raise it on a slow machine |
| `--dry-run` | off | Print the launcher and desktop invocation without opening a window |

## Permissions

macOS asks once per app:

- **Automation:** the app running the script may control Terminal.app or System Events.
- **Accessibility (rider only):** the app running the script may send keystrokes. That is Terminal.app
  when Claude runs there, or Rider when Claude runs in Rider's terminal. Without it the keystrokes
  are dropped silently and Rider just comes to the front.

On a permission error the script prints which setting to change, and the command to run by hand.

A clean exit only means the keystrokes were sent: the script cannot see whether they landed. Ask
the engineer to confirm the session opened.
