"""Ranking correctness, including the acceptance-criterion proof: given real embeddings (here,
a faked Ollama server simulating topic understanding), the ranking surfaces a chunk that shares
no literal words with the query over a chunk that does share a literal word but is off-topic —
exactly what a plain grep for the query's words could not do, since grep only sees literal text."""

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL_DIR))
sys.path.insert(0, str(TOOL_DIR / "tests"))
import _semantic_index_engine as engine  # noqa: E402
import _lookup_engine as lookup_engine  # noqa: E402
from _fake_ollama_server import FakeOllamaServer  # noqa: E402

# A tiny synonym-aware "embedding": each text's vector is which topic bucket its words fall
# into. A real model would place these near each other in vector space without sharing any
# literal tokens; this stands in for that without needing the real model installed.
RESUME_WORDS = ("resume", "checkpoint", "pick back up")
RENDER_WORDS = ("render", "draw")


def topic_vector(text):
    lower = text.lower()
    return [
        1.0 if any(word in lower for word in RESUME_WORDS) else 0.0,
        1.0 if any(word in lower for word in RENDER_WORDS) else 0.0,
    ]


class CosineSimilarityTests(unittest.TestCase):
    def test_identical_vectors_score_one(self):
        self.assertAlmostEqual(lookup_engine.cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0)

    def test_orthogonal_vectors_score_zero(self):
        self.assertAlmostEqual(lookup_engine.cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0)

    def test_zero_vector_scores_zero_not_an_error(self):
        self.assertEqual(lookup_engine.cosine_similarity([0.0, 0.0], [1.0, 0.0]), 0.0)

    def test_dimension_mismatch_raises(self):
        with self.assertRaises(engine.EngineError):
            lookup_engine.cosine_similarity([1.0], [1.0, 0.0])


class RankingBeatsLiteralOverlapTests(unittest.TestCase):
    """The acceptance criterion: a natural-language query finds what grep would miss."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "src"
        self.source.mkdir()
        self.output = self.root / "index.json"

        # Target: the semantically right answer. Shares NO literal words with the query.
        (self.source / "checkpoint_module.py").write_text(
            "def resume_from_checkpoint(state):\n    return state.restore()\n", encoding="utf-8",
        )
        # Distractor: shares the literal word "paused" with the query, but is off-topic.
        (self.source / "render_module.py").write_text(
            "def draw_paused_shader_cache():\n    return render_cached_frame()\n", encoding="utf-8",
        )

        engine.build_index(
            source_paths=[self.source], output_file=self.output, model="fake-topic-model",
            base_url="unused", chunk_chars=1200, max_files=10, max_total_chunks=100,
            incremental=False, allowed_suffixes={".py"}, exclude_dirs=[], embed_fn=self._embed,
        )

    @staticmethod
    def _embed(base_url, model, texts):
        return [topic_vector(text) for text in texts]

    def test_query_has_no_literal_overlap_with_the_right_answer(self):
        query = "how do we pick back up a paused workflow"
        target_text = "def resume_from_checkpoint(state):\n    return state.restore()"
        query_words = set(query.lower().split())
        target_words = set(target_text.lower().replace("(", " ").replace(")", " ").split())
        self.assertFalse(query_words & target_words, "fixture is invalid: query and target share a literal word")
        self.assertIn("paused", query_words)
        distractor_text = "def draw_paused_shader_cache():\n    return render_cached_frame()"
        self.assertIn("paused", distractor_text.lower())

    def test_semantic_match_outranks_literal_keyword_overlap(self):
        result = lookup_engine.lookup(
            self.output, "how do we pick back up a paused workflow", "fake-topic-model",
            "unused", top_k=5, embed_fn=self._embed,
        )
        top_match = result["top_matches"][0]
        self.assertIn("checkpoint_module.py", top_match["source_path"])
        self.assertAlmostEqual(top_match["score"], 1.0)
        # The literally-overlapping-but-off-topic distractor ranks behind it.
        distractor_scores = [m["score"] for m in result["top_matches"] if "render_module.py" in m["source_path"]]
        self.assertTrue(distractor_scores)
        self.assertLess(distractor_scores[0], top_match["score"])


class LoadAndRankTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_load_index_rejects_wrong_format(self):
        bad = self.root / "bad.json"
        bad.write_text(json.dumps({"index_format": "something-else", "chunks": []}), encoding="utf-8")
        with self.assertRaises(engine.EngineError):
            lookup_engine.load_index(bad)

    def test_load_index_rejects_empty_chunks(self):
        bad = self.root / "empty.json"
        bad.write_text(json.dumps({"index_format": engine.INDEX_FORMAT, "chunks": []}), encoding="utf-8")
        with self.assertRaises(engine.EngineError):
            lookup_engine.load_index(bad)

    def test_rank_trims_long_excerpts_and_rounds_score(self):
        payload = {
            "chunks": [
                {"source_path": "a.md", "chunk_id": "a.md#1", "text": "x" * 300, "embedding": [1.0, 0.0]},
            ],
        }
        [match] = lookup_engine.rank(payload, [1.0, 0.0], top_k=5)
        self.assertEqual(len(match["excerpt"]), 243)  # 240 chars + "..."
        self.assertTrue(match["excerpt"].endswith("..."))
        self.assertEqual(match["score"], 1.0)

    def test_rank_rejects_malformed_chunk_entry(self):
        payload = {"chunks": [{"source_path": "a.md", "embedding": [1.0]}]}
        with self.assertRaises(engine.EngineError):
            lookup_engine.rank(payload, [1.0], top_k=5)


class EndToEndThroughRealHttpTests(unittest.TestCase):
    """Exercises the real embed_texts() HTTP path (via a local fake Ollama server), not just the
    in-process ranking math, so the proof covers the whole mechanism lookup.sh drives."""

    def test_lookup_through_fake_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "a.md").write_text("Checkpoint and resume support for long-running jobs.", encoding="utf-8")
            (source / "b.md").write_text("Shader rendering pipeline notes.", encoding="utf-8")
            output = root / "index.json"

            with FakeOllamaServer(topic_vector) as server:
                engine.build_index(
                    source_paths=[source], output_file=output, model="fake-topic-model",
                    base_url=server.base_url, chunk_chars=1200, max_files=10, max_total_chunks=100,
                    incremental=False, allowed_suffixes={".md"}, exclude_dirs=[],
                    embed_fn=engine.embed_texts,
                )
                result = lookup_engine.lookup(
                    output, "resume a paused checkpoint", "fake-topic-model", server.base_url,
                    top_k=2, embed_fn=engine.embed_texts,
                )
        self.assertIn("a.md", result["top_matches"][0]["source_path"])


class CliSmokeTests(unittest.TestCase):
    def test_missing_index_file_exits_nonzero(self):
        result = subprocess.run(
            [sys.executable, str(TOOL_DIR / "_lookup_engine.py"), "--index", "/no/such/index.json",
             "--model", "m", "--base-url", "http://x", "a query"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("index file not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
