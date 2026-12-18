#!/usr/bin/env python3
"""Start a fresh Claude Code session in a new terminal on macOS or Linux.

    python3 new_session.py --in terminal "/small-task MR-20261016-01 from <tickets file>"
    python3 new_session.py --in rider --model sonnet "/resume-work GameProgressSave"
    python3 new_session.py --in rider --dry-run "<prompt>"      # print, run nothing

The prompt is never typed as keystrokes. It goes into a one-shot launcher script
(~/.claude/new-session/<stamp>.sh: cd to the project root, exec claude), and each target only runs
`bash <launcher>`. The launcher deletes itself when it starts.

Targets:
    terminal  a new window via Terminal.app on macOS or x-terminal-emulator on Linux Mint.
    rider     macOS only: `open -a Rider <project>` brings that project's window forward, then UI scripting:
              Escape (focus back to the editor, so the next shortcut opens rather than hides the
              terminal), the terminal tool window shortcut, the new-tab shortcut, then types the
              command. Shortcuts default to the "Visual Studio OSX" keymap; change them with
              --terminal-keys / --new-tab-keys. From inside Rider's terminal
              (TERMINAL_EMULATOR=JetBrains-JediTerm) there is no `open -a` and only the new-tab
              shortcut is pressed.

Permissions (one-time macOS prompts): Automation for Terminal.app / System Events, and for rider,
Accessibility for the app that runs this script (Terminal.app, or Rider when Claude runs inside it).
Without Accessibility the keystrokes are dropped silently.
"""

import argparse
import os
import shlex
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "setup"))
from project_root import find_project_root, logical_cwd  # noqa: E402

LAUNCH_DIR = os.path.expanduser("~/.claude/new-session")
RIDER_TERMINAL_KEYS = "cmd+ctrl+1"   # ActivateTerminalToolWindow, "Visual Studio OSX" keymap
RIDER_NEW_TAB_KEYS = "cmd+t"         # Terminal.NewTab, every Mac keymap
MODIFIERS = {"cmd": "command down", "ctrl": "control down", "alt": "option down",
             "opt": "option down", "shift": "shift down"}
PERMISSION_HINTS = {
    "-1743": "Automation is not allowed: System Settings → Privacy & Security → Automation.",
    "-1719": "Accessibility is not allowed: System Settings → Privacy & Security → Accessibility.",
    "1002": "Keystrokes are not allowed: System Settings → Privacy & Security → Accessibility.",
}


def write_launcher(project, command):
    """Path of a one-shot script that cds to the project and execs the given argv list."""
    os.makedirs(LAUNCH_DIR, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="session-", suffix=".sh",
                                     dir=LAUNCH_DIR, delete=False) as handle:
        try:
            handle.write("#!/bin/bash\nrm -f \"$0\"\ncd %s || exit 1\nexec %s\n"
                         % (shlex.quote(project), shlex.join(command)))
            os.fchmod(handle.fileno(), 0o700)
            handle.flush()
        except BaseException:
            os.unlink(handle.name)
            raise
    return handle.name


def applescript_string(value):
    return '"%s"' % value.replace("\\", "\\\\").replace('"', '\\"')


def keystroke(keys):
    """'cmd+ctrl+1' → AppleScript `keystroke "1" using {command down, control down}`."""
    *mods, key = keys.lower().split("+")
    unknown = [m for m in mods if m not in MODIFIERS]
    if unknown or not key:
        sys.exit("Bad shortcut %r: use modifiers %s plus one key, e.g. cmd+ctrl+1" % (keys, "/".join(MODIFIERS)))
    using = " using {%s}" % ", ".join(MODIFIERS[m] for m in mods) if mods else ""
    return "keystroke %s%s" % (applescript_string(key), using)


def terminal_script(run):
    return 'tell application "Terminal"\n  activate\n  do script %s\nend tell' % applescript_string(run)


def in_rider_terminal():
    """True when this runs inside Rider's own terminal (e.g. Claude Code started there)."""
    return os.environ.get("TERMINAL_EMULATOR") == "JetBrains-JediTerm"


def rider_script(run, terminal_keys, new_tab_keys, delay, terminal_focused):
    # The terminal shortcut toggles: from a focused terminal it HIDES the tool window, and Escape
    # does not leave the terminal (the shell gets it), so the new-tab shortcut then lands in the
    # editor (Go to Class). When already in Rider's terminal, only open the tab.
    focus = [] if terminal_focused else [
        "  key code 53",                          # Escape: focus to the editor
        "  delay 0.3",
        "  " + keystroke(terminal_keys),
        "  delay %.1f" % delay,
    ]
    return "\n".join(['tell application "System Events"'] + focus + [
        "  " + keystroke(new_tab_keys),
        "  delay %.1f" % (delay * 2),             # the new shell needs longer than the tab
        "  keystroke %s" % applescript_string(run),
        "  key code 36",                          # Return
        "end tell",
    ])


