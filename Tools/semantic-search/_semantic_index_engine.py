#!/usr/bin/env python3
"""
Shared chunking, hashing, Ollama embedding and index I/O for index_build.py and
_lookup_engine.py.

Scope: meaning-based fallback for when an exact codeindex.py/usages.py/grep query for a
concept (not a known symbol name) comes up empty. See Rules/CoreTags.md's [TRIM] tag and
Documentation/22_SemanticSearch.md.

Index file shape (index_format "aiagentcorerules-semantic-index-v1"):
  {
    "index_format": "aiagentcorerules-semantic-index-v1",
    "model": "<ollama embedding model>",
    "base_url": "<ollama base url>",
    "chunk_chars": 1200,
    "supported_suffixes": [".md", ".py", ".sh"],
    "source_files": ["<resolved path>", ...],
    "source_manifest": [{"source_path", "content_sha256", "chunk_count"}, ...],
    "chunks": [{"source_path", "chunk_id", "text", "embedding"}, ...],
  }
"""

import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "setup"))
import project_root  # noqa: E402  shared with install.py / session_lifecycle.py

INDEX_FORMAT = "aiagentcorerules-semantic-index-v1"

# .md/.txt chunk by paragraph (prose); everything else chunks by line groups (code/config).
PARAGRAPH_SUFFIXES = {".md", ".txt"}
DEFAULT_SUFFIXES = {".md", ".py", ".sh"}
DEFAULT_EXCLUDE_DIRS = (
    ".git", "__pycache__", "node_modules",
    "GitIgnoreReports", "GitIgnoreExternals", "GitIgnoredExternals", "GitIgnoreAssets",
)


class EngineError(RuntimeError):
    """A user-facing failure: the caller prints str(error) to stderr and exits 1."""


def default_output_path():
    """<project root>/GitIgnoreReports/SemanticSearch/index.json — the project root found the
    same way install.py and session_lifecycle.py find it (git, never the shell's raw cwd), so a
    symlinked layer checkout and a worktree both resolve to the right host project."""
    root = project_root.find_project_root(project_root.logical_cwd()) or os.getcwd()
    return Path(root) / "GitIgnoreReports" / "SemanticSearch" / "index.json"


def chunk_mode_for_suffix(suffix):
    return "paragraph" if suffix.lower() in PARAGRAPH_SUFFIXES else "lines"


def normalize_text(text):
    return text.replace("\r\n", "\n").strip()


def chunk_text_paragraph(text, chunk_size):
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    chunks = []
    for paragraph in paragraphs:
        if len(paragraph) <= chunk_size:
            chunks.append(paragraph)
            continue
        start = 0
        while start < len(paragraph):
            end = min(len(paragraph), start + chunk_size)
            chunks.append(paragraph[start:end].strip())
            start = end
    return [chunk for chunk in chunks if chunk]


def chunk_text_lines(text, chunk_size):
    lines = [line.rstrip() for line in text.split("\n")]
    if not any(line.strip() for line in lines):
        return []
    chunks = []
    current_lines = []
    current_len = 0

    def flush():
        if current_lines:
            chunk = "\n".join(current_lines).strip()
            if chunk:
                chunks.append(chunk)

    for line in lines:
        stripped = line.strip()
        line_len = len(line)
        if not stripped and not current_lines:
            continue
        if line_len > chunk_size:
            flush()
            current_lines.clear()
            current_len = 0
            start = 0
            while start < len(line):
                end = min(len(line), start + chunk_size)
                chunk = line[start:end].strip()
                if chunk:
                    chunks.append(chunk)
                start = end
            continue
        additional_len = line_len if not current_lines else line_len + 1
        if current_lines and current_len + additional_len > chunk_size:
            flush()
            current_lines.clear()
            current_len = 0
        current_lines.append(line)
        current_len = line_len if current_len == 0 else current_len + additional_len
    flush()
    return chunks


def chunk_text(text, chunk_size, suffix):
    mode = chunk_mode_for_suffix(suffix)
    if mode == "paragraph":
        return chunk_text_paragraph(text, chunk_size)
    return chunk_text_lines(text, chunk_size)


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_exclude_dirs(exclude_dirs):
    normalized = []
    for exclude_dir in exclude_dirs:
        value = exclude_dir.strip().replace("\\", "/").strip("/")
        if value:
            normalized.append(value)
    return normalized


