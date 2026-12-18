#!/usr/bin/env python3
"""Pop an OS-level notification or modal dialog to get the engineer's attention — call it directly
from the agent, a bash command, or a python script, or schedule it for when a session's current
turn finishes. Uses AppleScript on macOS and notify-send or Tk on Linux. Text stays in argv
or widget values.

Subcommands:
    notify     Banner notification. notify TITLE MESSAGE [--subtitle TEXT]
    dialog     Blocking modal dialog in front of every app; prints the clicked button, or nothing
               on timeout/cancel. dialog TITLE MESSAGE [--buttons "A,B"] [--default BUTTON] [--timeout SECONDS]
    arm        Schedules a popup for this session's next Stop hook instead of firing immediately —
               for "let me know when you're done with this". arm MESSAGE [--title TITLE]
               [--buttons "A,B"] [--timeout SECONDS] [--session-id ID]
    hook-stop  Stop hook. Fires and clears this session's armed popup, if any. Reads hook JSON on
               stdin for session_id. Never raises: a popup failure must not block the stop.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_NOTIFY = """on run argv
    display notification (item 2 of argv) with title (item 1 of argv) subtitle (item 3 of argv)
end run"""

# System Events brings the dialog in front of every app; "giving up after" stops it blocking forever.
_DIALOG = """on run argv
    set theButtons to paragraphs of (item 3 of argv)
    tell application "System Events"
        activate
        set reply to display dialog (item 2 of argv) with title (item 1 of argv) buttons theButtons ¬
            default button (item 4 of argv) giving up after ((item 5 of argv) as integer)
    end tell
    if gave up of reply then return ""
    return button returned of reply
