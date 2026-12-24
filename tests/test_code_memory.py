from dataclasses import replace
import json
import unittest

from pmb.core.code_memory import SourceKnowledge, merge_search_hits


def example():
    return SourceKnowledge(
        project_id="example", revision="commit-a", path="src/sample.py",
        kind="SYMBOL", symbol="allow", block_key="body",
        source_sha256="a" * 64, line_start=1, line_end=4,
        purpose="Check a condition", pseudocode="IF ready: return True; ELSE: return False",
        inputs=("ready",), outputs=("bool",), extractor_version="parser-1",
    )


class CodeMemoryTests(unittest.TestCase):
    def test_version_identity(self):
        a = example()
        b = replace(a, pseudocode="IF ready: return False; ELSE: return True")
        self.assertEqual(a.logical_id, b.logical_id)
        self.assertNotEqual(a.version_id, b.version_id)
        self.assertEqual(a.version_id, example().version_id)
        self.assertNotEqual(a.version_id, replace(a, revision="commit-b").version_id)

    def test_envelope(self):
        rec = example()
        data = json.loads(json.dumps(rec.envelope()))
        self.assertEqual(data["event_type"], "code_memory")
        self.assertEqual(data["metadata"]["version_id"], rec.version_id)
        self.assertIn("ELSE", data["content"])

    def test_bad_source(self):
        for kwargs in ({"path": "../private"}, {"line_end": 0},
                       {"source_sha256": "unknown"}):
            with self.assertRaises(ValueError):
                replace(example(), **kwargs)

    def test_merge_only_same_version_and_workspace(self):
        a = example()
        b = replace(a, pseudocode="return False")
        def hit(record, route, workspace="w"):
            return {"workspace_id": workspace, "version_id": record.version_id,
                    "route": route, "score": 0.8}
        merged = merge_search_hits([hit(a, "vector"), hit(a, "lexical"),
                                    hit(b, "vector"), hit(a, "graph", "other")])
        self.assertEqual(len(merged), 3)
        self.assertEqual(set(merged[0]["routes"]), {"vector", "lexical"})


if __name__ == "__main__":
    unittest.main()