def should_exclude_dir(path, exclude_dirs):
    if not exclude_dirs:
        return False
    path_posix = path.as_posix().rstrip("/")
    path_name = path.name
    for exclude_dir in exclude_dirs:
        if "/" in exclude_dir:
            if path_posix.endswith(exclude_dir):
                return True
            continue
        if path_name == exclude_dir:
            return True
    return False


def collect_allowed_suffixes(clear_default_suffixes, include_suffixes):
    allowed = set() if clear_default_suffixes else set(DEFAULT_SUFFIXES)
    for suffix in include_suffixes:
        normalized = suffix.strip().lower()
        if not normalized:
            continue
        if not normalized.startswith("."):
            normalized = f".{normalized}"
        allowed.add(normalized)
    return allowed


def collect_files(paths, allowed_suffixes, exclude_dirs, max_files):
    exclude_dirs = list(DEFAULT_EXCLUDE_DIRS) + normalize_exclude_dirs(exclude_dirs)
    collected = []
    for path in paths:
        if not path.exists():
            raise EngineError(f"source path not found: {path}")
        if path.is_file():
            if path.suffix.lower() in allowed_suffixes:
                collected.append(path.resolve())
            continue
        for root, dirnames, filenames in os.walk(path):
            root_path = Path(root)
            dirnames[:] = sorted(
                dirname for dirname in dirnames
                if not should_exclude_dir(root_path / dirname, exclude_dirs)
            )
            for filename in sorted(filenames):
                child = root_path / filename
                if child.suffix.lower() in allowed_suffixes:
                    collected.append(child.resolve())
    deduped = []
    seen = set()
    for path in collected:
        key = path.as_posix()
        if key not in seen:
            seen.add(key)
            deduped.append(path)
    if len(deduped) > max_files:
        raise EngineError(f"expanded source file count exceeds --max-files bound ({len(deduped)} > {max_files})")
    if not deduped:
        raise EngineError("no supported source files found")
    return deduped


