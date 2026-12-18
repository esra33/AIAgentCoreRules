# Add model definitions for codex for the AIAgentCoreRules config

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem
Right now everything is defaulting to Astra 6.2 which is too expensive for our needs, we should be trying to use a lower model unless we really need the extra computing power.

## Resolution

Added Codex presets for `gpt-6-luna`, `gpt-6.2-sol`, and `gpt-6.3-astra` to the shared launch configuration, making them selectable in the dashboard. The frontier display identifies Astra as the most advanced preset. Select a default model in the dashboard to change launches; automatic tier selection remains tracked in backlog 0033.

Verified the configuration and launch command against a copy of the real config, confirmed the dashboard serves the presets, and the engineer tested the dashboard successfully. The 14 agent-launch tests passed. The full dashboard suite had two feature-review failures, and the lifecycle suite had five failures.