end run"""


def _osascript(script: str, *args: str, timeout: float | None = None) -> str:
    result = subprocess.run(
        ["osascript", "-", *args], input=script, capture_output=True, text=True, timeout=timeout
    )
    if result.returncode != 0:
        raise RuntimeError(f"osascript failed: {result.stderr.strip()}")
    return result.stdout.strip()


def notify(title: str, message: str, subtitle: str = "") -> None:
    if sys.platform == "darwin":
        _osascript(_NOTIFY, title, message, subtitle, timeout=10)
        return
    if sys.platform != "linux":
        raise RuntimeError("Desktop notifications require macOS or Linux.")
    body = html.escape("\n".join(part for part in (subtitle, message) if part), quote=False)
    try:
        result = subprocess.run(["notify-send", "--", title, body], capture_output=True, text=True,
                                timeout=10)
    except FileNotFoundError as error:
        raise RuntimeError("notify-send is missing. Install libnotify-bin for desktop notifications.") from error
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"Could not send a desktop notification: {error}") from error
    if result.returncode:
        detail = result.stderr.strip() or f"exit status {result.returncode}"
        raise RuntimeError(f"Could not send a notification to the Linux desktop session: {detail}")


def _linux_dialog(title: str, message: str, buttons: list[str], default_button: str,
                  timeout: int) -> str | None:
    try:
        import tkinter as tk
    except ImportError as error:
        raise RuntimeError("Tkinter is missing. Install python3-tk for desktop dialogs.") from error

    window = None
    answer = None
    try:
        window = tk.Tk()
        window.withdraw()
        window.title(title)
        window.attributes("-topmost", True)
        tk.Message(window, text=message, width=420, padx=16, pady=12).pack()
        controls = tk.Frame(window, padx=12, pady=8)
        controls.pack()

        def close(choice=None):
            nonlocal answer
            answer = choice
            window.quit()

        default_widget = None
        for label in buttons:
            button = tk.Button(controls, text=label, command=lambda choice=label: close(choice))
            button.pack(side=tk.LEFT, padx=4)
            if label == default_button:
                default_widget = button
                button.configure(default=tk.ACTIVE)

        window.protocol("WM_DELETE_WINDOW", close)
        window.bind("<Escape>", lambda _event: close())
        window.bind("<Return>", lambda _event: close(default_button))
        window.after(max(0, timeout) * 1000, close)
        window.deiconify()
        default_widget.focus_set()
        window.mainloop()
    except tk.TclError as error:
        raise RuntimeError(f"Could not open a dialog in the Linux desktop session: {error}") from error
    finally:
        if window is not None:
            window.destroy()
    return answer


def dialog(title: str, message: str, buttons: list[str], default_button: str | None = None,
           timeout: int = 600) -> str | None:
    """Show a dialog and return the clicked button, or None on timeout or dismissal."""
    if not buttons:
        raise RuntimeError("A dialog requires at least one button.")
    default_button = default_button or buttons[-1]
    if default_button not in buttons:
        raise RuntimeError("The default button must be one of the dialog buttons.")
    if sys.platform == "linux":
        return _linux_dialog(title, message, buttons, default_button, timeout)
    if sys.platform != "darwin":
        raise RuntimeError("Desktop dialogs require macOS or Linux.")
    try:
        answer = _osascript(_DIALOG, title, message, "\n".join(buttons), default_button, str(timeout),
                             timeout=timeout + 30)
    except RuntimeError:
        # System Events denied, or some other osascript failure; fall back to a banner.
        notify(title, message)
        return None
    return answer or None


def _marker_path(session_id: str) -> Path:
    return Path(tempfile.gettempdir()) / f"claude-popup-{session_id}.json"


def arm(session_id: str, message: str, title: str = "Claude Code", buttons: list[str] | None = None,
        timeout: int = 600) -> None:
    _marker_path(session_id).write_text(json.dumps({
        "title": title, "message": message, "buttons": buttons, "timeout": timeout,
    }))


def fire_armed(session_id: str) -> None:
    """Fires and clears the armed popup for session_id, if one is pending. Silent no-op otherwise."""
    marker = _marker_path(session_id)
    if not marker.is_file():
        return
    try:
        request = json.loads(marker.read_text())
        if request.get("buttons"):
            dialog(request["title"], request["message"], request["buttons"], timeout=request.get("timeout", 600))
        else:
            notify(request["title"], request["message"])
    finally:
        marker.unlink(missing_ok=True)


def _read_hook_input() -> dict:
    if sys.stdin.isatty():
        return {}
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Pop a notification or dialog to get the engineer's attention.")
    sub = parser.add_subparsers(dest="command", required=True)

    notify_p = sub.add_parser("notify", help="Banner notification")
    notify_p.add_argument("title")
    notify_p.add_argument("message")
    notify_p.add_argument("--subtitle", default="")

    dialog_p = sub.add_parser("dialog", help="Blocking modal dialog; prints the clicked button")
    dialog_p.add_argument("title")
    dialog_p.add_argument("message")
    dialog_p.add_argument("--buttons", default="OK", help="Comma-separated button labels")
    dialog_p.add_argument("--default", help="Must be one of --buttons; defaults to the last one")
    dialog_p.add_argument("--timeout", type=int, default=600)

    arm_p = sub.add_parser("arm", help="Schedule a popup for this session's next Stop hook")
    arm_p.add_argument("message")
    arm_p.add_argument("--title", default="Claude Code")
    arm_p.add_argument("--buttons", help="Comma-separated button labels; omit for a plain notification")
    arm_p.add_argument("--timeout", type=int, default=600)
    arm_p.add_argument("--session-id", default=os.environ.get("CLAUDE_CODE_SESSION_ID"),
                        help="Defaults to $CLAUDE_CODE_SESSION_ID")

    sub.add_parser("hook-stop", help="Stop hook: fires and clears this session's armed popup, if any")

    args = parser.parse_args()

    if args.command in ("notify", "dialog"):
        try:
            if args.command == "notify":
                notify(args.title, args.message, args.subtitle)
            else:
                answer = dialog(args.title, args.message, args.buttons.split(","), args.default, args.timeout)
                print(answer or "")
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            sys.exit(str(error))
    elif args.command == "arm":
        if not args.session_id:
            sys.exit("No session id: pass --session-id or set CLAUDE_CODE_SESSION_ID.")
        buttons = args.buttons.split(",") if args.buttons else None
        arm(args.session_id, args.message, args.title, buttons, args.timeout)
    elif args.command == "hook-stop":
        hook = _read_hook_input()
        session_id = hook.get("session_id")
        if session_id:
            try:
                fire_armed(session_id)
            except Exception:
                pass


if __name__ == "__main__":
    main()