def embed_texts(base_url, model, texts, timeout=180):
    """POST to Ollama's /api/embed. Raises EngineError on any failure or malformed response —
    never returns a partial or guessed embedding."""
    body = {"model": model, "input": texts}
    request = urllib.request.Request(
        f"{base_url}/api/embed",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        raise EngineError(f"ollama embed request failed: {error}") from error

    embeddings = payload.get("embeddings")
    if not isinstance(embeddings, list):
        raise EngineError("ollama embed response missing `embeddings` array")
    normalized = []
    for index, embedding in enumerate(embeddings):
        if not isinstance(embedding, list) or not embedding:
            raise EngineError(f"embedding #{index} is not a non-empty numeric array")
        vector = []
        for value in embedding:
            if not isinstance(value, (int, float)):
                raise EngineError(f"embedding #{index} contains a non-numeric value")
            vector.append(float(value))
        normalized.append(vector)
    if len(normalized) != len(texts):
        raise EngineError(f"embedding count mismatch: expected {len(texts)} got {len(normalized)}")
    return normalized


def load_existing_index(output_file, incremental, model, chunk_chars, allowed_suffixes):
    if not incremental or not output_file.exists():
        return None
    try:
        payload = json.loads(output_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise EngineError(f"existing index file is invalid JSON: {error}") from error
    if not isinstance(payload, dict):
        raise EngineError("existing index file must contain a JSON object")
    if payload.get("index_format") != INDEX_FORMAT:
        raise EngineError("existing index file uses an unsupported index format")
    if payload.get("model") != model:
        raise EngineError("existing index model does not match the requested model; rerun without --incremental")
    if payload.get("chunk_chars") != chunk_chars:
        raise EngineError("existing index chunk size does not match the requested chunk size; rerun without --incremental")
    existing_suffixes = sorted(payload.get("supported_suffixes", []))
    if existing_suffixes != sorted(allowed_suffixes):
        raise EngineError("existing index supported suffixes do not match the requested suffix set; rerun without --incremental")
    return payload


def group_existing_chunks(existing_payload):
    if not existing_payload:
        return {}
    chunks = existing_payload.get("chunks", [])
    if not isinstance(chunks, list):
        raise EngineError("existing index `chunks` must be an array")
    grouped = {}
    for chunk in chunks:
        if not isinstance(chunk, dict) or set(chunk.keys()) != {"source_path", "chunk_id", "text", "embedding"}:
            raise EngineError("existing index chunk entry does not match the expected format")
        grouped.setdefault(chunk["source_path"], []).append(chunk)
    for source_chunks in grouped.values():
        source_chunks.sort(key=lambda item: item["chunk_id"])
    return grouped


def group_existing_manifest(existing_payload):
    if not existing_payload:
        return {}
    manifest = existing_payload.get("source_manifest", [])
    if not isinstance(manifest, list):
        raise EngineError("existing index source_manifest must be an array")
    grouped = {}
    for item in manifest:
        source_path = item.get("source_path") if isinstance(item, dict) else None
        content_sha256 = item.get("content_sha256") if isinstance(item, dict) else None
        if not isinstance(source_path, str) or not isinstance(content_sha256, str):
            raise EngineError("existing source_manifest entry is missing source_path or content_sha256")
        grouped[source_path] = item
    return grouped


def build_index(
    source_paths, output_file, model, base_url, chunk_chars, max_files, max_total_chunks,
    incremental, allowed_suffixes, exclude_dirs, embed_fn=embed_texts,
):
    """Build (or incrementally refresh) the index at output_file. Returns the stats dict that
    index_build.py prints; writes output_file as a side effect. embed_fn is injectable so tests
    never need a real Ollama service — the only point this module calls out to the network."""
    files = collect_files(source_paths, allowed_suffixes, exclude_dirs, max_files)
    existing_payload = load_existing_index(output_file, incremental, model, chunk_chars, allowed_suffixes)
    existing_chunks_by_source = group_existing_chunks(existing_payload)
    existing_manifest_by_source = group_existing_manifest(existing_payload)

    chunk_records = []
    source_manifest = []
    texts_to_embed = []
    records_to_embed = []
    reused_files = 0
    rebuilt_files = 0
    reused_chunks = 0
    rebuilt_chunks = 0

    for source_path in files:
        text = normalize_text(source_path.read_text(encoding="utf-8"))
        if not text:
            continue
        content_sha256 = sha256_hex(text)
        source_key = source_path.as_posix()
        existing_manifest = existing_manifest_by_source.get(source_key)
        existing_chunks = existing_chunks_by_source.get(source_key, [])
        if (
            incremental and existing_manifest is not None
            and existing_manifest.get("content_sha256") == content_sha256 and existing_chunks
        ):
            chunk_records.extend(existing_chunks)
            source_manifest.append({
                "source_path": source_key, "content_sha256": content_sha256, "chunk_count": len(existing_chunks),
            })
            reused_files += 1
            reused_chunks += len(existing_chunks)
            continue
        chunks = chunk_text(text, chunk_chars, source_path.suffix)
        rebuilt_files += 1
        for chunk_index, chunk in enumerate(chunks):
            record = {"source_path": source_key, "chunk_id": f"{source_path.name}#{chunk_index + 1}", "text": chunk}
            chunk_records.append(record)
            records_to_embed.append(record)
            texts_to_embed.append(chunk)
        source_manifest.append({"source_path": source_key, "content_sha256": content_sha256, "chunk_count": len(chunks)})
        rebuilt_chunks += len(chunks)

    if not chunk_records:
        raise EngineError("no non-empty chunks were produced from the source files")
    checked_chunk_count = len(records_to_embed) if incremental else len(chunk_records)
    if checked_chunk_count > max_total_chunks:
        label = "new/changed" if incremental else "expanded"
        raise EngineError(f"{label} chunk count exceeds --max-total-chunks bound ({checked_chunk_count} > {max_total_chunks})")

    if texts_to_embed:
        embeddings = embed_fn(base_url, model, texts_to_embed)
        for record, embedding in zip(records_to_embed, embeddings):
            record["embedding"] = embedding

    index_payload = {
        "index_format": INDEX_FORMAT,
        "model": model,
        "base_url": base_url,
        "chunk_chars": chunk_chars,
        "supported_suffixes": sorted(allowed_suffixes),
        "source_files": [path.as_posix() for path in files],
        "source_manifest": source_manifest,
        "chunks": chunk_records,
    }
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(index_payload, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "output_file": output_file.as_posix(),
        "model": model,
        "source_files": len(files),
        "chunks": len(chunk_records),
        "incremental": incremental,
        "reused_files": reused_files,
        "rebuilt_files": rebuilt_files,
        "reused_chunks": reused_chunks,
        "rebuilt_chunks": rebuilt_chunks,
    }
