#!/usr/bin/env python3
"""Single-instance dashboard process management. A second 'start' refuses and points at the
running instance instead of reusing or restarting it silently."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
# Override for tests only, so they never write into this checkout's real session/runtime data.
RUNTIME_DIR = Path(os.environ['DASHBOARD_RUNTIME_DIR']) if os.environ.get('DASHBOARD_RUNTIME_DIR') \
    else REPO_ROOT / 'GitIgnoreReports' / 'Dashboard'
# Python never reloads modules, so a long-running server keeps serving the code it started with.
TOOL_DIRS = (Path(__file__).parent,)


def server_identity(url):
    try:
        with urlopen(url + 'api/health', timeout=1) as response:
            identity = json.load(response)
        return identity if isinstance(identity, dict) else {}
    except (OSError, ValueError):
        return {}


def healthy(state):
    if not state.get('url'):
        return False
    identity = server_identity(state['url'])
    return identity.get('pid') == state.get('pid') and identity.get('repo_root') == str(REPO_ROOT)


def running_url(runtime_dir=None):
    """URL of the currently-running dashboard for this checkout, or None if not running."""
    runtime = runtime_dir or RUNTIME_DIR
    try:
        state = json.loads((runtime / 'server.json').read_text())
    except (OSError, ValueError):
        return None
    return state['url'] if healthy(state) else None


def tool_code_mtime(tool_dirs=None):
    return max((path.stat().st_mtime for directory in (tool_dirs or TOOL_DIRS) for path in directory.glob('*.py')), default=0.0)


def stale(state, state_path, tool_dirs=None):
    # Servers started before 'started' was recorded fall back to when server.json was written.
    try:
        started = state.get('started') or state_path.stat().st_mtime
    except OSError:
        return False
    return tool_code_mtime(tool_dirs) > started


def stop(state, state_path=None):
    os.kill(state['pid'], signal.SIGTERM)
    for _ in range(40):
        if not healthy(state):
            break
        time.sleep(.1)
    else:
        raise RuntimeError('Dashboard did not stop; runtime metadata retained')
    if state_path is not None:
        state_path.unlink(missing_ok=True)


def control(action, runtime_dir=None):
    runtime = runtime_dir or RUNTIME_DIR
    os.umask(0o077)
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / '.gitignore').write_text('*\n')
    with (runtime / 'launcher.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = runtime / 'server.json'
        try:
            state = json.loads(state_path.read_text())
        except (OSError, ValueError):
            state = {}
        running = healthy(state)
        if action == 'status':
            print('Running: ' + state['url'] if running else 'Stopped')
            return
        if action == 'stop':
            if running:
                stop(state, state_path)
            print('Stopped' if running else 'No managed dashboard running')
            return
        # action == 'start'
        if running and not stale(state, state_path):
            raise RuntimeError(f"Dashboard already running at {state['url']} (pid {state['pid']})")
        if running:
            stop(state, state_path)
            print('Previous instance stopped (tool code changed); starting fresh.', file=sys.stderr)
        log_path = runtime / 'server.log'
        started = time.time()
        with log_path.open('w') as log:
            process = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name('dashboard_server.py'))],
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(60):
            lines = log_path.read_text().splitlines()
            if lines and lines[0].startswith('http://127.0.0.1:'):
                state = {'pid': process.pid, 'url': lines[0], 'started': started}
                if healthy(state):
                    temporary = state_path.with_suffix('.tmp')
                    temporary.write_text(json.dumps(state))
                    temporary.replace(state_path)
                    print(state['url'])
                    return
            if process.poll() is not None:
                break
            time.sleep(.1)
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
        raise RuntimeError('Dashboard startup failed; see ' + str(log_path))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('start', 'stop', 'status'))
    args = parser.parse_args(argv)
    try:
        control(args.action)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
