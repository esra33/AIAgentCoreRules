import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import popup  # noqa: E402


class PopupTests(unittest.TestCase):
    def test_linux_notification_passes_literal_text_as_arguments(self):
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.object(popup.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            popup.notify("--title", '<b>Keep this literal</b> & spaces', "Subtitle")
        self.assertEqual(run.call_args.args[0],
                         ["notify-send", "--", "--title", "Subtitle\n&lt;b&gt;Keep this literal&lt;/b&gt; &amp; spaces"])

    def test_linux_notification_has_a_package_hint_if_notify_send_is_missing(self):
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.object(popup.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(RuntimeError, "libnotify-bin"):
                popup.notify("Title", "Body")

    def test_macos_still_uses_applescript_with_text_as_argv(self):
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(popup, "_osascript") as script:
            popup.notify("Title", "Body", "Subtitle")
        script.assert_called_once_with(popup._NOTIFY, "Title", "Body", "Subtitle", timeout=10)

    def test_stop_consumes_an_armed_popup_even_if_the_backend_fails(self):
        with tempfile.TemporaryDirectory() as directory, \
             mock.patch.object(tempfile, "gettempdir", return_value=directory), \
             mock.patch.object(sys, "argv", ["popup.py", "hook-stop"]), \
             mock.patch.object(sys, "stdin", io.StringIO('{"session_id":"fixture"}')), \
             mock.patch.object(popup, "notify", side_effect=RuntimeError("No notification service")) as notify:
            popup.arm("fixture", "Finished")
            popup.main()
            notify.assert_called_once_with("Claude Code", "Finished")
            self.assertEqual(list(Path(directory).iterdir()), [])


class LinuxDialogTests(unittest.TestCase):
    def setUp(self):
        self.window = mock.Mock()
        self.buttons = {}
        self.tk = SimpleNamespace(TclError=type("TclError", (Exception,), {}), LEFT="left", ACTIVE="active",
                                  Tk=mock.Mock(return_value=self.window),
                                  Message=mock.Mock(), Frame=mock.Mock(), Button=self.make_button)
        platform = mock.patch.object(sys, "platform", "linux")
        tk_module = mock.patch.dict(sys.modules, {"tkinter": self.tk})
        for patch in (platform, tk_module):
            patch.start()
            self.addCleanup(patch.stop)

    def make_button(self, _parent, *, text, command):
        widget = mock.Mock(invoke=command)
        self.buttons[text] = widget
        return widget

    def test_custom_button_returns_its_label(self):
        self.window.mainloop.side_effect = lambda: self.buttons["Try later"].invoke()
        self.assertEqual(popup.dialog("Title", "Body", ["Yes", "Try later", "Cancel"]), "Try later")
        self.window.destroy.assert_called_once()

    def test_return_uses_the_chosen_default(self):
        def press_return():
            bindings = dict(call.args for call in self.window.bind.call_args_list)
            bindings["<Return>"](None)

        self.window.mainloop.side_effect = press_return
        self.assertEqual(popup.dialog("Title", "Body", ["Yes", "Cancel"], "Yes"), "Yes")
        self.buttons["Yes"].focus_set.assert_called_once()

    def test_timeout_and_window_close_return_no_selection(self):
        for source in (self.window.after, self.window.protocol):
            with self.subTest(source=source):
                self.window.mainloop.side_effect = lambda: source.call_args.args[1]()
                self.assertIsNone(popup.dialog("Title", "Body", ["OK"], timeout=7))
        self.assertEqual(self.window.after.call_args.args[0], 7000)

    def test_headless_and_missing_tkinter_have_actionable_errors(self):
        self.tk.Tk.side_effect = self.tk.TclError("no display")
        with self.assertRaisesRegex(RuntimeError, "Linux desktop session"):
            popup.dialog("Title", "Body", ["OK"])
        with mock.patch.dict(sys.modules, {"tkinter": None}):
            with self.assertRaisesRegex(RuntimeError, "python3-tk"):
                popup.dialog("Title", "Body", ["OK"])


if __name__ == "__main__":
    unittest.main()
