"""Per-user launch preferences shared by the dashboard and feature review server."""
import json
import os
import re
import tempfile
from pathlib import Path

DEFAULT = {
    "agent_source": "auto",
    "default_model": None,
    "smallest_model": None,
    "frontier_model": None,
}
MODEL_CHOICES = {"claude": ["haiku", "sonnet", "opus"], "codex": ["gpt-6-luna", "gpt-6.2-sol", "gpt-6.3-astra"]}
MODEL_FIELDS = ("default_model", "smallest_model", "frontier_model")

# The most advanced preset per agent (the last, priciest entry in MODEL_CHOICES) -- what an unset
# frontier_model means: use the best available, not "no preference". Display-only: nothing
# resolves a launch against this yet (that's session-launch wiring, out of scope here).
MOST_ADVANCED_MODEL = {agent: choices[-1] for agent, choices in MODEL_CHOICES.items() if choices}


def config_path():
    override = os.environ.get("DASHBOARD_CONFIG_DIR")
    return (Path(override) if override else Path.home() / ".dashboard_config") / "config.json"


def validate(data):
    if not isinstance(data, dict) or data.keys() != DEFAULT.keys():
        raise ValueError("Expected agent_source, default_model, smallest_model, and frontier_model.")
    agent = data["agent_source"]
    if agent not in ("auto", *MODEL_CHOICES):
        raise ValueError("Choose Auto, Claude Code, or Codex.")
    result = {"agent_source": agent}
    for field in MODEL_FIELDS:
        model = data[field]
        if model is not None and (
            agent == "auto" or not isinstance(model, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model)
        ):
            raise ValueError("Choose an explicit agent and enter a valid model ID.")
        result[field] = None if agent == "codex" and model == "luna" else model
    return result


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
