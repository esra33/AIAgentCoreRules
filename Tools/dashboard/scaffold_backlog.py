#!/usr/bin/env python3
"""Scaffold a standalone copy of this repo's Backlog/*.md mechanism into another project.

Copies backlog_core.py verbatim (stdlib-only -- no import back into this repo once copied),
plus a same-origin route-validation recipe and the Add-item field template, into a
caller-supplied target directory. Refuses rather than overwriting when the target already has
one of these files, so a second run can't clobber a project's own customizations.

Still owed by hand after running this: the project's own list/detail panel or tab, and the
GET/POST routes that call backlog_core's functions (wiring the route-validation recipe into
them) -- this scaffolds the data/validation layer, not a per-project UI (see Backlog/0039).

    python3 Tools/dashboard/scaffold_backlog.py /path/to/target/project/backlog_mechanism
"""
import argparse
import shutil
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
CORE_SOURCE = THIS_DIR / 'backlog_core.py'

SAME_ORIGIN_CHECK = '''"""Same-origin route-validation recipe for a backlog write route.

Copy this into your server and adapt the dispatch shape to match -- every project's HTTP
handler is different (plain http.server, ThreadingHTTPServer, a framework's request object),
so this is a recipe to adapt, not a module to import. Mirrors the check this repo's own
Tools/dashboard/dashboard_server.py uses on its backlog routes (_handle_create_backlog_item
et al.): reject unless the request's Host/Origin/Content-Type all match what the page itself
would send, so a backlog write (especially a destructive one, like remove) can't be triggered
from another origin.
"""


def is_same_origin_json_request(headers, expected_host, content_type="application/json"):
    """headers: a mapping with .get(...), e.g. an http.server BaseHTTPRequestHandler's
    self.headers. expected_host: "127.0.0.1:<port>" for the server's own bound address.
    Returns False (reject with 403) unless Host, Origin, and Content-Type all match."""
    return (
        headers.get("Host") == expected_host
        and headers.get("Origin") == f"http://{expected_host}"
        and headers.get("Content-Type", "").split(";")[0].strip() == content_type
    )
'''

ADD_FIELDS_TEMPLATE = '''"""The Add-item field set, mirroring this repo's own ADD_DIALOG (Tools/dashboard/backlog_view.py)
-- build your own project's "new backlog item" form from these fields and option sets, then
POST them to a route that calls backlog_core.create_item(repo_root, title, description,
priority, effort, lane)."""

ADD_ITEM_FIELDS = (
    {"name": "title", "label": "Title", "type": "text", "required": True, "maxlength": 120},
    {"name": "description", "label": "Description", "type": "textarea", "required": True, "maxlength": 4000},
    {"name": "priority", "label": "Priority", "type": "select", "options": ["High", "Medium", "Low"], "default": "Medium"},
    {"name": "effort", "label": "Effort", "type": "select", "options": ["Small", "Medium", "Large"], "default": "Medium"},
    {"name": "lane", "label": "Lane", "type": "select",
     "options": ["small_task", "large_task", "bug_fix", "investigation", "feature", "other"],
     "default": "small_task"},
)
'''

SCAFFOLDED_FILES = {
    'backlog_core.py': None,  # copied verbatim from CORE_SOURCE, see scaffold()
    'same_origin_check.py': SAME_ORIGIN_CHECK,
    'backlog_add_fields.py': ADD_FIELDS_TEMPLATE,
}

CHECKLIST = """
Still owed by hand in your project:
  - A Backlog list/detail panel or tab in your own UI (shape varies per project -- a
    single-page master-detail, a toggle panel, a sub-page/iframe, whatever fits).
  - GET/POST routes that call backlog_core's read_item/create_item/disregard_item/remove_item,
    using same_origin_check.py as your starting point for validating writes.
  - An "Add item" form built from backlog_add_fields.py's ADD_ITEM_FIELDS.
  - A Backlog/ directory in your project (backlog_core.py expects repo_root / 'Backlog').
"""


def scaffold(target):
    """Writes SCAFFOLDED_FILES into target (created if missing). Raises FileExistsError naming
    every file that already exists there, writing nothing, if any collide."""
    target = Path(target)
    collisions = [name for name in SCAFFOLDED_FILES if (target / name).is_file()]
    if collisions:
        raise FileExistsError(
            f"Refusing to overwrite existing file(s) in {target}: {', '.join(sorted(collisions))}")
    target.mkdir(parents=True, exist_ok=True)
    written = []
    for name, content in SCAFFOLDED_FILES.items():
        destination = target / name
        if name == 'backlog_core.py':
            shutil.copyfile(CORE_SOURCE, destination)
        else:
            destination.write_text(content, encoding='utf-8')
        written.append(destination)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('target', help="Directory to scaffold the backlog mechanism into.")
    args = parser.parse_args(argv)
    try:
        written = scaffold(args.target)
    except FileExistsError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"Scaffolded into {Path(args.target).resolve()}:")
    for path in written:
        print(f"  {path.name}")
    print(CHECKLIST)
    return 0


if __name__ == '__main__':
    sys.exit(main())
