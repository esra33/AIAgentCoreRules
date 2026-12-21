"""Render Markdown and HTML views from the two canonical JSON backlogs."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from track_progress import current_state, load_progress


ROOT = Path(__file__).resolve().parent
MAIN_FILE = ROOT / "backlog.json"
OPTIONAL_FILE = ROOT / "a-la-carte-backlog.json"
FEATURES_DIR = ROOT / "features"


def source_parts(source: str) -> tuple[str, str]:
    match = re.fullmatch(r"(.+?):(\d+)", source)
    return (match.group(1), source) if match else (source, source)


def validate(main: list[dict], optional: list[dict]) -> None:
    ids = [item["id"] for item in main + optional]
    if len(ids) != len(set(ids)):
        raise ValueError("Feature IDs must be unique across both backlogs")
    main_ids = {item["id"] for item in main}
    if main[-1]["id"] != "AR-07":
        raise ValueError("The main backlog must end at the local microserver milestone")
    for lane, features in (("main", main), ("a-la-carte", optional)):
        if [item["rank"] for item in features] != list(range(1, len(features) + 1)):
            raise ValueError(f"Ranks must be consecutive in {lane}")
        seen = set() if lane == "main" else set(main_ids)
        for feature in features:
            if not set(feature["depends_on"]).issubset(seen):
                raise ValueError(f"Dependency is missing or ordered after {feature['id']}")
            if not feature["build"] or not feature["acceptance"]:
                raise ValueError(f"Missing build or acceptance for {feature['id']}")
            if not feature["deliverables"] or any(not all(item.get(key) for key in ("artifact", "format", "purpose")) for item in feature["deliverables"]):
                raise ValueError(f"Missing deliverable detail for {feature['id']}")
            language = feature["implementation_language"]
            if language["status"] not in {"open", "chosen", "inherit_host", "not_applicable"} or not language.get("decision_rule"):
                raise ValueError(f"Invalid language decision for {feature['id']}")
            if language["status"] == "chosen" and not language.get("language"):
                raise ValueError(f"Missing chosen language for {feature['id']}")
            if language["status"] == "inherit_host" and language.get("from") != "AR-01":
                raise ValueError(f"Invalid inherited language source for {feature['id']}")
            for source in feature["sources"]:
                path, _ = source_parts(source)
                if not (ROOT.parent / path).is_file():
                    raise ValueError(f"Missing source: {source}")
            seen.add(feature["id"])


def markdown(feature: dict, lane: str, progress: dict) -> str:
    backlog_name = "backlog.json" if lane == "main" else "a-la-carte-backlog.json"
    dependencies = ", ".join(feature["depends_on"]) or "None"
    lines = [
        f"# {feature['id']} — {feature['title']}",
        "",
        f"> Generated from [{backlog_name}](../../{backlog_name}). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.",
        "",
        f"- **Priority within {lane}:** {feature['rank']}",
        f"- **Horizon:** {feature['horizon']}",
        f"- **Kind:** {feature['kind']}",
        f"- **Depends on:** {dependencies}",
        "",
        "## Problem",
        "",
        feature["problem"],
        "",
        "## Build",
        "",
    ]
    lines.extend(f"- {item}" for item in feature["build"])
    lines.extend(["", "## Acceptance criteria", ""])
    lines.extend(f"- {item}" for item in feature["acceptance"])
    lines.extend(["", "## Deliverables", ""])
    lines.extend(f"- **{item['artifact']}** — {item['format']}. {item['purpose']}" for item in feature["deliverables"])
    language = feature["implementation_language"]
    label = language["status"].replace("_", " ")
    if language.get("candidates"):
        label += " (" + ", ".join(language["candidates"]) + ")"
    if language.get("language"):
        label += f" ({language['language']})"
    if language.get("from"):
        label += f" from {language['from']}"
    lines.extend(["", "## Implementation language", "", f"**Decision:** {label}. {language['decision_rule']}"])
    lines.extend(["", "## Source references", ""])
    for source in feature["sources"]:
        path, label = source_parts(source)
        lines.append(f"- [{label}](../../../{path})")
    status = progress["statuses"][feature["id"]]
    latest = progress["latest_status_events"].get(feature["id"])
    decisions = [event for event in progress["decisions"] if event["item_id"] == feature["id"] and event["event_id"] not in progress["superseded"]]
    lines.extend(["", "## Progress", "", f"**Current status:** {status}. [Full history](../../progress.json).", ""])
    if latest:
        lines.append(f"Last update: {latest['at']} by {latest['actor']}. {latest['note']}")
        if latest["evidence"]:
            lines.extend(["", "Evidence:", ""])
            lines.extend(f"- {reference}" for reference in latest["evidence"])
        lines.append("")
    if decisions:
        lines.append("**Current decisions:**")
        lines.append("")
        lines.extend(f"- {event['event_id']}: {event['question']} → {event['outcome']}" for event in decisions)
    else:
        lines.append("No feature decisions recorded yet.")
    return "\n".join(lines) + "\n"


def catalog_markdown(optional: list[dict]) -> str:
    lines = [
        "# Selected à la carte backlog",
        "",
        "This list is generated from [a-la-carte-backlog.json](a-la-carte-backlog.json). Its items can be selected after the main microserver foundation is ready; inclusion is not a commitment to build every item. [DeferredCandidates.md](DeferredCandidates.md) records candidates not selected now.",
        "",
        "| Selection order | Capability | Brief |",
        "|---:|---|---|",
    ]
    for feature in optional:
        path = f"features/a-la-carte/{feature['id']}-{feature['slug']}.md"
        lines.append(f"| {feature['rank']} | {feature['title']} | [{feature['id']}]({path}) |")
    lines.extend(["", "[Main architecture backlog](backlog.json) ends with a local microserver that already has backlog operations in its first vertical slice.", ""])
    return "\n".join(lines)


def table_rows(features: list[dict], lane: str, statuses: dict[str, str]) -> str:
    rows: list[str] = []
    for feature in features:
        label = f"{feature['id']}-{feature['slug']}.md"
        rows.append(
            "<tr>"
            f"<td class='rank'>{feature['rank']:02}</td>"
            f"<td><a href='features/{lane}/{html.escape(label)}'>{html.escape(feature['title'])}</a><small>{html.escape(feature['id'])} · {html.escape(feature['kind'])}</small></td>"
            f"<td>{html.escape(statuses[feature['id']].replace('_', ' '))}</td>"
            f"<td>{html.escape(', '.join(dict.fromkeys(item['format'] for item in feature['deliverables'])))}</td>"
            f"<td>{html.escape(feature['implementation_language'].get('language', feature['implementation_language']['status'].replace('_', ' ')))}</td>"
            f"<td>{html.escape(', '.join(feature['depends_on']) or '—')}</td>"
            "</tr>"
        )
    return "".join(rows)


def render_html(main: list[dict], optional: list[dict], progress: dict) -> str:
    main_rows = table_rows(main, "main", progress["statuses"])
    optional_rows = table_rows(optional, "a-la-carte", progress["statuses"])
    done_count = sum(status == "done" for status in progress["statuses"].values())
    decision_rows: list[str] = []
    for event in progress["decisions"]:
        marker = "superseded" if event["event_id"] in progress["superseded"] else "current"
        decision_rows.append(
            "<tr>"
            f"<td>{html.escape(event['event_id'])}<small>{html.escape(marker)}</small></td>"
            f"<td>{html.escape(event['item_id'])}</td>"
            f"<td>{html.escape(event['question'])}</td>"
            f"<td>{html.escape(event['outcome'])}<small>{html.escape(event['rationale'])}</small></td>"
            f"<td>{html.escape(event['actor'])}<small>{html.escape(event['at'])}</small></td>"
            "</tr>"
        )
    decision_table = "".join(decision_rows) or "<tr><td colspan='5'>No decisions recorded yet.</td></tr>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Architecture rework — findings and two backlogs</title>
<style>
:root {{ color-scheme:light; --ink:#17243a; --muted:#52627a; --line:#dce4eb; --panel:#fff; --bg:#f3f6f8; --accent:#1e5b67; }}
* {{ box-sizing:border-box; }} body {{ margin:0; background:var(--bg); color:var(--ink); font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif; }}
main {{ max-width:1120px; margin:auto; padding:42px 22px 70px; }} h1 {{ font-size:clamp(2rem,4vw,3.3rem); line-height:1.08; margin:8px 0 18px; letter-spacing:-.035em; }} h2 {{ margin:0 0 14px; font-size:1.3rem; }}
p {{ margin:0 0 13px; }} .eyebrow {{ color:var(--accent); font-size:.77rem; font-weight:800; text-transform:uppercase; letter-spacing:.13em; }} .lead {{ color:var(--muted); font-size:1.14rem; max-width:800px; }}
section {{ background:var(--panel); border:1px solid var(--line); border-radius:16px; padding:23px; margin-top:22px; box-shadow:0 4px 20px #14263c08; }}
.grid {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; }} .card {{ background:#eef4f5; border-radius:12px; padding:17px; }} .card strong {{ display:block; font-size:1.55rem; line-height:1.2; }} .card span {{ color:var(--muted); font-size:.91rem; }}
ul,ol {{ padding-left:23px; margin:10px 0 0; }} li {{ margin:7px 0; }} a {{ color:#155d72; text-underline-offset:3px; }} table {{ width:100%; border-collapse:collapse; }} th {{ text-align:left; color:var(--muted); font-size:.76rem; text-transform:uppercase; letter-spacing:.07em; }} td,th {{ padding:11px 10px; border-bottom:1px solid var(--line); vertical-align:top; }} tr:last-child td {{ border:0; }} td small {{ display:block; color:var(--muted); }} .rank {{ font-variant-numeric:tabular-nums; font-weight:700; }} .scroll {{ overflow-x:auto; }} footer {{ color:var(--muted); font-size:.9rem; margin-top:24px; }}
@media(max-width:720px) {{ .grid {{ grid-template-columns:1fr; }} section {{ padding:18px; }} td,th {{ padding:9px 6px; }} }}
</style></head><body><main>
<p class="eyebrow">Architecture rework · investigation report</p>
<h1>Build the core. Then select capabilities.</h1>
<p class="lead">The maintenance concern is valid. The main backlog builds a plugin-driven architecture and ends with a usable local microserver. A separate à la carte backlog holds standalone capabilities for later selection.</p>
<section><h2>Planning and progress</h2><div class="grid">
<div class="card"><strong>{len(main)} main items</strong><span>Required path to the local microserver</span></div>
<div class="card"><strong>{len(optional)} à la carte items</strong><span>Separately prioritized options</span></div>
<div class="card"><strong>{done_count} done</strong><span>Progress comes from progress.json</span></div>
</div></section>
<section><h2>Architecture decisions</h2><ul>
<li>The main sequence covers the plugin host, scoped instructions, context compiler, agent workflow runner, blackboard, and integrated local microserver.</li>
<li>AR-01 starts the microserver with backlog list, detail, create, edit, and priority operations. AR-07 integrates the remaining services. Progress and decisions are recorded separately from planning scope.</li>
<li>Feature Review and AR-08 onward live in the à la carte backlog. Governance adaptation and Unity/C# tooling remain deferred.</li>
<li>The context compiler selects rules and evidence references; the coordinator pauses at gates; the owning service validates approvals and revisions.</li>
<li>Existing Python operations are source references for selective use. Backward compatibility is not a default requirement.</li>
</ul><p><a href="Strategy.md">Architecture strategy</a> · <a href="SalvageAssessment.md">Salvage assessment</a> · <a href="OperationInventory.md">Operation inventory</a></p></section>
<section><h2>Main backlog</h2><p><a href="backlog.json">backlog.json</a> is authoritative for this order and scope. The final item is the integrated local microserver. Output formats and language decisions are recorded per feature.</p><div class="scroll"><table><thead><tr><th>Rank</th><th>Feature</th><th>Progress</th><th>Output formats</th><th>Runtime language</th><th>Depends on</th></tr></thead><tbody>{main_rows}</tbody></table></div></section>
<section><h2>À la carte backlog</h2><p><a href="a-la-carte-backlog.json">a-la-carte-backlog.json</a> is authoritative for optional selection order and scope. These items are outside the main completion milestone.</p><div class="scroll"><table><thead><tr><th>Rank</th><th>Feature</th><th>Progress</th><th>Output formats</th><th>Runtime language</th><th>Depends on</th></tr></thead><tbody>{optional_rows}</tbody></table></div></section>
<section><h2>Decision history</h2><p>Attributed outcomes and rationales come from <a href="progress.json">progress.json</a>. A revised decision supersedes its earlier event; both remain visible.</p><div class="scroll"><table><thead><tr><th>Event</th><th>Scope</th><th>Question</th><th>Outcome and rationale</th><th>Recorded by</th></tr></thead><tbody>{decision_table}</tbody></table></div></section>
<section><h2>Next steps</h2><ol>
<li>Work through the main backlog and verify each architecture boundary.</li>
<li>Build backlog operations as the first vertical slice of the local microserver, then integrate the remaining services.</li>
<li>Choose à la carte capabilities as their use cases arise.</li>
<li>Use the <a href="Tracking.md">progress command</a> to record work states and decisions as the items advance.</li>
</ol><p><a href="TransferInstructions.md">Transfer guide</a> · <a href="CapabilityCandidates.md">À la carte list</a> · <a href="DeferredCandidates.md">Deferred decisions</a></p></section>
<footer>This report is generated from the two planning JSON backlogs and progress.json. Edit the planning files for feature scope and order; use the progress command for status and decisions.</footer>
</main></body></html>
"""


