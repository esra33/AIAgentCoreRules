"""Per-user launch preferences shared by the dashboard and feature review server."""
import json
import os
import re
import tempfile
from pathlib import Path

DEFAULT = {"agent_source": "auto", "default_model": None}
MODEL_CHOICES = {"claude": ["haiku", "sonnet", "opus"], "codex": []}


def config_path():
    override = os.environ.get("DASHBOARD_CONFIG_DIR")
    return (Path(override) if override else Path.home() / ".dashboard_config") / "config.json"


def validate(data):
    if not isinstance(data, dict) or data.keys() != DEFAULT.keys():
        raise ValueError("Expected agent_source and default_model.")
    agent, model = data["agent_source"], data["default_model"]
    if agent not in ("auto", *MODEL_CHOICES):
        raise ValueError("Choose Auto, Claude Code, or Codex.")
    if model is not None and (
        agent == "auto" or not isinstance(model, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model)
    ):
        raise ValueError("Choose an explicit agent and enter a valid model ID.")
    if agent == "codex" and model == "luna":
        model = None
    return {"agent_source": agent, "default_model": model}


def read():
    try:
        return validate(json.loads(config_path().read_text(encoding="utf-8")))
    except FileNotFoundError:
        return DEFAULT.copy()


def save(data):
    data = validate(data)
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".config-", delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(data, stream, indent=2)
            stream.write("\n")
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return data
