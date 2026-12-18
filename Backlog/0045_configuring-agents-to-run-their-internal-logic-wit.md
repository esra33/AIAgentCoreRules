# configuring agents to run their internal logic without using full natural language to reduce token usage

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

## Problem
To cut token usage, I would configure your agents to use domain-specific shorthand, symbolic notation, or ultra-compact JSON for their internal reasoning and agent-to-agent communication, reserving full natural language only for the final user-facing output.
Standard Chain-of-Thought (CoT) wastes tokens on conversational filler ("Let me think about this step by step...", "Based on the previous output..."). By stripping away grammar and using structured formats, you can often reduce internal token consumption by 50% to 80% while improving parsing reliability.

1. Choose an Internal Representation Format


Format	Best For	Token Savings	Reliability / Ease of Setup
Compact JSON / YAML	Agent-to-agent handoffs & state tracking	Moderate (30–50%)	High (Native structured outputs)
Telegraphic / Caveman English	Internal Chain-of-Thought (CoT)	High (50–70%)	High (Easy to prompt via few-shot)
Symbolic / DSL (Domain-Specific Language)	Complex state machines & routing	Very High (60–80%)	Medium (Requires strict schema/examples)


2. Implementation Strategies

• Enforce "Telegraphic" Reasoning (Compressed CoT)
Instruct the model to drop articles (a, an, the), linking verbs, and polite transitions inside <thought> tags. Provide 2–3 few-shot examples in your system prompt to anchor the pattern.
	• Standard (26 tokens): "The user wants to cancel their subscription, so I need to check their account status first before processing a refund."
	• Telegraphic (10 tokens): Goal: cancel sub. Step 1: check acct_status -> eval refund_elig.
• Create a Custom Symbolic DSL
Define a strict set of symbols and abbreviations in the system prompt for recurring actions.
	• Example Legend: U: (User), G: (Goal), T: (Tool), -> (Leads to), ? (Condition/Check), ! (Error/Constraint).
	• Internal Trace: U:refund_req | ?sub_active=T & days<30 -> T:process_refund(id=123) | !else:deny
• Use Minified JSON with Short Keys for Multi-Agent Handoffs
When Agent A passes state to Agent B, strip whitespace and use 1-to-3-character keys defined in a shared schema.
	• Bloated: {"user_intent": "billing_issue", "confidence_score": 0.95, "next_agent": "support_tier_2"}
	• Compressed: {"i":"bill","c":0.95,"nxt":"t2"}
• Use Token-Efficient Delimiters
Avoid verbose XML tags like <internal_monologue_step_one> which burn multiple tokens per tag. Use single-character delimiters or short symbols like ###, |, or <t> / </t>.
• Suppress Reasoning Tokens via API Parameters
If you are using native reasoning models (like OpenAI's o-series or Claude with extended thinking), check if your workload actually needs deep reasoning. Explicitly set reasoning_effort: "low" or cap thinking_budget tokens so the model doesn't overthink simple routing tasks.

3. Key Trade-offs & Caveats

• Reasoning Degradation: Extreme compression can occasionally hurt performance on complex logic or multi-hop math because models rely on token generation as "working memory." Keep compression moderate (telegraphic English or light symbols) for complex tasks.
• Debugging Readability: Highly cryptic DSLs make human debugging harder. Keep a simple decoder script or stick to readable abbreviations (e.g., chk_auth instead of c_a).
• Prompt Overhead: Defining a complex custom DSL in the system prompt adds input tokens. This only pays off if you use prompt caching or if your agent generates long internal traces.

## Build

Extend the existing shared prompt in [Stop and Verify](../Rules/StopAndVerify.md) with compact,
readable working notes and agent handoffs. Reuse the Claude Code and Codex rule loading already
provided by the installer. Document the behavior in [Work Modes and Routing](../Documentation/02_WorkModes.md).

## Acceptance criteria

- A fresh Claude Code or Codex install points to the shared rule containing the guidance.
- The guidance covers both optional working notes and agent handoffs. It preserves required
  schemas, exact identifiers, evidence, uncertainty and consequential constraints.
- A compact example from a real handoff carries the same status, evidence, constraint and next
  action in less text than the equivalent prose.
- User-facing messages and reports retain clear natural language and their requested formats.

## Resolution

The shared Stop and Verify prompt now directs agents to use short, readable fields for working
notes and handoffs. It preserves the receiving agent's schema, exact identifiers, evidence,
constraints and uncertainty. Work Modes and Routing documents the same guidance, including
clear natural language and the requested format for user-facing messages and reports.

A fresh install into a temporary Git project using a copy of the repository generated both
`CLAUDE.md` and `AGENTS.md`. Both entry points resolved to the updated shared rule. Review
confirmed the rule and documentation cover optional notes, handoffs and user-facing formats.
All 87 setup tests and 7 backlog parser tests passed.

A [0048 handoff](0048_fix-aiagentcorerules-mac-specific-mechanics-to-sup.md#linux-mint-confirmation)
excerpt went from 286 to 222 characters. It retained the status, passed-test count, desktop
prerequisite and exact launch command.

```text
Status: In Progress | Evidence: macOS new-session tests 8/8 | Requires: logged-in Linux Mint desktop, x-terminal-emulator | Next: `python3 Tools/new-session/new_session.py --in terminal "Reply with Mint smoke test passed"`
```

Verification covered rule loading and text length. Live model adherence and model-side token
savings remain unmeasured.
