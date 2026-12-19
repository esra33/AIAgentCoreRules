# 0049 — Fix dashboard button contrast on Linux Mint

- **Priority:** Medium
- **Effort:** Small
- **Lane:** bug_fix
- **Depends on:** none
- **Status:** Resolved

## Problem

Gray buttons in the AIAgentCoreRules dashboard are reported to render so light on Linux Mint
that their labels are hard to read. This affects the usability of dashboard actions.

`Tools/dashboard/dashboard_server.py` builds the dashboard with the dark page shell in
`Tools/doc-review/review_server.py`, which declares `color-scheme: dark`. Ordinary buttons
such as **Config**, **Feature Review**, and **New backlog item** have no explicit foreground
and background pair in `Tools/dashboard/static/review_ui.css`. They are candidates for a
browser or desktop theme mismatch. The affected controls and computed colors still need to
be confirmed on Mint.

## Build

- Reproduce the issue in the reporting browser on Mint. Record the browser version, desktop
  theme, affected buttons, and computed text and background colors. Start with the header
  actions and the Config and New backlog item dialogs.
- Define a reusable style in `Tools/dashboard/static/review_ui.css` for the affected neutral
  buttons. Set the label, background, and border colors together and cover hover,
  `:focus-visible`, and disabled states. Apply it to the relevant button markup in
  `dashboard_server.py` and the affected view modules, using the existing dark palette.
  Keep the styles scoped to these dashboard controls so the shared doc-review shell and
  the existing tab, sort, and destructive-action styles retain their appearance.

## Acceptance criteria

- In the reporting browser on Linux Mint, enabled labels on the affected neutral buttons
  have at least 4.5:1 contrast against their rendered backgrounds at rest and on hover
  under both light and dark desktop themes.
- Keyboard focus is visible on the affected buttons, and disabled buttons are visually
  distinct. Config and New backlog item still open and dismiss from the keyboard.
- Smoke-check the updated buttons in a second browser on Mint. Confirm that the dashboard's
  tabs, backlog sort buttons, and destructive actions retain their existing appearance.
- The dashboard test suite passes with
  `python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'`.

## Resolution

Added the dashboard-only `.dash-neutral-button` style to Feature Review, Config,
New backlog item, and the five buttons in the Config and New backlog item dialogs.
The style sets the text, fill, and border explicitly and provides a hover fill,
a keyboard focus outline, and muted disabled colors.

Verified on Linux Mint 22.3 (Cinnamon) using isolated headless browser profiles:

- Chrome 159.0.8154.112 was the primary browser for verification because the
  reporting browser was unspecified. Before the fix, all eight buttons computed
  to white text on `#6b6b6b` at rest and on hover (5.33:1) with both Mint-Y-Aqua
  and Mint-Y-Dark-Aqua. The reported low contrast did not reproduce in that setup.
- With the fix, all eight buttons used `#e4e6eb` text on `#333944` at rest
  (9.29:1) and on `#4a5468` on hover (6.09:1) under both Mint themes,
  paired with the corresponding browser light and dark color preferences.
- In both Chrome configurations, tabbing to each button showed a 2 px blue
  focus outline. Disabling each button produced a distinct text and fill pair
  on hover. Enter opened both dialogs, and Escape and keyboard activation of
  Cancel each dismissed them.
- Firefox 162.0.1 with Mint-Y-Dark-Aqua showed the same rest colors on all eight
  buttons. Computed styles for the dashboard tabs, backlog sort buttons, Exit,
  Disregard, and Remove matched the original stylesheet. The destructive backlog
  actions were checked using open and skipped item fixtures.
- All 123 dashboard tests passed. Two existing Feature Review route tests were
  updated to mock the subprocess launcher already used by the dashboard.

To repeat the browser regression check, open the dashboard under each Mint
theme, inspect the buttons above at rest and on hover, and calculate contrast
from the computed text and fill colors. Tab through the buttons, open each
dialog with Enter, then dismiss it with Escape and with Cancel on separate
attempts. Inspect the disabled state while an action is pending or by setting
the button's `disabled` property in DevTools.
