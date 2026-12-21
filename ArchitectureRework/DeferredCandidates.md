# Candidates not added to the à la carte catalog

These decisions preserve the reasoning without keeping the candidates on the selected list. A candidate can return when a concrete workflow needs it. The existing operations remain indexed in [OperationInventory.md](OperationInventory.md).

| Candidate | Current decision and reason |
|---|---|
| Governance policy adapter | Removed at the engineer's request. Host tool permission remains host-owned; the rework does not create a separate governance capability now. |
| Unity/C# tools | Removed at the engineer's request. Current operations remain available as source references for a project-specific choice. |
| Old CLI/HTTP names and outputs | No general backward compatibility requirement. Migrate a specific caller only when needed. |
| MCP wrapper for every command | Expose only selected agent-facing operations. MCP is an adapter. |
| Universal evidence, approval, and revision plugin | The compiler selects applicable checks; the coordinator pauses; the owning capability validates evidence, approvals, and writes. |
| Historical CreateFeature workflow migration | Old versions are references. Migrate an active run or workflow only for a concrete need. |
| Visual workflow editor in the first build | Prove template validation and deterministic execution before considering an editor; see [0050](../Backlog/0050_implement-a-way-to-design-agent-execution-architec.md). |
| Generic backlog code generator | Reuse through the plugin host and selected Dashboard Backlog capability, without cloning server wiring. |
| Blackboard tabs in every server | Add a view only where a selected workflow needs it. |
| Diagram-to-task links as a separate plugin | Select the operation inside feature planning or diagram editing if needed. |
| Setup installer, report renderer, command catalog | Infrastructure and design references, not selectable user capabilities. |
| Confluence export, image-description cache, desktop popup, old session launcher | Specialized operations remain in the inventory; promote individually for a concrete need. |
