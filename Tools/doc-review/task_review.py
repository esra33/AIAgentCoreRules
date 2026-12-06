"""Task plan artifacts and the displayed state of implementation batches."""
import re

PHASE = "3_implementation"
BATCH_HEADING = re.compile(r"^### Batch (\d+)\b")


def plan_path(directory, value):
    if not isinstance(value, str):
        return None
    path = (directory / value).resolve()
    if path.is_relative_to(directory.resolve()) and path.suffix == ".md" and path.is_file():
        return path
    return None


def cells(line):
    return [cell.strip().replace(r"\|", "|")
            for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def file_rows(lines):
    rows = []
    width = 0
    for line in lines:
        if not line.lstrip().startswith("|"):
            width = 0
            continue
        fields = cells(line)
        if not width:
            if fields[0].lower() in {"id#", "type/file", "file/type name"}:
                width = len(fields)
            continue
        if len(fields) != width or all(re.fullmatch(r":?-+:?", cell) for cell in fields):
            continue
        if width == 4:
            fields.insert(0, str(len(rows) + 1))
        if len(fields) == 5:
            rows.append(fields)
    return rows


def use_cases_for_task(tdd_text, task_id):
    cases = []
    columns = []
    for line in tdd_text.splitlines():
        if not line.lstrip().startswith("|"):
            columns = []
            continue
        fields = cells(line)
        headers = [field.lower() for field in fields]
        if "task" in headers:
            columns = headers
            continue
        for label in ("related use case", "use cases"):
            if "task" in columns and label in columns and len(fields) == len(columns):
                if fields[columns.index("task")].strip("`") in {task_id, task_id.removeprefix("T")}:
                    value = fields[columns.index(label)]
                    if value and value not in cases:
                        cases.append(value)
                break
    return cases


def read_plan(path, tdd_text, task_id):
    lines = path.read_text(encoding="utf-8").splitlines() if path else []
    sections = {0: []}
    use_cases = None
    section = 0
    for line in lines:
        heading = BATCH_HEADING.match(line)
        if heading:
            section = int(heading[1])
            sections[section] = []
        elif line.startswith("Use cases:"):
            use_cases = [case.strip() for case in line.partition(":")[2].split(",") if case.strip()]
        else:
            sections[section].append(line)
    rows = file_rows(sections[0])
    batches = {number: file_rows(body) for number, body in sections.items() if number}
    return {"use_cases": use_cases if use_cases is not None else use_cases_for_task(tdd_text, task_id),
            "files": rows, "batch_files": batches}


def current_pr_state(pr, number):
    if pr.get("error") or pr.get("number") != number:
        return "unavailable"
    if pr.get("state") == "MERGED":
        return "merged"
    if pr.get("state") == "CLOSED":
        return "closed"
    if pr.get("state") == "OPEN":
        return "approved" if pr.get("review_decision") == "APPROVED" else "in_review"
    return "unavailable"


def batch_steps(batch, task, plan, pr, actions_allowed):
    titles = batch.get("plan", [])
    if not isinstance(titles, list):
        return []
    merged = min(batch.get("merged", 0), len(titles))
    number = batch.get("open_pr")
    pr_status = current_pr_state(pr, number) if number else None
    steps = []
    for index, title in enumerate(titles):
        files = plan["batch_files"].get(index + 1, plan["files"] if len(titles) == 1 else [])
        step = {"number": index + 1, "title": title, "files": files, "status": "queued"}
        if index < merged:
            step["status"] = "merged"
        elif index == merged and number:
            step.update(status=pr_status, pr=number, url=pr.get("url", ""))
            if actions_allowed and pr_status == "in_review":
                step["action"] = "iterate"
        elif index == merged + (pr_status == "merged"):
            running = task.get("implementation_active", False)
            step["status"] = "running" if running else "ready"
            if actions_allowed and not running:
                step["action"] = "implement"
        steps.append(step)
    return steps


def can_launch(state, task):
    return (state["current_phase"] == PHASE and state["status"] == "in_progress"
            and task.get("status") not in {"done", "skipped"})
