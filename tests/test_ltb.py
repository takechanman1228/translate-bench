"""The hard-cases track (results/hard-cases/): verify recomputes it, catches tampering and skips it when absent."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from tests import fixtures
from translate_bench import ltb, schema
from translate_bench.export import site_data

ROOT = Path(__file__).resolve().parents[1]


def item(i, direction, rules, ours):
    source, target = direction.split("-")
    return dict(id=i, direction=direction, source_iso=source, target_iso=target, source_label=source,
                target_label=target, source_sha256=f"{i:064x}", rules=rules, ours=ours)


def row(i, verdicts, status="ok"):
    return {"id": i, "pass": all(v is True for v in verdicts), "verdicts": verdicts, "status": status,
            "translation_sha256": None if status != "ok" else f"{i + 100:064x}"}


ITEMS = [item(1, "eng-jpn", 2, True), item(2, "eng-jpn", 1, True), item(3, "ita-eng", 1, False),
         item(4, "deu-gsw", 3, False), item(5, "jpn-eng", 1, True)]
ROWS = {
    "sys-a": [row(1, [True, True]), row(2, [False]), row(3, [True]), row(4, [True, False, "skipped"]), row(5, [True])],
    "sys-b": [row(1, [False, "skipped"]), row(2, [True]), row(3, [False], "unsupported"),
              row(4, [False, False, False], "empty"), row(5, [False])],
}


def write_track(root, items=ITEMS, rows=ROWS, incomplete=(), *, direction_only_systems=()):
    base = root / ltb.BASE
    schema.write_jsonl(base / "items.jsonl", items)
    for sid, rs in rows.items():
        schema.write_jsonl(base / "rows" / f"{sid}.jsonl", rs)
    summary = dict(schema=ltb.SUMMARY_SCHEMA,
                   dataset=dict(items=len(items), our_direction_items=sum(it["ours"] for it in items),
                                rules=sum(it["rules"] for it in items)),
                   bootstrap=dict(draws=ltb.DRAWS, seed_string=ltb.SEED),
                   systems=ltb.systems(items, rows, coverage=ltb.coverage(root),
                                       direction_only_systems=direction_only_systems), incomplete=list(incomplete),
                   pending=[])
    if direction_only_systems:
        summary["direction_only_systems"] = list(direction_only_systems)
    schema.write_json(base / "summary.json", summary)
    return summary


class TrackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_absent_track_is_skipped(self):
        self.assertFalse(ltb.exists(self.root))
        self.assertEqual(ltb.check(self.root), [])
        self.assertEqual(site_data.hard_cases(self.root), {})

    def test_recomputes_and_counts(self):
        summary = write_track(self.root)
        self.assertEqual(ltb.check(self.root), [])
        a, b = summary["systems"]["sys-a"], summary["systems"]["sys-b"]
        self.assertEqual((a["all"]["passed"], a["all"]["pass_rate"]), (3, 0.6))
        self.assertEqual((a["our_directions"]["items"], a["our_directions"]["passed"]), (3, 2))
        self.assertEqual((b["unsupported"], b["empty"], b["unscored"]), (1, 1, 0))
        self.assertEqual(a["by_pair"]["eng-jpn"], dict(items=2, passed=1, pass_rate=0.5))
        low, high = a["all"]["ci95"]
        self.assertTrue(0 <= low <= 0.6 <= high <= 1)
        # Fixed seed: the same rows give the same intervals.
        self.assertEqual(ltb.systems(ITEMS, ROWS), summary["systems"])

    def test_direction_only_system_uses_the_same_release_direction_draws(self):
        sid = "sys-direction-only"
        measured = [ROWS["sys-b"][i] for i in (4, 1, 0)]
        summary = write_track(self.root, rows={**ROWS, sid: measured}, direction_only_systems=[sid])
        systems = summary["systems"]
        self.assertEqual({s: systems[s] for s in ROWS}, ltb.systems(ITEMS, ROWS))
        self.assertEqual(systems[sid], dict(
            all=None, our_directions=systems["sys-b"]["our_directions"], unsupported=0, empty=0, unscored=0,
            rules_checked=3, rules_skipped=1,
            by_pair={d: systems["sys-b"]["by_pair"][d] for d in ("eng-jpn", "jpn-eng")}))
        self.assertEqual(ltb.check(self.root), [])
        hard = site_data.hard_cases(self.root)
        self.assertEqual(hard[sid], hard["sys-b"])
        # A small draw count makes the interval sensitive to the order of draws from the generator.
        bootstrap = dict(seed="direction-only-test", count=7)
        full = ltb.systems(ITEMS, {"sys-b": ROWS["sys-b"]}, **bootstrap)
        limited = ltb.systems(ITEMS, {sid: measured}, direction_only_systems=[sid], **bootstrap)
        self.assertEqual(limited[sid]["our_directions"], full["sys-b"]["our_directions"])

    def test_direction_only_system_rejects_missing_duplicate_and_extra_item_ids(self):
        sid = "sys-b"
        measured = [ROWS[sid][i] for i in (0, 1, 4)]
        write_track(self.root, rows={**ROWS, sid: measured}, direction_only_systems=[sid])
        path = self.root / ltb.BASE / "rows" / f"{sid}.jsonl"
        cases = {
            "missing": measured[:-1],
            "duplicate": [*measured[:-1], measured[0]],
            "outside the release's directions": [*measured, ROWS[sid][2]],
            "unknown": [*measured[:-1], row(99, [True])],
            "invalid type": [dict(measured[0], id=[1]), *measured[1:]],
        }
        for name, rows in cases.items():
            with self.subTest(name=name):
                schema.write_jsonl(path, rows)
                self.assertTrue(any("rows/sys-b: ids differ" in f for f in ltb.check(self.root)))
                with self.assertRaisesRegex(ValueError, "sys-b: row IDs differ"):
                    ltb.systems(ITEMS, {**ROWS, sid: rows}, direction_only_systems=[sid])

    def test_undeclared_system_requires_all_items(self):
        sid = "sys-b"
        write_track(self.root)
        schema.write_jsonl(self.root / ltb.BASE / "rows" / f"{sid}.jsonl", [ROWS[sid][i] for i in (0, 1, 4)])
        self.assertIn("hard-cases rows/sys-b: ids differ from items.jsonl", ltb.check(self.root))

    def test_invalid_direction_only_system_declaration(self):
        summary = write_track(self.root, incomplete=[dict(system="incomplete", items=5, decided=4)])
        summary["pending"] = ["pending"]
        path = self.root / ltb.BASE / "summary.json"
        for value in (None, "sys-a", {"sys-a": True}, [1], [["sys-a"]], [""], ["sys-a", "sys-a"],
                      ["unknown"], ["pending"], ["incomplete"]):
            with self.subTest(value=value):
                schema.write_json(path, dict(summary, direction_only_systems=value))
                self.assertTrue(any("direction_only_systems" in f for f in ltb.check(self.root)))

    def test_changed_verdict_is_caught(self):
        write_track(self.root)
        rows = copy.deepcopy(ROWS)
        rows["sys-b"][4] = row(5, [True])
        schema.write_jsonl(self.root / ltb.BASE / "rows" / "sys-b.jsonl", rows["sys-b"])
        found = ltb.check(self.root)
        self.assertTrue(any("sys-b" in f and "pass_rate" in f for f in found), found)

    def test_changed_interval_is_caught(self):
        summary = write_track(self.root)
        summary["systems"]["sys-a"]["all"]["ci95"][0] += 0.01
        schema.write_json(self.root / ltb.BASE / "summary.json", summary)
        self.assertTrue(ltb.check(self.root))

    def test_row_problems(self):
        cases = [
            ("sys-a", 0, dict(pass_=False)),  # pass differs from the verdicts
            ("sys-a", 1, dict(verdicts=[False, False])),  # wrong number of rules
            ("sys-a", 3, dict(verdicts=[True, "skipped", "skipped"])),  # skipped without a failed rule
            ("sys-b", 2, dict(translation_sha256="0" * 64)),  # unsupported item with a translation
            ("sys-a", 2, dict(status="unscored")),
            ("sys-a", 2, dict(translation="text")),  # a field outside the row schema
        ]
        for sid, index, change in cases:
            rows = copy.deepcopy(ROWS)
            for key, value in change.items():
                rows[sid][index][key.rstrip("_")] = value
            with self.subTest(change=change):
                summary = dict(systems={s: None for s in rows}, incomplete=[], pending=[])
                self.assertTrue(ltb.row_problems(ITEMS, rows, summary))

    def test_covered_items_of_a_partial_system(self):
        # sys-b covers only en-ja (its ja-en rows come from the completion run): its covered figure counts items 1
        # and 2 (eng-jpn), not 5 (jpn-eng).
        frame = fixtures.items()
        system = dict(kind="cloud", quality=0.8)
        schema.write_jsonl(self.root / schema.SCORES / "sys-a.jsonl", fixtures.rows_for(system, frame, seed=1))
        partial = [dict(r, provenance="completion") if r["direction"] == "ja-en" else r
                   for r in fixtures.rows_for(system, frame, seed=2) if r["direction"] in ("en-ja", "ja-en")]
        schema.write_jsonl(self.root / schema.SCORES / "sys-b.jsonl", partial)
        self.assertEqual(ltb.coverage(self.root), {"sys-b": ["en-ja"]})
        summary = write_track(self.root)
        self.assertNotIn("covered", summary["systems"]["sys-a"])
        covered = summary["systems"]["sys-b"]["covered"]
        self.assertEqual((covered["directions"], covered["items"], covered["passed"], covered["left_out"]),
                         (1, 2, 1, 1))
        self.assertEqual(covered["pass_rate"], 0.5)
        self.assertEqual(ltb.check(self.root), [])
        summary["systems"]["sys-b"]["covered"]["passed"] = 2
        schema.write_json(self.root / ltb.BASE / "summary.json", summary)
        self.assertTrue(any("covered" in f for f in ltb.check(self.root)))

    def test_release_directions_of_items(self):
        self.assertEqual(ltb.release_direction(item(1, "eng-jpn", 1, True)), "en-ja")
        self.assertEqual(ltb.release_direction(item(1, "zho-eng", 1, True)), "zh-Hans-en")
        self.assertIsNone(ltb.release_direction(item(1, "deu-gsw", 1, False)))
        self.assertIsNone(ltb.release_direction(item(1, "fra-deu", 1, False)))

    def test_incomplete_system_has_no_rows(self):
        write_track(self.root, incomplete=[dict(system="sys-b", items=5, decided=4)])
        self.assertTrue(any("incomplete" in f for f in ltb.check(self.root)))

    def test_site_metric(self):
        summary = write_track(self.root)
        hard = site_data.hard_cases(self.root)
        self.assertEqual(set(hard), {"sys-a", "sys-b"})
        ours = summary["systems"]["sys-a"]["our_directions"]
        self.assertEqual(hard["sys-a"], dict(rate=round(2 / 3, 6), ci=ours["ci95"], passed=2, items=3, directions=18,
                                             dirs={"en-ja": [1, 2], "ja-en": [1, 1]}))

    def test_second_verifier_counts(self):
        summary = write_track(self.root)
        summary["verifier"] = dict(model="primary-v")
        good = dict(schema=ltb.SECOND_SCHEMA, primary="primary-v", verifier=dict(model="second-v"),
                    systems={"sys-a": dict(items=3, passed={"primary-v": 2, "second-v": 1}, agreed=2),
                             "sys-b": dict(items=3, passed={"primary-v": 1, "second-v": 1}, agreed=3)},
                    total=dict(items=6, agreed=5))
        self.assertEqual(ltb.second_problems(summary, good), [])
        cases = [
            ("sys-a", dict(passed={"primary-v": 3, "second-v": 1})),  # differs from the rows' passes
            ("sys-a", dict(agreed=3)),  # agreement impossible with one pass apart
            ("sys-b", dict(agreed=2)),  # one disagreement cannot leave the passes equal
            ("sys-b", dict(items=4)),
        ]
        for sid, change in cases:
            bad = copy.deepcopy(good)
            bad["systems"][sid].update(change)
            bad["total"] = dict(items=sum(e["items"] for e in bad["systems"].values()),
                                agreed=sum(e["agreed"] for e in bad["systems"].values()))
            with self.subTest(change=change):
                self.assertTrue(ltb.second_problems(summary, bad))
        bad = copy.deepcopy(good)
        bad["total"]["agreed"] = 6
        self.assertTrue(ltb.second_problems(summary, bad))
        extra = dict(good, systems={**good["systems"], "sys-c": good["systems"]["sys-a"]})
        schema.write_json(self.root / ltb.SECOND, extra)
        summary_path = self.root / ltb.BASE / "summary.json"
        schema.write_json(summary_path, summary)
        self.assertTrue(any("sys-c" in f for f in ltb.check(self.root)))


@unittest.skipUnless(ltb.exists(ROOT), "no hard-cases track in this checkout")
class PublishedTrackTest(unittest.TestCase):
    def test_published_track_recomputes(self):
        self.assertEqual(ltb.check(ROOT), [])

    def test_site_data_carries_the_pass_rate(self):
        summary = schema.read_json(ROOT / ltb.BASE / "summary.json")
        data = site_data.build(ROOT)
        for s in data["systems"]:
            entry = summary["systems"].get(s["id"])
            if entry is None:
                self.assertIsNone(s["ltb"], s["id"])
            else:
                ours = entry["our_directions"]
                pillar = entry["covered"] if s["overall"]["directions"]["hard_cases"] < 18 else ours
                self.assertEqual({k: s["ltb"][k] for k in ("rate", "ci", "passed", "items")},
                                 dict(rate=pillar["pass_rate"], ci=pillar["ci95"], passed=pillar["passed"],
                                      items=pillar["items"]))
                self.assertEqual("all" in s["ltb"], pillar is not ours)
        self.assertEqual(data["hard_cases"]["items"], 208)
        self.assertIn("results/hard-cases/summary.json", data["sources"])

    def test_covered_figures_of_partial_systems(self):
        summary = schema.read_json(ROOT / ltb.BASE / "summary.json")["systems"]
        covered = {s: e["covered"] for s, e in summary.items() if "covered" in e}
        self.assertEqual((covered["eurollm-22b-instruct-2512"]["items"], covered["apple-foundation-models"]["items"],
                          covered["plamo-3-translate-31b"]["items"]), (188, 170, 208))
        self.assertEqual(covered["plamo-3-translate-31b"]["unsupported_inside"], 1)
        self.assertEqual(covered["gemini-3.8-flash"]["items"], 0)
        self.assertNotIn("deepl-api", covered)

    def test_second_verifier_is_checked(self):
        second = ltb.second_verifier(ROOT)
        self.assertIsNotNone(second)
        self.assertEqual(len(second["systems"]), 10)
        self.assertEqual(second["total"]["items"], 2080)

    def test_published_hard_case_scopes(self):
        summary = schema.read_json(ROOT / ltb.BASE / "summary.json")
        new = {"gpt-6.3-astra": 104, "hy-mt3-1.8b": 0, "hy-mt3-7b": 3, "hy-mt3-30b-a3b": 7}
        self.assertEqual(set(summary["direction_only_systems"]), set(new))
        self.assertEqual(len(summary["systems"]), 44)
        for sid, entry in summary["systems"].items():
            self.assertEqual(entry["our_directions"]["items"], 208, sid)
            if sid in new:
                self.assertIsNone(entry["all"], sid)
                self.assertEqual(entry["our_directions"]["passed"], new[sid], sid)
            else:
                self.assertEqual(entry["all"]["items"], 911, sid)

    def test_items_hold_no_text(self):
        items, rows = ltb.load(ROOT)
        self.assertEqual(len(items), 911)
        self.assertEqual(sum(it["ours"] for it in items), 208)
        self.assertTrue(all(set(it) == set(ltb.ITEMS_SCHEMA_FIELDS) for it in items))
        self.assertTrue(all(set(r) == set(ltb.ROW_FIELDS) for rs in rows.values() for r in rs))
        self.assertEqual(json.dumps(items).count("source_text"), 0)
