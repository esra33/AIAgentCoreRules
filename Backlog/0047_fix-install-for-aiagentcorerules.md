# Fix install for AIAgentCoreRules

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Open

## Problem
The install for the agent core rules project right now has problematic pickers for choosing the output paths that are residues from the process being executed against unity and using GitIgnore as a baseline.

Instead, we should offer the following options per output directory target for the picker:

1. ProjectRoot
2. ProjectRoot/GitIgnoreAIOutput
3. User entered path.
