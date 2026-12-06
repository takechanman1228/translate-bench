"""Two judges of the error annotation: the summary lists both, the agreement file compares them, and verify
recomputes it. On a synthetic release."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tests.fixtures import make_release
from translate_bench import judge_results, schema
from translate_bench.judge import draw_sample

FIRST, SECOND = judge_results.PRIMARY, judge_results.SECOND


def judged_release(tmp, lenient_on="cloud-a"):
    """Every system judged by both judges on the sample; the first judge marks no error on `lenient_on`, where the
    second marks a major error on every other item. Elsewhere both mark a minor error on every fourth item."""
    root = make_release(tmp)
    sample = draw_sample(schema.read_jsonl(root / "datasets/items.jsonl"))
    schema.write_json(root / "datasets/judge-sample.json", dict(per_cell=8, items=sample))
    registry = schema.read_json(root / "results/systems.json")
    for s in registry["systems"]:
        s["developer"] = {"cloud-a": "Anthropic", "deepl-api": "DeepL"}.get(s["id"], "Example")
    schema.write_json(root / "results/systems.json", registry)
    for judge in (FIRST, SECOND):
        for s in registry["systems"]:
            rows = []
            for k, it in enumerate(sample):
                major = int(judge == SECOND and s["id"] == lenient_on and k % 2 == 0)
                minor = int(s["id"] != lenient_on and k % 4 == 0)
                rows.append(dict(it, status="annotated", reason=None, critical=0, major=major, minor=minor, shared=1))
            schema.write_json(root / judge_results.BASE / "errors" / f"{s['id']}__{judge}.json",
                              dict(schema=judge_results.ROWS_SCHEMA, stage="errors", system=s["id"], judge=judge,
                                   rows=rows))
    return root


class AgreementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = judged_release(cls.tmp.name)
        cls.data = judge_results.agreement(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_identical_annotations_agree_fully(self):
        e = self.data["systems"]["fam-1b"]
        self.assertEqual((e["agreement"], e["kappa"], e["difference"]), (1.0, 1.0, 0.0))
        self.assertEqual(e["error_free"], {FIRST: 0.75, SECOND: 0.75})

    def test_disagreement_and_own_vendor(self):
        e = self.data["systems"]["cloud-a"]
        self.assertEqual(e["error_free"], {FIRST: 1.0, SECOND: 0.5})
        self.assertEqual((e["agreement"], e["difference"]), (0.5, -0.5))
        self.assertLess(e["difference_95"][1], 0)
        own = self.data["own_vendor"]
        self.assertEqual(own[FIRST]["own_systems"], ["cloud-a"])
        self.assertEqual((own[FIRST]["own_minus_other_judge"], own[FIRST]["others_minus_other_judge"],
                          own[FIRST]["excess"]), (0.5, 0.0, 0.5))
        self.assertIsNone(own[SECOND]["excess"])  # no OpenAI system in this release
        self.assertEqual(self.data["vendors"]["Anthropic"]["difference"], -0.5)
        self.assertEqual(sorted(self.data["vendors"]), ["Anthropic", "DeepL", "local"])

    def test_kappa(self):
        a, b = np.array([1., 1, 0, 0]), np.array([1., 0, 0, 0])
        self.assertEqual(judge_results.kappa(a, b), 0.5)  # agreement 0.75, chance 0.5

    def test_breakdown_by_language_and_direction(self):
        files = judge_results.load_rows(self.root, SECOND)
        entries = judge_results.aggregate(self.root, files, breakdown=True)["errors"]
        e = next(x for x in entries if x["system"] == "cloud-a")
        self.assertEqual(sorted(e["by_language"]), sorted(schema.LANGUAGES))
        self.assertEqual(len(e["by_direction"]), 18)
        self.assertEqual(e["by_language"]["ja"]["n"], 32)
        self.assertEqual(e["by_direction"]["en-ja"]["n"], 16)
        self.assertEqual(e["all"]["error_free"], 0.5)

    def test_verify_recomputes_the_agreement_file(self):
        path = self.root / judge_results.AGREEMENT
        self.assertEqual(judge_results.agreement_problems(self.root), ["results/judges/agreement.json: missing"])
        schema.write_json(path, self.data)
        try:
            self.assertEqual(judge_results.agreement_problems(self.root), [])
            changed = json.loads(path.read_text())
            changed["systems"]["cloud-a"]["agreement"] = 0.6
            path.write_text(json.dumps(changed))
            found = judge_results.agreement_problems(self.root)
            self.assertTrue(any("cloud-a" in f for f in found), found)
        finally:
            path.unlink()


ROOT = Path(__file__).resolve().parents[1]


class PublishedSecondJudgeTest(unittest.TestCase):
    """results/judges/ of this checkout: GPT-6.2 Astra on every system, beside Claude Fable 5.2."""

    @classmethod
    def setUpClass(cls):
        cls.first = judge_results.load_rows(ROOT, judge=FIRST)["errors"]
        cls.second = judge_results.load_rows(ROOT, judge=SECOND)["errors"]

    def test_both_judges_annotated_the_same_outputs(self):
        self.assertEqual(sorted(self.first), sorted(self.second))
        self.assertEqual(len(self.second), 40)
        keep = ("id", "direction", "type", "subset", "doc", "status", "reason", "shared")
        for sid, data in self.second.items():
            self.assertEqual([{k: r[k] for k in keep} for r in data["rows"]],
                             [{k: r[k] for k in keep} for r in self.first[sid]["rows"]], sid)

    def test_the_agreement_file_recomputes(self):
        self.assertEqual(judge_results.agreement_problems(ROOT), [])

    def test_reliability_is_the_mean_of_both_judges(self):
        from translate_bench import overall

        data = schema.read_json(ROOT / overall.PATH)
        summary = schema.read_json(ROOT / judge_results.SUMMARY)
        for sid, e in data["systems"].items():
            shares = [judge_results.entry(summary, "errors", sid, judge=j)["error_free"] for j in (FIRST, SECOND)]
            self.assertAlmostEqual(e["reliability"], 100 * sum(shares) / 2, places=3, msg=sid)
            self.assertEqual(e["reliability_by_judge"], [round(100 * x, 4) for x in shares], sid)


if __name__ == "__main__":
    unittest.main()