def main() -> None:
    main_data = json.loads(MAIN_FILE.read_text(encoding="utf-8"))
    optional_data = json.loads(OPTIONAL_FILE.read_text(encoding="utf-8"))
    if main_data["schema_version"] != 1 or optional_data["schema_version"] != 1:
        raise ValueError("Unsupported backlog schema")
    main_features = main_data["features"]
    optional_features = optional_data["features"]
    validate(main_features, optional_features)
    progress_data = load_progress(ROOT)
    progress = current_state(main_features + optional_features, progress_data["events"])
    expected: set[Path] = set()
    for lane, features in (("main", main_features), ("a-la-carte", optional_features)):
        directory = FEATURES_DIR / lane
        directory.mkdir(parents=True, exist_ok=True)
        for feature in features:
            path = directory / f"{feature['id']}-{feature['slug']}.md"
            path.write_text(markdown(feature, lane, progress), encoding="utf-8")
            expected.add(path)
    stale = set(FEATURES_DIR.rglob("AR-*.md")) - expected
    for path in stale:
        if "> Generated from [" not in path.read_text(encoding="utf-8"):
            raise ValueError(f"Refusing to remove a non-generated brief: {path}")
        path.unlink()
    (ROOT / "CapabilityCandidates.md").write_text(catalog_markdown(optional_features), encoding="utf-8")
    (ROOT / "Report.html").write_text(render_html(main_features, optional_features, progress), encoding="utf-8")
    print(f"Rendered {len(main_features)} main and {len(optional_features)} à la carte briefs, plus Report.html")


if __name__ == "__main__":
    main()
