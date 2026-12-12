"""Chunking, hashing, incremental reuse, suffix handling, and the real embed_texts() HTTP call
against a local fake Ollama server (never the real network/service)."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL_DIR))
sys.path.insert(0, str(TOOL_DIR / "tests"))
import _semantic_index_engine as engine  # noqa: E402
from _fake_ollama_server import FakeOllamaServer  # noqa: E402


def fake_embed(base_url, model, texts):
    return [[float(len(text)), 0.0] for text in texts]


class ChunkingTests(unittest.TestCase):
    def test_chunk_mode_for_suffix(self):
        self.assertEqual(engine.chunk_mode_for_suffix(".md"), "paragraph")
        self.assertEqual(engine.chunk_mode_for_suffix(".TXT"), "paragraph")
        self.assertEqual(engine.chunk_mode_for_suffix(".py"), "lines")
        self.assertEqual(engine.chunk_mode_for_suffix(".sh"), "lines")

    def test_paragraph_chunking_splits_on_blank_lines(self):
        text = "First paragraph.\n\nSecond paragraph, a bit longer than the first one."
        chunks = engine.chunk_text_paragraph(text, chunk_size=1000)
        self.assertEqual(chunks, ["First paragraph.", "Second paragraph, a bit longer than the first one."])

    def test_paragraph_chunking_splits_oversized_paragraph(self):
        paragraph = "x" * 25
        chunks = engine.chunk_text_paragraph(paragraph, chunk_size=10)
        self.assertEqual(chunks, ["x" * 10, "x" * 10, "x" * 5])

    def test_line_chunking_groups_until_size_bound(self):
        text = "a" * 5 + "\n" + "b" * 5 + "\n" + "c" * 5
        chunks = engine.chunk_text_lines(text, chunk_size=11)
        self.assertEqual(chunks, ["aaaaa\nbbbbb", "ccccc"])

    def test_line_chunking_splits_a_single_oversized_line(self):
        chunks = engine.chunk_text_lines("y" * 25, chunk_size=10)
        self.assertEqual(chunks, ["y" * 10, "y" * 10, "y" * 5])

    def test_blank_text_produces_no_chunks(self):
        self.assertEqual(engine.chunk_text_lines("   \n\n  ", chunk_size=100), [])
        self.assertEqual(engine.chunk_text_paragraph("   \n\n  ", chunk_size=100), [])


class SuffixAndExcludeTests(unittest.TestCase):
    def test_default_suffixes(self):
        self.assertEqual(engine.collect_allowed_suffixes(False, []), engine.DEFAULT_SUFFIXES)

    def test_clear_default_suffixes_requires_include(self):
        self.assertEqual(engine.collect_allowed_suffixes(True, ["yaml"]), {".yaml"})

    def test_include_suffix_normalizes_leading_dot(self):
        allowed = engine.collect_allowed_suffixes(False, ["YAML", ".Json"])
        self.assertEqual(allowed, engine.DEFAULT_SUFFIXES | {".yaml", ".json"})

    def test_should_exclude_dir_matches_bare_name_and_path_suffix(self):
        exclude_dirs = engine.normalize_exclude_dirs(["__pycache__", "a/b"])
        self.assertTrue(engine.should_exclude_dir(Path("/x/__pycache__"), exclude_dirs))
        self.assertTrue(engine.should_exclude_dir(Path("/x/a/b"), exclude_dirs))
        self.assertFalse(engine.should_exclude_dir(Path("/x/c"), exclude_dirs))


class CollectFilesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_walks_and_excludes_default_and_custom_dirs(self):
        (self.root / "keep.md").write_text("hello", encoding="utf-8")
        (self.root / "__pycache__").mkdir()
        (self.root / "__pycache__" / "skip.md").write_text("no", encoding="utf-8")
        (self.root / "fixtures").mkdir()
        (self.root / "fixtures" / "skip2.md").write_text("no", encoding="utf-8")
        files = engine.collect_files([self.root], {".md"}, ["fixtures"], max_files=100)
        self.assertEqual([path.name for path in files], ["keep.md"])

    def test_empty_source_raises(self):
        with self.assertRaises(engine.EngineError):
            engine.collect_files([self.root], {".md"}, [], max_files=100)

    def test_max_files_bound_raises(self):
        (self.root / "a.md").write_text("x", encoding="utf-8")
        (self.root / "b.md").write_text("x", encoding="utf-8")
        with self.assertRaises(engine.EngineError):
            engine.collect_files([self.root], {".md"}, [], max_files=1)

    def test_missing_source_path_raises(self):
        with self.assertRaises(engine.EngineError):
            engine.collect_files([self.root / "missing"], {".md"}, [], max_files=100)


class EmbedTextsTests(unittest.TestCase):
    def test_embed_texts_round_trips_through_real_http(self):
        with FakeOllamaServer(lambda text: [float(len(text)), 1.0]) as server:
            vectors = engine.embed_texts(server.base_url, "fake-model", ["ab", "abcd"])
        self.assertEqual(vectors, [[2.0, 1.0], [4.0, 1.0]])

    def test_embed_texts_rejects_malformed_response(self):
        with FakeOllamaServer(lambda text: []) as server:  # empty vector -> invalid
            with self.assertRaises(engine.EngineError):
                engine.embed_texts(server.base_url, "fake-model", ["x"])


class BuildIndexTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "src"
        self.source.mkdir()
        self.output = self.root / "index.json"

    def build(self, incremental=False, embed_fn=fake_embed):
        return engine.build_index(
            source_paths=[self.source], output_file=self.output, model="fake-model",
            base_url="http://x", chunk_chars=1200, max_files=100, max_total_chunks=100,
            incremental=incremental, allowed_suffixes={".md"}, exclude_dirs=[], embed_fn=embed_fn,
        )

    def test_build_writes_expected_index_shape(self):
        (self.source / "a.md").write_text("Hello world.", encoding="utf-8")
        stats = self.build()
        self.assertEqual(stats["rebuilt_files"], 1)
        self.assertEqual(stats["chunks"], 1)
        payload = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(payload["index_format"], engine.INDEX_FORMAT)
        [chunk] = payload["chunks"]
        self.assertEqual(set(chunk.keys()), {"source_path", "chunk_id", "text", "embedding"})
        self.assertEqual(chunk["text"], "Hello world.")

    def test_incremental_reuses_unchanged_file_without_reembedding(self):
        (self.source / "a.md").write_text("Stable paragraph.", encoding="utf-8")
        self.build(incremental=True)

        calls = []

        def counting_embed(base_url, model, texts):
            calls.append(texts)
            return fake_embed(base_url, model, texts)

        stats = self.build(incremental=True, embed_fn=counting_embed)
        self.assertEqual(stats["reused_files"], 1)
        self.assertEqual(stats["rebuilt_files"], 0)
        self.assertEqual(calls, [])  # unchanged content never re-embedded

    def test_incremental_rebuilds_changed_file(self):
        (self.source / "a.md").write_text("Version one.", encoding="utf-8")
        self.build(incremental=True)
        (self.source / "a.md").write_text("Version two, changed.", encoding="utf-8")
        stats = self.build(incremental=True)
        self.assertEqual(stats["rebuilt_files"], 1)
        self.assertEqual(stats["reused_files"], 0)

    def test_incremental_rejects_mismatched_model(self):
        (self.source / "a.md").write_text("Hello.", encoding="utf-8")
        self.build(incremental=True)
        with self.assertRaises(engine.EngineError):
            engine.build_index(
                source_paths=[self.source], output_file=self.output, model="different-model",
                base_url="http://x", chunk_chars=1200, max_files=100, max_total_chunks=100,
                incremental=True, allowed_suffixes={".md"}, exclude_dirs=[], embed_fn=fake_embed,
            )

    def test_max_total_chunks_bound_raises(self):
        (self.source / "a.md").write_text("one\n\ntwo\n\nthree", encoding="utf-8")
        with self.assertRaises(engine.EngineError):
            engine.build_index(
                source_paths=[self.source], output_file=self.output, model="fake-model",
                base_url="http://x", chunk_chars=1200, max_files=100, max_total_chunks=1,
                incremental=False, allowed_suffixes={".md"}, exclude_dirs=[], embed_fn=fake_embed,
            )


class DefaultOutputPathTests(unittest.TestCase):
    def test_default_output_path_is_under_git_ignore_reports(self):
        path = engine.default_output_path()
        self.assertEqual(path.name, "index.json")
        self.assertIn("GitIgnoreReports", path.parts)
        self.assertIn("SemanticSearch", path.parts)


if __name__ == "__main__":
    unittest.main()
