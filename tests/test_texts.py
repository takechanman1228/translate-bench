"""Published texts (translate_bench.texts): verify hashes each one against its digest, on made-up texts."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tests import fixtures
from tests.test_ltb import item, row, write_track
from translate_bench import cli, schema, texts

digest = texts.digest


def made_up(kind, key):
    return f"Made-up {kind} of {key}, written for this test."


ITEMS = [dict(id="syn/1/en-ja", origin=dict(dataset="ntrex-128", line=1)),
         dict(id="syn/2/en-ja", origin=dict(dataset="ntrex-128", line=2)),
         dict(id="syn/doc-a/ja-en", origin=dict(dataset="wmt23", document="doc-a", segments=[1, 2])),
         dict(id="syn/doc-b/es-en", origin=dict(dataset="wmt12", document="doc-b", segments=[1])),
         dict(id="syn/doc-c/en-ko", origin=dict(dataset="wmt24pp", document="doc-c", segments=[1]))]
FAILED = {("sys-b", "syn/2/en-ja")}
HARD = [(1, "eng-jpn", 2, True), (2, "ita-eng", 1, False), (3, "deu-gsw", 1, False)]
HARD_ROWS = {"sys-a": [([True, True], "ok"), ([False], "ok"), ([True], "ok")],
             "sys-b": [([False, "skipped"], "ok"), ([False], "unsupported"), ([False], "empty")]}


def score_rows(sid):
    return [dict(id=it["id"], status="failed" if (sid, it["id"]) in FAILED else "ok",
                 output_sha256=None if (sid, it["id"]) in FAILED else digest(made_up(sid, it["id"])))
            for it in ITEMS]


def standard_tree(root):
    """datasets/items.jsonl and two systems' score rows (only what the texts check reads), and their texts."""
    schema.write_jsonl(root / "datasets/items.jsonl",
                       [dict(it, source_sha256=digest(made_up("source", it["id"])),
                             reference_sha256=digest(made_up("reference", it["id"]))) for it in ITEMS])
    for sid in ("sys-a", "sys-b"):
        schema.write_jsonl(root / schema.SCORES / f"{sid}.jsonl", score_rows(sid))
    publish_standard(root, [it["id"] for it in ITEMS], {sid: score_rows(sid) for sid in ("sys-a", "sys-b")})


def publish_standard(root, ids, systems):
    withheld = texts.withheld_ids(schema.read_jsonl(root / "datasets/items.jsonl"))
    schema.write_jsonl(root / texts.TEXTS, [dict(id=i, source=made_up("source", i), reference=made_up("reference", i))
                                            for i in ids if i not in withheld])
    for sid, rows in systems.items():
        schema.write_jsonl(root / texts.TRANSLATIONS / f"{sid}.jsonl",
                           [dict(id=r["id"], translation=made_up(sid, r["id"])) for r in rows
                            if r["status"] == "ok" and r["id"] not in withheld])


def hard_tree(root):
    """A hard-case track with digests of made-up texts, and its texts."""
    items = [dict(item(i, d, n, ours), source_sha256=digest(made_up("source", i))) for i, d, n, ours in HARD]
    rows = {}
    for sid, entries in HARD_ROWS.items():
        rows[sid] = [dict(row(it["id"], verdicts, status),
                          translation_sha256=digest(made_up(sid, it["id"])) if status == "ok" else None)
                     for it, (verdicts, status) in zip(items, entries)]
    write_track(root, items, rows)
    schema.write_jsonl(root / texts.HARD_TEXTS, [dict(id=it["id"], source=made_up("source", it["id"]),
                                                      rules=[f"Made-up rule {k}." for k in range(it["rules"])])
                                                 for it in items])
    for sid, rs in rows.items():
        schema.write_jsonl(root / texts.HARD_TRANSLATIONS / f"{sid}.jsonl",
                           [dict(id=r["id"], translation=made_up(sid, r["id"])) for r in rs if r["status"] == "ok"])


def edit(path, change):
    """Rewrite a JSON Lines file through `change(rows)`."""
    rows = schema.read_jsonl(path)
    schema.write_jsonl(path, change(rows) or rows)


class TextsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def found(self):
        return " | ".join(texts.check(self.root))

    def test_absent_texts_are_skipped(self):
        self.assertEqual(texts.check(self.root), [])
        self.assertEqual(texts.counts(self.root), {})

    def test_published_texts_pass(self):
        hard_tree(self.root)  # first: the track's coverage reads score rows, which standard_tree writes in part only
        standard_tree(self.root)
        self.assertEqual(texts.check(self.root), [])
        counts = texts.counts(self.root)
        self.assertEqual(counts["standard"], dict(items=3, withheld=2, datasets=["wmt12", "wmt23"], systems=2,
                                                  translations=5))
        self.assertEqual(counts["hard"], dict(items=3, rules=4, systems=2, translations=4))

    def test_changed_text_is_caught(self):
        hard_tree(self.root)
        standard_tree(self.root)
        cases = [(texts.TEXTS, "source", 0), (texts.TEXTS, "reference", 2), (texts.TRANSLATIONS / "sys-b.jsonl",
                 "translation", 1), (texts.HARD_TEXTS, "source", 1),
                 (texts.HARD_TRANSLATIONS / "sys-a.jsonl", "translation", 2)]
        for path, key, index in cases:
            with self.subTest(path=path.as_posix(), key=key):
                original = (self.root / path).read_bytes()
                edit(self.root / path, lambda rows: rows[index].update({key: rows[index][key] + " "}))
                self.assertIn("do not hash to their published digest", self.found())
                (self.root / path).write_bytes(original)
        self.assertEqual(texts.check(self.root), [])

    def test_withheld_items_have_no_text(self):
        standard_tree(self.root)
        edit(self.root / texts.TEXTS, lambda rows: rows.insert(
            2, dict(id="syn/doc-a/ja-en", source=made_up("source", "syn/doc-a/ja-en"),
                    reference=made_up("reference", "syn/doc-a/ja-en"))))
        self.assertIn("datasets/texts.jsonl: 1 texts of withheld items", self.found())
        standard_tree(self.root)
        edit(self.root / texts.TRANSLATIONS / "sys-a.jsonl", lambda rows: rows.append(
            dict(id="syn/doc-b/es-en", translation=made_up("sys-a", "syn/doc-b/es-en"))))
        self.assertIn("sys-a.jsonl: 1 texts of withheld items", self.found())

    def test_every_output_has_its_translation(self):
        standard_tree(self.root)
        edit(self.root / texts.TRANSLATIONS / "sys-a.jsonl", lambda rows: rows.pop(1) and None)
        self.assertIn("sys-a.jsonl: 1 expected ids missing", self.found())
        standard_tree(self.root)
        edit(self.root / texts.TRANSLATIONS / "sys-b.jsonl", lambda rows: rows.insert(
            1, dict(id="syn/2/en-ja", translation="A translation of a failed row.")))
        self.assertIn("sys-b.jsonl: 0 expected ids missing, 1 unexpected", self.found())
        standard_tree(self.root)
        (self.root / texts.TRANSLATIONS / "sys-b.jsonl").unlink()
        self.assertIn("sys-b.jsonl: missing, 2 ok rows have an output", self.found())
        standard_tree(self.root)
        edit(self.root / texts.TRANSLATIONS / "sys-a.jsonl", lambda rows: rows.reverse())
        self.assertIn("not in the expected order", self.found())

    def test_every_hard_case_translation(self):
        hard_tree(self.root)
        edit(self.root / texts.HARD_TRANSLATIONS / "sys-b.jsonl", lambda rows: rows.append(
            dict(id=3, translation="A translation of an empty row.")))
        self.assertIn("hard-cases/translations/sys-b.jsonl: 0 expected ids missing, 1 unexpected", self.found())

    def test_fields_and_rules(self):
        standard_tree(self.root)
        edit(self.root / texts.TEXTS, lambda rows: rows[0].update(note="extra"))
        self.assertIn("without exactly the fields id, source, reference", self.found())
        standard_tree(self.root)
        edit(self.root / texts.TRANSLATIONS / "sys-a.jsonl", lambda rows: rows[0].update(translation=None))
        self.assertIn("without exactly the fields id, translation", self.found())

    def test_rules_match_the_item_counts(self):
        hard_tree(self.root)
        edit(self.root / texts.HARD_TEXTS, lambda rows: rows[0]["rules"].pop() and None)
        self.assertIn("rules are not as many nonempty strings", self.found())
        hard_tree(self.root)
        edit(self.root / texts.HARD_TEXTS, lambda rows: rows[1].update(rules=[" "]))
        self.assertIn("rules are not as many nonempty strings", self.found())

    def test_texts_and_translations_come_together(self):
        standard_tree(self.root)
        for path in (self.root / texts.TRANSLATIONS).glob("*.jsonl"):
            path.unlink()
        (self.root / texts.TRANSLATIONS).rmdir()
        self.assertIn("are published together", self.found())


class VerifyTest(unittest.TestCase):
    """`translate-bench verify` on a synthetic release with made-up texts."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.root = fixtures.make_release(cls.tmp.name)
        withheld = lambda it: it["direction"] == "ja-en" and it["type"] == "passage"  # noqa: E731
        edit(root / "datasets/items.jsonl", lambda rows: [
            dict(it, origin=dict(dataset="wmt23" if withheld(it) else "ntrex-128"),
                 source_sha256=digest(made_up("source", it["id"])),
                 reference_sha256=digest(made_up("reference", it["id"]))) for it in rows])
        systems = {}
        for path in sorted((root / schema.SCORES).glob("*.jsonl")):
            edit(path, lambda rows, sid=path.stem: [
                dict(r, output_sha256=digest(made_up(sid, r["id"]))) if r["status"] == "ok" else r for r in rows])
            systems[path.stem] = schema.read_jsonl(path)
        publish_standard(root, [it["id"] for it in schema.read_jsonl(root / "datasets/items.jsonl")], systems)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def verify(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(["--root", str(self.root), "verify"])
        return code, out.getvalue()

    def test_verify_checks_the_texts(self):
        code, out = self.verify()
        self.assertEqual(code, 0, out)
        self.assertIn("verify: texts: datasets/texts.jsonl holds the source and reference of 3,940 items", out)
        self.assertIn("the 20 items of wmt23 have no text", out)
        path = self.root / texts.TRANSLATIONS / "cloud-a.jsonl"
        original = path.read_bytes()
        edit(path, lambda rows: rows[5].update(translation="Not the output whose digest is published."))
        try:
            code, out = self.verify()
            self.assertEqual(code, 1)
            self.assertIn("cloud-a.jsonl: 1 texts do not hash to their published digest", out)
        finally:
            path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
