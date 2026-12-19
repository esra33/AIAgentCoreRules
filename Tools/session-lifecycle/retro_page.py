"""retro.md -> retro.html, and proposal status tracking for /end-session retrospectives.

retro.md stays the source of truth. Each proposal's status lives in its "## Applied" section,
one line per proposal, in the shape session_meta_report.py already reads:

    - #1 applied: <file> — <what changed>
    - #2 skipped: <reason>
    - #3 pending: <optional note>

mark() rewrites one of those lines; render() turns the whole retro into a standalone HTML page
(no external assets) with a progress bar and a status badge on every proposal. A page opened
from disk cannot write back, so each open proposal carries a button that copies the command
that marks it.

Dependency-free: imported by session_lifecycle.py.
"""

import html
import json
import os
import re
import shlex

STATUSES = ["applied", "skipped", "pending"]
# token_breakdown.STANDARDIZED, repeated so the page renders without importing the estimator.
STANDARDIZED_NAMES = ["Runnable tools", "Session lifecycle", "Skills", "Rule & process loads", "Subagents"]
APPLIED_LINE = re.compile(r"^\s*[-*]\s*#(\d+)\s+(applied|skipped|pending)\b:?\s*(.*)$", re.I)


# ---------------------------------------------------------------- parse

def split_sections(text):
    """(title, [(heading, body)]) for the '# ' title and each '## ' section, in order."""
    title, sections, heading, body = "", [], None, []
    for line in text.splitlines():
        if line.startswith("# ") and not title and heading is None:
            title = line[2:].strip()
        elif line.startswith("## "):
            if heading is not None:
                sections.append((heading, "\n".join(body).strip("\n")))
            heading, body = line[3:].strip(), []
        elif heading is not None:
            body.append(line)
    if heading is not None:
        sections.append((heading, "\n".join(body).strip("\n")))
    return title, sections


def section(sections, name):
    for heading, body in sections:
        if heading.lower() == name.lower():
            return body
    return None


def split_row(line):
    """Cells of a Markdown table row; a pipe inside `code` does not split."""
    row = line.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") else row
    cells, current, in_code = [], "", False
    for char in row:
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code:
            cells.append(current.strip())
            current = ""
        else:
            current += char
    cells.append(current.strip())
    return cells


def is_separator(line):
    return bool(re.match(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$", line))


def proposals(sections):
    """Rows of the Proposed changes table: [{n, file, change, why}]."""
    body = section(sections, "Proposed changes") or ""
    rows = []
    for line in body.splitlines():
        if not line.strip().startswith("|") or is_separator(line):
            continue
        cells = split_row(line)
        number = re.match(r"^#?\s*(\d+)$", cells[0]) if cells else None
        if not number:
            continue   # header row
        cells += [""] * (4 - len(cells))
        rows.append({"n": int(number.group(1)), "file": cells[1], "change": cells[2], "why": cells[3]})
    return rows


def applied(sections):
    """{n: (status, detail)} from the Applied section."""
    result = {}
    for line in (section(sections, "Applied") or "").splitlines():
        match = APPLIED_LINE.match(line)
        if match:
            result[int(match.group(1))] = (match.group(2).lower(), match.group(3).strip())
    return result


def statuses(text):
    """[{n, file, change, why, status, detail}] — a proposal with no Applied line is pending."""
    _title, sections = split_sections(text)
    recorded = applied(sections)
    items = []
    for proposal in proposals(sections):
        status, detail = recorded.get(proposal["n"], ("pending", ""))
        items.append(dict(proposal, status=status, detail=detail))
    return items


# ---------------------------------------------------------------- mark

def mark(text, number, status, detail=None):
    """retro.md text with proposal #number set to status. Creates the Applied section, with a
    pending line for every other proposal, when it is missing. detail=None keeps the old note
    only when the status is unchanged; a note like "awaiting engineer decision" must not survive
    the decision."""
    if status not in STATUSES:
        raise ValueError("status must be one of %s" % ", ".join(STATUSES))
    _title, sections = split_sections(text)
    known = [p["n"] for p in proposals(sections)]
    if number not in known:
        raise ValueError("retro has no proposal #%d (proposals: %s)" % (number, ", ".join("#%d" % n for n in known) or "none"))
    recorded = applied(sections)
    if detail is None:
        old_status, old_detail = recorded.get(number, ("pending", ""))
        detail = old_detail if old_status == status else ""
    new_line = "- #%d %s%s" % (number, status, (": " + detail) if detail else "")

    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().lower() == "## applied"), None)
    if start is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", "## Applied"]
        lines += [new_line if n == number else "- #%d pending" % n for n in known]
        return "\n".join(lines) + "\n"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    for i in range(start + 1, end):
        match = APPLIED_LINE.match(lines[i])
        if match and int(match.group(1)) == number:
            lines[i] = new_line
            return "\n".join(lines) + "\n"
    # No line yet for this proposal: insert in number order, after the last numbered line before it.
    insert_at = start + 1
    for i in range(start + 1, end):
        match = APPLIED_LINE.match(lines[i])
        if match and int(match.group(1)) < number:
            insert_at = i + 1
        elif lines[i].strip().lower() == "- none proposed":
            lines[i] = ""
    lines.insert(insert_at, new_line)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- markdown -> html