def osascript(script, run):
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        error = result.stderr.strip()
        hint = next((text for code, text in PERMISSION_HINTS.items() if code in error), "")
        raise RuntimeError("osascript failed: %s%s\nRun it by hand in a new terminal: %s"
                           % (error, "\n" + hint if hint else "", run))


def terminal_invocation(launcher):
    if sys.platform == "darwin":
        return ["osascript", "-e", terminal_script("bash " + shlex.quote(launcher))]
    if sys.platform == "linux":
        # Debian's alternatives interface takes separate arguments after -e.
        return ["x-terminal-emulator", "-e", "bash", launcher]
    raise RuntimeError("Terminal sessions require macOS or a Linux desktop.")


def open_terminal(launcher):
    invocation = terminal_invocation(launcher)
    run = "bash " + shlex.quote(launcher)
    if sys.platform == "darwin":
        osascript(invocation[-1], run)
        return

    manual = "\nRun it by hand in a terminal: " + run
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise RuntimeError("Start the launcher from a Linux desktop session." + manual)
    with tempfile.TemporaryFile() as errors:
        try:
            process = subprocess.Popen(invocation, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=errors, start_new_session=True)
        except FileNotFoundError as error:
            raise RuntimeError("No x-terminal-emulator found. Install a terminal emulator "
                               "that provides it." + manual) from error
        except OSError as error:
            raise RuntimeError(f"Could not start x-terminal-emulator: {error}" + manual) from error
        try:
            status = process.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            # Some emulators stay alive until their window closes.
            threading.Thread(target=process.wait, daemon=True).start()
        else:
            if status:
                errors.seek(0)
                detail = errors.read().decode(errors="replace").strip()
                raise RuntimeError(f"x-terminal-emulator exited with status {status}. {detail}".rstrip()
                                   + manual)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prompt", help="first message for the new session, e.g. a slash command")
    parser.add_argument("--in", dest="target", choices=["terminal", "rider"], required=True)
    parser.add_argument("--model", help="passed to claude --model")
    parser.add_argument("--project", help="project root (default: the main checkout of the cwd)")
    parser.add_argument("--terminal-keys", default=RIDER_TERMINAL_KEYS, help="rider: open the terminal tool window")
    parser.add_argument("--new-tab-keys", default=RIDER_NEW_TAB_KEYS, help="rider: new terminal tab")
    parser.add_argument("--delay", type=float, default=0.8, help="rider: seconds between steps (default 0.8)")
    parser.add_argument("--dry-run", action="store_true", help="print the launcher and invocation, run nothing")
    args = parser.parse_args()

    if args.target == "rider" and sys.platform != "darwin":
        parser.error("Rider requires macOS. Use --in terminal on Linux.")
    if sys.platform not in ("darwin", "linux"):
        parser.error("Terminal sessions require macOS or a Linux desktop.")
    project = os.path.abspath(args.project) if args.project else find_project_root(logical_cwd())
    if not project:
        sys.exit("No project root found from %s: pass --project." % logical_cwd())
    keystroke(args.terminal_keys), keystroke(args.new_tab_keys)   # bad shortcuts exit before any file is written

    command = ["claude"] + (["--model", args.model] if args.model else []) + [args.prompt]
    launcher = write_launcher(project, command)
    run = "bash " + shlex.quote(launcher)
    script = None
    if args.target == "rider":
        script = rider_script(run, args.terminal_keys, args.new_tab_keys, args.delay, in_rider_terminal())

    if args.dry_run:
        try:
            with open(launcher, encoding="utf-8") as handle:
                print("launcher %s:\n%s" % (launcher, handle.read()))
            if args.target == "rider":
                print("open -a Rider %s\n" % shlex.quote(project))
                print("osascript:\n%s" % script)
            elif sys.platform == "darwin":
                print("osascript:\n%s" % terminal_script(run))
            else:
                print(shlex.join(terminal_invocation(launcher)))
        finally:
            os.remove(launcher)
        return

    if args.target == "rider" and not in_rider_terminal():
        # From inside Rider its window is already in front; `open -a` there started a second instance.
        subprocess.run(["open", "-a", "Rider", project], check=True)
        time.sleep(args.delay * 2)                  # let the project window come to the front
    try:
        if args.target == "terminal":
            open_terminal(launcher)
        else:
            osascript(script, run)
    except RuntimeError as error:
        sys.exit(str(error))
    print("Opened a new %s session in %s. If nothing ran, run it by hand: %s"
          % ("terminal" if args.target == "terminal" else "Rider terminal", project, run))


if __name__ == "__main__":
    main()
