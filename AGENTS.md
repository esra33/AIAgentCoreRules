# Agent instructions

Before substantive work, read these source files in order:

1. `Rules/MetaRouter.md`
2. `Rules/StopAndVerify.md`
3. `Rules/CoreTags.md`
4. `Rules/GovernancePolicy.md`


Follow the router and resolve its relative paths against its Rules directory.
Use available filesystem reading tools when a dedicated Read tool is absent.
Invoke discovered skills with `$skill-name`; interpret Claude-specific tool names
using available equivalents. Do not assume Claude hooks, launch commands, or
session metrics work in Codex. Report unavailable tooling without inventing results.