def inline(text):
    """Escape, then render `code`, **bold**, _italic_ / *italic* and [links](url)."""
    # Code spans become placeholders first, so **bold** may wrap `code` and code is never formatted.
    codes = []

    def stash(match):
        codes.append("<code>%s</code>" % html.escape(match.group(1)))
        return "\x00%d\x00" % (len(codes) - 1)

    text = html.escape(re.sub(r"`([^`]*)`", stash, text), quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                  lambda m: '<a href="%s">%s</a>' % (m[2].replace('"', '&quot;'), m[1]), text)
    return re.sub(r"\x00(\d+)\x00", lambda match: codes[int(match.group(1))], text)


def blocks(body, *, heading_ids=False):
    """Minimal Markdown block renderer for retro sections: ### headings, tables, bullet and
    numbered lists (indented lines continue an item), fenced code and paragraphs."""
    out, lines, i = [], body.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
        elif stripped.startswith("```"):
            code, i = [], i + 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(code)))
            i += 1
        elif stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            level = min(len(stripped) - len(stripped.lstrip("#")) + (not heading_ids), 6)
            anchor = ''
            if heading_ids:
                slug = re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                anchor = ' id="%s"' % html.escape(slug, quote=True)
            out.append("<h%d%s>%s</h%d>" % (level, anchor, inline(heading), level))
            i += 1
        elif stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not is_separator(lines[i]):
                    rows.append(split_row(lines[i]))
                i += 1
            head, rest = rows[0], rows[1:]
            table = ["<div class=\"scroll\"><table><thead><tr>"]
            table += ["<th>%s</th>" % inline(cell) for cell in head]
            table.append("</tr></thead><tbody>")
            for row in rest:
                table.append("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(cell) for cell in row))
            table.append("</tbody></table></div>")
            out.append("".join(table))
        elif re.match(r"^\s*([-*]|\d+\.)\s+", line):
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []
            while i < len(lines):
                item = re.match(r"^\s*([-*]|\d+\.)\s+(.*)$", lines[i])
                if item and (bool(re.match(r"^\s*\d+\.", lines[i])) == ordered):
                    items.append(item.group(2))
                elif items and lines[i].startswith((" ", "\t")) and lines[i].strip():
                    items[-1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % inline(t) for t in items), tag))
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^\s*(\||#|```|[-*]\s|\d+\.\s)", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append("<p>%s</p>" % inline(" ".join(para)))
    return "\n".join(out)


# ---------------------------------------------------------------- token charts

STANDARDIZED_COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"]


def compact(number):
    """12345678 -> '12.3M'."""
    number = float(number or 0)
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(number) >= limit:
            return ("%.1f" % (number / limit)).rstrip("0").rstrip(".") + suffix
    return "%d" % number


def bar_rows(rows, maximum):
    """Horizontal bars: rows of (label, value, css color, tooltip, right-hand text)."""
    out = []
    for label, value, color, tip, note in rows:
        width = 100.0 * value / maximum if maximum else 0
        out.append('<div class="brow" data-tip="%s"><span class="blabel">%s</span>'
                   '<span class="btrack"><span class="bfill" style="width:%.2f%%;background:%s"></span></span>'
                   '<span class="bvalue">%s</span></div>' % (html.escape(tip, quote=True), html.escape(label),
                                                            max(width, 0.6) if value else 0, color, note))
    return '<div class="bars">%s</div>' % "".join(out)


def average(values):
    return sum(values) / float(len(values)) if values else 0


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return 0 if not ordered else ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2.0


def comparison_chart(state):
    sessions = state.get("comparison") or []
    current = next((s for s in sessions if s.get("current")), None)
    others = [s for s in sessions if not s.get("current")]
    if not current or not others:
        return '<p class="muted">Needs this session and at least one other compiled session.</p>'
    lane = state.get("lane")
    same_lane = [s for s in others if s.get("lane") == lane]
    rows = [("This session", current["tokens"], "var(--s1)",
             "This session: %s tokens, %d model calls" % ("{:,}".format(current["tokens"]), current["calls"]))]
    rows.append(("Average, all sessions", average([s["tokens"] for s in others]), "var(--neutral)",
                 "Mean of %d other sessions" % len(others)))
    rows.append(("Median, all sessions", median([s["tokens"] for s in others]), "var(--neutral)",
                 "Median of %d other sessions; the mean is pulled up by a few long sessions" % len(others)))
    if same_lane and lane:
        rows.append(("Average, %s" % lane.replace("_", " "), average([s["tokens"] for s in same_lane]),
                     "var(--neutral)", "Mean of %d other %s sessions" % (len(same_lane), lane)))
    maximum = max(row[1] for row in rows)
    ratio = current["tokens"] / rows[1][1] if rows[1][1] else 0
    head = ('<div class="tiles"><div class="tile"><span class="tval">%s</span><span class="tlab">tokens this session'
            '</span></div><div class="tile"><span class="tval">%.1f×</span><span class="tlab">the all-session average'
            '</span></div><div class="tile"><span class="tval">%d</span><span class="tlab">model calls (avg %d)</span>'
            '</div></div>') % (compact(current["tokens"]), ratio, current["calls"],
                               average([s["calls"] for s in others]))
    return head + bar_rows([(label, value, color, tip + ": " + "{:,}".format(int(value)) if label != "This session" else tip,
                             compact(value)) for label, value, color, tip in rows], maximum)


def standardized_chart(breakdown):
    total, categories = breakdown["total"], breakdown["categories"]
    names = list(categories)
    colors = {name: STANDARDIZED_COLORS[i] for i, name in enumerate(n for n in names if n in STANDARDIZED_NAMES)}
    colors.update({"Ad-hoc tool calls": "var(--neutral)", "Session startup overhead": "var(--neutral-2)",
                   "Conversation growth": "var(--neutral-3)"})
    segments, legend = [], []
    for name in names:
        share = 100.0 * categories[name] / total if total else 0
        tip = "%s: %s tokens (%.1f%%)" % (name, "{:,}".format(categories[name]), share)
        if share >= 0.05:
            segments.append('<span class="seg" data-tip="%s" style="flex:%.4f;background:%s"></span>'
                            % (html.escape(tip, quote=True), share, colors[name]))
        legend.append('<tr data-tip="%s"><td><span class="sw" style="background:%s"></span>%s</td><td>%s</td>'
                      '<td class="num">%s</td><td class="num">%.1f%%</td></tr>'
                      % (html.escape(tip, quote=True), colors[name], html.escape(name),
                         "standardized" if name in STANDARDIZED_NAMES else "–", "{:,}".format(categories[name]), share))
    standardized = breakdown["standardized"]
    head = ('<div class="tiles"><div class="tile"><span class="tval">%s</span><span class="tlab">tokens on standardized '
            'operations</span></div><div class="tile"><span class="tval">%.1f%%</span><span class="tlab">of %s total'
            '</span></div></div>') % (compact(standardized), 100.0 * standardized / total if total else 0, compact(total))
    return (head + '<div class="stack">%s</div>' % "".join(segments)
            + '<div class="scroll"><table class="legend"><thead><tr><th>Category</th><th>Kind</th><th class="num">'
              'Tokens</th><th class="num">Share</th></tr></thead><tbody>%s</tbody></table></div>' % "".join(legend))


def savings_chart(breakdown):
    savings = sorted(breakdown["savings"].items(), key=lambda item: -item[1]["tokens"])
    used = [(name, saving) for name, saving in savings if saving["count"]]
    if not used:
        return '<p class="muted">No saving mechanism was used this session.</p>'
    maximum = max(saving["tokens"] for _name, saving in used)
    rows = [(name, saving["tokens"], "var(--s3)",
             "%s: ~%s tokens and ~%d round-trips saved over %d use%s" % (
                 name, "{:,}".format(saving["tokens"]), saving["round_trips"], saving["count"],
                 "" if saving["count"] == 1 else "s"),
             "%s · %d round-trip%s" % (compact(saving["tokens"]), saving["round_trips"],
                                      "" if saving["round_trips"] == 1 else "s"))
            for name, saving in used]
    unused = [name for name, saving in savings if not saving["count"]]
    assumptions = breakdown.get("assumptions") or {}
    note = ("Guesstimates. Parallel calls: each extra call in one message saves a round-trip that would re-read the "
            "context. Subagents: what the subagent read stays out of the main context for every later call. "
            "Partial reads: the unread part of the file × later calls. Runnable tools, and doc_review.py against "
            "doing the same through Miro/Confluence MCP calls: each call is assumed to "
            "replace %s." % "; ".join("%s ≈ %s tokens + %d round-trips" % (tool, compact(a["tokens"]), a["round_trips"])
                                      for tool, a in sorted(assumptions.items())))
    return (bar_rows(rows, maximum)
            + ('<p class="muted small">Not used: %s.</p>' % html.escape(", ".join(unused)) if unused else "")
            + '<p class="muted small">%s</p>' % html.escape(note))


def token_charts(folder):
    """The Token charts section body, from session.json; None when there is nothing to chart."""
    try:
        with open(os.path.join(folder, "session.json")) as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        return None
    breakdown = state.get("breakdown") or {}
    tokens = state.get("tokens") or {}
    if not breakdown.get("total") and not state.get("comparison") and not tokens.get("available"):
        return None
    parts = ['<p class="muted small">Estimated from the transcript; each model call counted once. '
             'See "Token breakdown" in metrics.md.</p>',
             "<h3>Tokens: this session vs average</h3>", comparison_chart(state)]
    if breakdown.get("total"):
        parts += ["<h3>Standardized operations</h3>", standardized_chart(breakdown),
                  "<h3>What saved tokens and round-trips</h3>", savings_chart(breakdown)]
    if not breakdown.get("total") and not state.get("comparison"):
        parts = []
    if tokens.get("available"):
        total, turns = tokens.get("total_tokens"), tokens.get("turns")
        stats = [("Total tokens (recorded)", total), ("Turns", turns),
                 ("Average tokens / turn", total / turns if total is not None and turns else None)]
        tiles = ''.join('<div class="tile"><span class="tval">%s</span><span class="tlab">%s</span></div>'
                        % ("Unavailable" if value is None else format(value, ",.1f").removesuffix(".0"), label)
                        for label, value in stats)
        parts.insert(0, '<h3>Session usage</h3><div class="tiles">%s</div>' % tiles)
    return "\n".join(parts)


# ---------------------------------------------------------------- render

def mark_command(script_path, folder, number, status, retro_path=None):
    if retro_path:
        return 'python3 "%s" retro --path "%s" --mark %d --status %s --note "<what changed>"' % (
            script_path, retro_path, number, status)
    return 'python3 "%s" retro --folder "%s" --mark %d --status %s --note "<what changed>"' % (
        script_path, folder, number, status)


# Mirrors Tools/dashboard/agent_launch.py's MODELS/detect_agent. Duplicated, not imported: this
# module is "dependency-free" by design (rendered by session_lifecycle.py whether or not the
# dashboard tool exists), and the dashboard server does the real detection + spawning when it is
# running -- this copy only builds the text an engineer pastes by hand when it isn't. Keep the
# two in sync by hand if either changes.
AGENT_MODELS = {"claude": "haiku", "codex": None}


def detect_agent_for_copy(folder):
    """Best-effort (agent, model) for the bare-file clipboard fallback."""
    session = {}
    try:
        with open(os.path.join(folder, "session.json")) as handle:
            session = json.load(handle)
    except (OSError, ValueError):
        pass
    project = session.get("project_dir") or os.path.dirname(os.path.dirname(os.path.dirname(folder)))
    if os.path.isfile(os.path.join(project, "CLAUDE.md")):
        agent = "claude"
    elif os.path.isfile(os.path.join(project, "AGENTS.md")):
        agent = "codex"
    else:
        agent = session.get("agent") if session.get("agent") in AGENT_MODELS else "claude"
    return agent, AGENT_MODELS[agent]


def implement_copy_command(folder, item, mark):
    """Shell command copied to clipboard for one proposal when retro.html is opened as a bare
    file (no dashboard running to do real detection + terminal spawning)."""
    agent, model = detect_agent_for_copy(folder)
    prompt = ("Implement retro proposal #%d from this project's retro.md (session folder %s).\n\n"
              "File: %s\nChange: %s\nWhy: %s\n\nWhen finished, mark it applied:\n%s"
              % (item["n"], os.path.basename(folder), item["file"], item["change"], item["why"], mark))
    argv = ["codex", prompt] if agent == "codex" else ["claude", "--model", model, prompt]
    return " ".join(shlex.quote(part) for part in argv)


def proposal_cards(items, script_path, folder, retro_path=None):
    if not items:
        return "<p class=\"muted\">No proposals.</p>"
    pending = [item for item in items if item["status"] == "pending"]
    implement_all = ""
    if pending:
        marks = [mark_command(script_path, folder, item["n"], "applied", retro_path) for item in pending]
        all_copy = "\n".join(implement_copy_command(folder, item, mark) for item, mark in zip(pending, marks))
        implement_all = (
            '<div class="actions"><button type="button" class="implement-all" data-fallback="%s">'
            'Implement all (%d open)</button><span class="copied" aria-live="polite"></span></div>'
        ) % (html.escape(all_copy, quote=True), len(pending))
    cards = []
    for item in items:
        status = item["status"]
        command = mark_command(script_path, folder, item["n"], "applied", retro_path)
        actions = ""
        if status == "pending":
            fallback = implement_copy_command(folder, item, command)
            actions = (
                '<div class="actions"><button type="button" data-copy="%s">Copy “mark applied” command</button>'
                '<button type="button" class="implement" data-n="%d" data-fallback="%s">Implement</button>'
                '<span class="copied" aria-live="polite"></span></div>'
            ) % (html.escape(command, quote=True), item["n"], html.escape(fallback, quote=True))
        detail = ('<p class="detail"><span class="label">%s:</span> %s</p>' % (status.capitalize(), inline(item["detail"]))
                  if item["detail"] else "")
        cards.append(
            '<article class="card %(status)s" data-status="%(status)s">'
            '<header><span class="num">#%(n)d</span><span class="pill %(status)s">%(label)s</span>'
            '<span class="file">%(file)s</span></header>'
            '<p class="change">%(change)s</p>'
            '<p class="why"><span class="label">Why:</span> %(why)s</p>%(detail)s%(actions)s</article>' % {
                "status": status, "n": item["n"], "label": {"applied": "✓ applied", "skipped": "– skipped",
                                                            "pending": "○ open"}[status],
                "file": inline(item["file"]), "change": inline(item["change"]), "why": inline(item["why"]),
                "detail": detail, "actions": actions})
    return '<div class="proposals" data-folder="%s">%s%s</div>' % (
        html.escape(os.path.basename(folder), quote=True), implement_all, "\n".join(cards))


# Numbered turn records are also consumed by Session Analysis. Leave unfamiliar prose intact.
COST_ROW = re.compile(
    r"^\s*\d+\.\s+\*\*(T\d+),\s*([\d,]+) fresh / ([\d,]+) total, "
    r"([\d,]+) tool calls?:\*\*\s*(.*)$")
COUNT = r"(\d{1,3}(?:,\d{3})+|\d+)"


def cost_report(content):
    """Explain one retro snapshot without mixing it with later session telemetry."""
    lines = content.splitlines()
    turns, notes = {}, []
    for line in lines:
        match = COST_ROW.match(line)
        if not match:
            if re.match(r"^\s*\d+\.\s+\**T\d+", line):
                return blocks(content)
            notes.append(line)
            continue
        key, fresh, total, calls, reason = match.groups()
        if key in turns or not all(re.fullmatch(COUNT, n) for n in (fresh, total, calls)):
            return blocks(content)
        turns[key] = (int(total.replace(",", "")), int(fresh.replace(",", "")),
                      int(calls.replace(",", "")), reason)
    if not turns or re.search(r"\bestimated\b", content.split("**T", 1)[0], re.I):
        return blocks(content)
    header = next((line for line in notes if line.strip()), "").replace("**", "")
    headline = re.search(r"(?<![\d,.])" + COUNT + r" (?:total |reported )?tokens\b", header, re.I)
    count = re.search(r"\b(\d+) (?:completed |reported )?turns?\b", header, re.I)
    if not headline or any(fresh > total for total, fresh, _, _ in turns.values()):
        return blocks(content)
    ranked = sorted(turns, key=lambda key: (-turns[key][0], int(key[1:])))
    listed, fresh, calls = (sum(row[i] for row in turns.values()) for i in range(3))
    largest = turns[ranked[0]][0]
    lead = ", ".join(key for key in ranked if turns[key][0] == largest)
    output = []
    total = int(headline[1].replace(",", ""))
    gap = total - listed
    share = f" ({abs(gap) / total:.1%})" if total else ""
    partial = count and int(count[1]) > len(turns)
    if gap < 0:
        message = f"Listed turns exceed the reported total by {-gap:,} tokens. Check the records before comparing shares."
    elif gap and partial:
        message = f"Only {len(turns)} of {count[1]} turns are shown. {gap:,} tokens{share} fall outside this list."
    elif gap:
        message = f"The listed turns leave {gap:,} tokens{share} unexplained. The cause is unknown."
    else:
        message = "The listed tokens match the reported total."
    output.append(f'<p class="cost-lead"><strong>{total:,} tokens reported.</strong> {message}</p>')
    turn_values = ' + '.join(
        f'<a href="#cost-turn-{key.lower()}">{key}</a> ({turns[key][0]:,})' for key in ranked)
    proportion = (f'<p>{abs(gap):,} ÷ {total:,} × 100 = {abs(gap) / total:.1%} of reported tokens.</p>'
                  if gap and total else '')
    output.append('<details class="cost-evidence"><summary id="cost-calculation">Inspect cost calculation</summary>'
                  f'<p>Listed tokens: {turn_values} = {listed:,}.</p>'
                  f'<p>Reported minus listed: {total:,} − {listed:,} = {gap:,} tokens.</p>'
                  f'{proportion}</details>')
    judgments = [row[3].lower().replace("*", "") for row in turns.values()]
    if all(re.search(r"\.\s+necessary\.?$", reason.strip()) for reason in judgments):
        output.append("<p>The retrospective judged all listed work necessary.</p>")
    output.append(f'<h3>Where the tokens went</h3><p><strong>{lead} had the highest listed usage '
                  f'({largest:,} tokens).</strong> The listed turns used {listed:,} tokens, '
                  f'including {fresh:,} fresh tokens, and made {calls:,} tool calls.</p>')
    output.append('<p class="muted">Total includes cached reads. Fresh counts only uncached input and output.</p>')
    output.append('<div class="cost-scroll" tabindex="0" role="region" aria-label="Turn cost comparison"><table class="cost-table"><thead><tr><th scope="col">Turn and details</th><th scope="col">Total</th><th scope="col">Fresh</th><th scope="col">Tool uses</th><th scope="col">Comparison</th><th scope="col">Assessment</th></tr></thead><tbody>')
    for key in ranked:
        total, fresh, calls, reason = turns[key]
        width = total / largest * 100 if largest else 0
        plain = reason.lower().replace('*', '')
        if 'partly necessary' in plain:
            assessment, tone = 'Partly necessary', 'partial'
        elif re.search(r'\bavoidable\b', plain):
            assessment, tone = 'Avoidable', 'avoidable'
        elif re.search(r'\bnecessary\b', plain):
            assessment, tone = 'Necessary', 'necessary'
        else:
            assessment, tone = 'Unknown', 'unknown'
        output.append(f'<tr><th scope="row"><details><summary id="cost-turn-{key.lower()}">{key}</summary><p>{inline(reason)}</p>'
                      '<p>Individual tools and their token costs are unavailable in this retrospective.</p>'
                      '<p><a href="#cost-calculation">Back to cost calculation</a></p>'
                      f'</details></th><td>{total:,}</td><td>{fresh:,}</td><td>{calls:,}</td>'
                      f'<td><div class="bar" aria-hidden="true"><span style="width:{width:.3f}%"></span></div></td>'
                      f'<td><span class="cost-status {tone}">{assessment}</span></td></tr>')
    output.append('</tbody></table></div>')
    output.append('<h3>Reporting scope</h3>')
    output.append(blocks("\n".join(notes)))
    return "".join(output)


def render(retro_path, script_path, metrics_name="metrics.md", standalone=False):
    """Write retro.html, or a matching .html for a standalone path; returns its path."""
    with open(retro_path, errors="replace") as handle:
        text = handle.read()
    folder = os.path.dirname(os.path.abspath(retro_path))
    title, sections = split_sections(text)
    items = statuses(text)
    counts = {s: sum(1 for item in items if item["status"] == s) for s in STATUSES}
    resolved = counts["applied"] + counts["skipped"]
    percent = int(round(100.0 * resolved / len(items))) if items else 100

    # The tracked proposals go right after Outcome on the page; retro.md keeps its own order.
    proposed = [s for s in sections if s[0].lower() == "proposed changes"]
    others = [s for s in sections if s[0].lower() != "proposed changes"]
    split = 1 if others and others[0][0].lower() == "outcome" else 0
    remaining = sorted(others[split:], key=lambda item: item[0].lower() != "cost")
    ordered = others[:split] + proposed + remaining
    charts = token_charts(folder)
    if charts:
        cost = next((i for i, item in enumerate(ordered) if item[0].lower() == "cost"), len(ordered))
        ordered.insert(cost + 1, ("Token charts", None))
    nav, body = [], []
    has_details = False
    for index, (heading, content) in enumerate(ordered):
        anchor = "s%d" % index
        if heading.lower() == "applied":
            continue   # shown as the badges on each proposal
        nav.append('<a href="#%s">%s</a>' % (anchor, html.escape(heading)))
        if heading.lower() == "proposed changes":
            inner = proposal_cards(items, script_path, folder, os.path.abspath(retro_path) if standalone else None)
        elif heading.lower() == "cost":
            inner = cost_report(content)
        elif content is None:
            inner = charts
        else:
            inner = blocks(content) or "<p class=\"muted\">none</p>"
        if heading.lower() in ("token charts", "evidence", "references", "raw logs"):
            has_details = True
            body.append('<details class="report-detail" id="%s"><summary>%s</summary><div class="detail-body">%s'
                        '<p class="back-overview"><a href="#report-overview">Back to overview</a></p></div></details>'
                        % (anchor, inline(heading), inner))
        else:
            body.append('<section id="%s"><h2>%s</h2>%s</section>' % (anchor, inline(heading), inner))

    metrics_link = ('<a href="%s">metrics.md</a>' % html.escape(metrics_name)
                    if os.path.isfile(os.path.join(folder, metrics_name)) else "· Metrics evidence unavailable")
    page = TEMPLATE
    for key, value in {
        "{{TITLE}}": html.escape(title or "Retrospective"),
        "{{HEADING}}": inline(title or "Retrospective"),
        "{{FOLDER}}": html.escape(os.path.basename(folder)),
        "{{METRICS}}": metrics_link,
        "{{PERCENT}}": str(percent),
        "{{SUMMARY}}": ("%d of %d proposals resolved · %d applied · %d skipped · %d open"
                        % (resolved, len(items), counts["applied"], counts["skipped"], counts["pending"])
                        if items else "No proposals"),
        "{{CONTROLS}}": CONTROLS if has_details else "",
        "{{NAV}}": "".join(nav),
        "{{BODY}}": "\n".join(body),
        "{{STATE}}": json.dumps({"open": counts["pending"]}),
    }.items():
        page = page.replace(key, value)
    out_path = os.path.splitext(os.path.abspath(retro_path))[0] + ".html" if standalone else os.path.join(folder, "retro.html")
    with open(out_path, "w") as handle:
        handle.write(page)
    return out_path


CONTROLS = '<p class="report-controls"><button type="button" id="expand-all">Expand all</button> <button type="button" id="collapse-all">Collapse all</button></p>'

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<style>
:root{--bg:#f7f7f5;--panel:#fff;--text:#1d1d1f;--muted:#6b6b70;--line:#e3e3e0;--code:#f0f0ec;
  --ok:#1f7a4d;--ok-bg:#e3f4ea;--skip:#77767b;--skip-bg:#ececea;--open:#a35a00;--open-bg:#fdf0dc;--accent:#2f5bd3;
  --s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s4:#eda100;--s5:#e87ba4;--neutral:#a3a29b;--neutral-2:#d6d5ce;--neutral-3:#bcbbb3}
:root:not([data-theme="light"]){color-scheme:dark;--bg:#151517;--panel:#1e1e21;--text:#ececef;--muted:#9a9aa1;--line:#2e2e33;--code:#2a2a2f;
  --ok:#5fd394;--ok-bg:#183424;--skip:#a3a3aa;--skip-bg:#2a2a2e;--open:#f0b25a;--open-bg:#3a2a12;--accent:#8aa8ff;
  --s1:#3987e5;--s2:#d95926;--s3:#199e70;--s4:#c98500;--s5:#d55181;--neutral:#6e6d68;--neutral-2:#3e3e3b;--neutral-3:#56554f}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;overflow-wrap:anywhere}
main{max-width:980px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.15rem;margin:0 0 12px}h3,h4{font-size:1rem;margin:16px 0 8px}
a{color:var(--accent)}
.meta{color:var(--muted);font-size:.85rem;margin-bottom:16px}
.progress{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:16px}
.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:8px}
.bar span{display:block;height:100%;background:var(--ok)}
nav{display:flex;flex-wrap:wrap;gap:6px 14px;margin-bottom:20px;font-size:.9rem}
section{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:16px}
.cost-lead{border-left:4px solid var(--accent);padding-left:12px}
.cost-evidence{margin-block:12px}.cost-evidence summary{cursor:pointer;font-weight:650}
.cost-evidence summary:focus-visible,.cost-table summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.cost-scroll{overflow-x:auto}.cost-table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
.cost-table th,.cost-table td{text-align:left;vertical-align:top;padding:9px;border-bottom:1px solid var(--line);white-space:nowrap;overflow-wrap:normal}
.cost-table td:nth-child(5){min-width:100px;width:25%}.cost-table summary{cursor:pointer}
.cost-table details p{width:180px;white-space:normal;overflow-wrap:anywhere;font-weight:normal}
.cost-status{display:inline-block;border-radius:4px;padding:2px 6px;white-space:nowrap}
.cost-status.necessary{background:var(--ok-bg);color:var(--ok)}.cost-status.partial{background:var(--open-bg);color:var(--open)}
.cost-status.avoidable{background:#f8dddd;color:#8b1717}.cost-status.unknown{background:var(--skip-bg);color:var(--skip)}
.cost-turn{margin:16px 0;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.cost-turn .bar span{background:var(--accent)}
.cost-turn p{margin:6px 0}
details.report-detail{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin-bottom:12px}
details.report-detail summary{cursor:pointer;font-weight:650}details.report-detail[open] summary{margin-bottom:12px}
details.report-detail summary:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:3px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.9rem}
th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:600}
code{background:var(--code);padding:1px 4px;border-radius:4px;font-size:.85em;word-break:break-word}
pre{background:var(--code);padding:10px;border-radius:6px;overflow-x:auto}pre code{padding:0}
ul,ol{padding-left:22px}li{margin:4px 0}
.muted{color:var(--muted)}
.toolbar{display:flex;justify-content:flex-end;margin:-4px 0 10px;font-size:.85rem;color:var(--muted)}
.card{border:1px solid var(--line);border-left:4px solid var(--open);border-radius:8px;padding:12px 14px;margin-bottom:10px}
.card.applied{border-left-color:var(--ok)}.card.skipped{border-left-color:var(--skip)}
.card.applied .change,.card.skipped .change{color:var(--muted)}
.card header{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:6px}
.num{font-weight:700}
.file{font-size:.85rem;color:var(--muted);word-break:break-word}
.pill{font-size:.75rem;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap}
.pill.applied{background:var(--ok-bg);color:var(--ok)}.pill.skipped{background:var(--skip-bg);color:var(--skip)}
.pill.pending{background:var(--open-bg);color:var(--open)}
.card p{margin:4px 0}.label{font-weight:600}.why,.detail{font-size:.9rem}
.actions{margin-top:8px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
button{font:inherit;font-size:.8rem;padding:4px 10px;border-radius:6px;border:1px solid var(--line);
  background:var(--bg);color:var(--text);cursor:pointer}
button:hover{border-color:var(--accent)}
.copied{font-size:.8rem;color:var(--ok)}
.small{font-size:.8rem}
.tiles{display:flex;flex-wrap:wrap;gap:10px;margin:4px 0 12px}
.tile{border:1px solid var(--line);border-radius:8px;padding:8px 12px;min-width:140px;display:flex;flex-direction:column}
.tval{font-size:1.35rem;font-weight:700}.tlab{font-size:.8rem;color:var(--muted)}
.bars{display:flex;flex-direction:column;gap:6px;margin-bottom:8px}
.brow{display:grid;grid-template-columns:minmax(110px,190px) 1fr minmax(70px,auto);align-items:center;gap:8px;
  font-size:.85rem;padding:2px 0}
.blabel{color:var(--muted)}.bvalue{font-variant-numeric:tabular-nums;white-space:nowrap}
.btrack{height:14px;border-bottom:1px solid var(--line)}
.bfill{display:block;height:14px;border-radius:0 4px 4px 0}
.brow:hover .bfill,.seg:hover{filter:brightness(1.12)}
.stack{display:flex;gap:2px;height:22px;margin:4px 0 10px;border-radius:4px;overflow:hidden}
.seg{display:block;min-width:2px}
.legend td,.legend th{padding:4px 8px}.legend .num{text-align:right;font-variant-numeric:tabular-nums}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:baseline}
#tip{position:fixed;pointer-events:none;background:var(--text);color:var(--bg);font-size:.8rem;padding:4px 8px;
  border-radius:6px;max-width:320px;display:none;z-index:9}
@media (max-width:560px){.brow{grid-template-columns:1fr auto}.btrack{grid-column:1/-1;grid-row:2}}
body.hide-resolved .card.applied,body.hide-resolved .card.skipped{display:none}
@media print{
  :root:not([data-theme="light"]){color-scheme:light;--bg:#fff;--panel:#fff;--text:#000;--muted:#333;--line:#777;--code:#eee;--accent:#000}
  .cost-evidence::details-content,.cost-table details::details-content{content-visibility:visible}
  .cost-scroll{overflow:visible}.cost-table th,.cost-table td{white-space:normal;overflow-wrap:anywhere}
  .cost-table details p{width:auto}
  .cost-status,.cost-evidence a,.cost-table a{color:#000!important;background:transparent!important}
  .cost-table .bar{display:none}
}
</style>
</head>
<body>
<main>
<h1 id="report-overview" tabindex="-1">{{HEADING}}</h1>
<div class="meta">{{FOLDER}} {{METRICS}}</div>
<div class="progress"><strong>{{SUMMARY}}</strong><div class="bar"><span style="width:{{PERCENT}}%"></span></div></div>
{{CONTROLS}}
<nav>{{NAV}}</nav>
{{BODY}}
<p class="muted">Rendered from retro.md. Mark a proposal with
<code>session_lifecycle.py retro --mark &lt;n&gt; --status applied|skipped|pending</code>; the page re-renders.</p>
</main>
<script>
(function(){
  var state={{STATE}};
  var openEvidenceTarget=function(){
    if(!location.hash)return;
    var target=document.getElementById(location.hash.slice(1));
    if(target&&target.matches("details.report-detail"))target.open=true;
  };
  window.addEventListener("hashchange",openEvidenceTarget);openEvidenceTarget();
  document.querySelector("nav").addEventListener("click",function(event){
    var link=event.target.closest("a");
    if(link&&link.hash===location.hash)openEvidenceTarget();
  });
  document.getElementById("expand-all")?.addEventListener("click",function(){
    document.querySelectorAll("details.report-detail").forEach(function(item){item.open=true;});
  });
  document.getElementById("collapse-all")?.addEventListener("click",function(){
    document.querySelectorAll("details.report-detail").forEach(function(item){item.open=false;});
  });
  var section=document.querySelector(".card")&&document.querySelector(".card").parentNode;
  if(section){
    var bar=document.createElement("div");bar.className="toolbar";
    var label=document.createElement("label");var box=document.createElement("input");box.type="checkbox";
    label.appendChild(box);label.appendChild(document.createTextNode(" Show open only ("+state.open+")"));
    bar.appendChild(label);section.insertBefore(bar,section.querySelector(".card"));
    try{box.checked=localStorage.getItem("retro-hide-resolved")==="1";}catch(e){}
    var apply=function(){document.body.classList.toggle("hide-resolved",box.checked);
      try{localStorage.setItem("retro-hide-resolved",box.checked?"1":"0");}catch(e){}};
    box.addEventListener("change",apply);apply();
  }
  var tip=document.createElement("div");tip.id="tip";document.body.appendChild(tip);
  document.querySelectorAll("[data-tip]").forEach(function(el){
    el.addEventListener("mousemove",function(e){tip.textContent=el.getAttribute("data-tip");tip.style.display="block";
      tip.style.left=Math.min(e.clientX+12,window.innerWidth-330)+"px";tip.style.top=(e.clientY+14)+"px";});
    el.addEventListener("mouseleave",function(){tip.style.display="none";});
  });
  document.querySelectorAll("button[data-copy]").forEach(function(button){
    button.addEventListener("click",function(){
      var text=button.getAttribute("data-copy"),note=button.parentNode.querySelector(".copied");
      var done=function(ok){note.textContent=ok?"Copied — run it, or ask Claude to":"Copy failed: "+text;};
      if(navigator.clipboard){navigator.clipboard.writeText(text).then(function(){done(true);},function(){done(false);});}
      else{done(false);}
    });
  });
  var implementRequest=function(button,folder,n){
    var note=button.parentNode.querySelector(".copied");
    if(location.protocol==="file:"){
      var fallback=button.getAttribute("data-fallback");
      var done=function(ok){note.textContent=ok?"Copied — dashboard isn't running; paste into a terminal":"Copy failed";};
      if(navigator.clipboard){navigator.clipboard.writeText(fallback).then(function(){done(true);},function(){done(false);});}
      else{done(false);}
      return;
    }
    note.textContent="Starting…";
    fetch("/api/implement",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({folder:folder,n:n})})
      .then(function(r){return r.json().then(function(data){return {ok:r.ok,data:data};});})
      .then(function(result){
        if(!result.ok){note.textContent="Failed: "+(result.data.error||"unknown error");return;}
        var results=result.data.results||[],failed=results.filter(function(r){return r.error;});
        if(n==="all"){
          note.textContent=failed.length
            ? (results.length-failed.length)+"/"+results.length+" opened, "+failed.length+" failed"
            : "Opened "+results.length+" terminal"+(results.length===1?"":"s")+".";
        }else{
          note.textContent=(results[0]&&results[0].error)?"Failed: "+results[0].error:"Opened a new terminal.";
        }
      })
      .catch(function(){note.textContent="Dashboard not reachable at this origin.";});
  };
  document.querySelectorAll("button.implement").forEach(function(button){
    button.addEventListener("click",function(){
      var folder=button.closest(".proposals").getAttribute("data-folder");
      implementRequest(button,folder,parseInt(button.getAttribute("data-n"),10));
    });
  });
  document.querySelectorAll("button.implement-all").forEach(function(button){
    button.addEventListener("click",function(){
      var folder=button.closest(".proposals").getAttribute("data-folder");
      implementRequest(button,folder,"all");
    });
  });
})();
</script>
</body>
</html>
"""
