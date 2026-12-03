---
name: stop-dashboard
description: Stop the running AIAgentCoreRules dashboard server (started by /start-dashboard). Use when the engineer runs /stop-dashboard or asks to stop, kill or shut down the dashboard.
---

# Stop Dashboard

Resolve `<tools>` to AIAgentCoreRules/Tools and run from the AIAgentCoreRules repo root.

1. Run `bash <tools>/dashboard/dashboard-control.sh status` to see whether one is running.
2. Run `bash <tools>/dashboard/dashboard-control.sh stop`. There is only ever one managed
   instance — no port/PID selection, unlike `/kill-server`.
3. Report the resulting status. Do not kill unrelated processes or use a bare lsof/kill-by-port
   command; the launcher verifies the PID and repo identity before stopping it.
4. The dashboard is persistent across LLM sessions. Never stop it merely because a session ends.
