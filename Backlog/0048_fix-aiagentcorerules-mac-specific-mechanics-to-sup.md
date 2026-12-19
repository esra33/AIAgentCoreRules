# Fix AIAgentCoreRules macOS-specific mechanics to support Linux Mint

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** large_task
- **Depends on:** none
- **Status:** Resolved

## Problem

Session launches and popups relied on AppleScript. Unity compiler and managed-source lookup
required the macOS bundle layout even with `UNITY_PATH` set. The installer already supported
Linux folder selection and command-line output paths. Item 0047 tracks a separate installer
output-path change.

## Build

- Use the shared one-shot launcher for Claude's `/new-session` and the dashboard and feature
  tracker launch actions. Use `x-terminal-emulator` on Mint and AppleScript on macOS.
- Use `notify-send` for Linux notifications and Tk for Linux dialogs. Keep the existing
  `arm` and Stop-hook flow.
- Discover Unity's bundled compiler and managed assemblies in the Linux `Editor/Data`
  layout and preserve macOS bundle discovery.

## Acceptance criteria

- The CLI, dashboard, and feature tracker can launch the configured agent on Linux Mint with the
  expected project, prompt, and model. Dry runs open no window. Launch errors tell the engineer how
  to recover. The macOS Terminal and Rider paths remain available.
- Direct and armed popups work on Mint. Dialogs respect the requested buttons, default, dismissal,
  and timeout. A desktop backend failure leaves the Stop hook able to finish.
- Unity tools locate the compiler and managed assemblies for the project version from the default
  Linux Hub location or a custom `UNITY_PATH`. Existing macOS compiler and source discovery works.
- Linux prerequisites and smoke-test steps are documented. The live Mint checks pass before
  closing the item.

## Implementation and test handoff

Automated verification on macOS passed for the new-session tests (8), focused resume tests (19),
dashboard agent tests (14), popup tests (8), Unity tools tests (49), and installer tests (82).
A stand-in terminal executed the one-shot scripts against copies of a real backlog item and
feature state. Both launches used the expected working directory and prompt. A copied project
version file also resolved the bundled compiler and managed assemblies from the installed
macOS Unity 6000.6.7f1 Editor. The installer preview left its scratch checkout unconfigured.

The broader suites reproduced baseline failures in two lifecycle rule-read tests (165/167
passed), two dashboard preview-start tests (121/123 passed), and two doc-review page contract
tests (209/211 passed).

### Linux Mint confirmation

From a logged-in Mint desktop with a terminal package that provides `x-terminal-emulator`, launch
`python3 Tools/new-session/new_session.py --in terminal "Reply with Mint smoke test passed"`.
Verify the new terminal starts Claude Code in the expected project. Try a dashboard or feature
tracker launch and check the selected project and agent.

With `libnotify-bin` and `python3-tk` installed, run
`python3 Tools/popup/popup.py notify "AIAgentCoreRules" "Mint smoke test"` and
`python3 Tools/popup/popup.py dialog "AIAgentCoreRules" "Choose a button" --buttons "OK,Later" --default OK`.
Check the banner, the selected button label, and the empty result on dismissal. Arm a banner in
a Claude session and confirm the next Stop hook displays it.

On a Unity project with generated `.csproj` files, run `typecheck.py` and
`unitysource.py status` from its project root. Repeat discovery with `UNITY_PATH` set to
the installed Linux `Editor` directory. Record the Mint results here before marking the item
Resolved.

### Linux Mint 22.3 verification

- The CLI, dashboard backlog action, and feature tracker resume action opened real GNOME Terminal
  windows and delivered the expected working directories, prompts, and models to argument
  recorders. The dry run opened no window. The missing-display error included the manual launch
  command. Live launches passed with inherited `GNOME_TERMINAL_SCREEN` and
  `GNOME_TERMINAL_SERVICE` cleared for the test.
- With those inherited identifiers present, GNOME Terminal reported that it could not find the
  screen, returned zero, and left the one-shot launchers unexecuted in the agent's test
  environment. The agent used argument recorders because Claude Code was absent from that
  environment.
- The desktop notification service received the direct and armed notifications. Tk dialogs
  returned the selected button and the specified default, and returned an empty result on
  Escape, window close, and timeout. With the display unavailable, the Stop hook cleared the
  armed request and exited successfully. The test used Tk packages extracted into a temporary
  directory.
- With Unity 6000.6.7f1, `typecheck.py --all` compiled one scratch assembly referencing the
  installed Unity managed assemblies. `unitysource.py status` found 157 modules. Both discovery
  paths worked with the real editor installation, through a symlink at the default Hub location
  under a temporary home and through an explicit `UNITY_PATH`. The status command also reported
  that the separate decompiler prerequisite `ilspycmd` was missing.
- On Mint, all focused new-session (8), popup (8), Unity tools (49), feature resume (19),
  dashboard agent (14), and setup (87) tests passed. The broad suites again showed two failures
  each in lifecycle (165/167 passed), dashboard (121/123 passed), and doc-review (209/211 passed).

## Resolution

The Linux Mint support merged in `08a36da` adds the shared terminal launcher, native desktop
notifications and Tk dialogs, and Linux Unity compiler and managed assembly discovery. The
engineer confirmed that the live Mint test was the intended test of the fix, confirmed it
worked, and approved closure. No additional launcher change was needed for this closure.
