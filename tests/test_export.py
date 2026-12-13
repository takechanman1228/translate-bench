"""The site data matches the results and drift is caught; the figure labels its systems."""

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from translate_bench.export import figures, site_data
from translate_bench.listing import listed_ids
from translate_bench.verify import differences

ROOT = Path(__file__).resolve().parents[1]


class ExportTest(unittest.TestCase):
    def test_site_data_matches_and_drift_is_caught(self):
        published = site_data.parse((ROOT / site_data.OUT).read_text(encoding="utf-8"))
        rebuilt = json.loads(json.dumps(site_data.build(ROOT)))
        self.assertEqual(differences(published, rebuilt), [])
        rebuilt["cells"]["hy-mt2-30b-a3b"]["s:en-ja"][0] += 0.001
        self.assertTrue(differences(published, rebuilt))

    def test_site_data_holds_no_text(self):
        data = site_data.build(ROOT)
        for sid, cells in data["scores"].items():
            for key, values in cells.items():
                self.assertRegex(values, r"^[0-9,]*$", f"{sid} {key}")
        self.assertTrue(all(set(m) <= set("0123456789") for m in data["boot"]["m"]))

    def test_judge_source_is_labelled(self):
        data = site_data.build(ROOT)
        self.assertEqual(data["judge"]["source"], "v1")
        self.assertEqual(data["judge"]["label"], "judge v1")

    def test_site_judge_cells_aggregate_like_the_cli(self):
        """The dashboard's judge over one language pair equals `translate-bench leaderboard` on it."""
        from translate_bench import leaderboard

        data = site_data.build(ROOT)
        pair = ["en-ja", "ja-en"]
        for metric, stage in (("judge_preferred", "pairwise"), ("error_free", "errors")):
            for view, types in (("overall", ["s", "p"]), ("passage", ["p"])):
                table = leaderboard.judge_table(ROOT, metric, pairs="en-ja", view=view)
                for row in table["rows"]:
                    mine = site_data.aggregate_cells(data["judge"][stage][row["system"]], pair, types, stage)
                    self.assertEqual(mine["n"], row["n"], (metric, view, row["system"]))
                    value = mine["preferred"] if stage == "pairwise" else mine["error_free"]
                    self.assertAlmostEqual(value, row["score"], places=4, msg=(metric, view, row["system"]))

    def test_current_listing_and_archived_permalink(self):
        old, new = "gpt-6.2-astra", "gpt-6.3-astra"
        self.assertEqual(listed_ids(iter([old, "other"])), [old, "other"])
        self.assertEqual(listed_ids(iter([new, "other", old])), [new, "other"])
        data = site_data.parse((ROOT / site_data.OUT).read_text(encoding="utf-8"))
        listed = [s["id"] for s in data["systems"]]
        self.assertEqual(len(listed), 43)
        self.assertEqual([data["counts"][k] for k in ("systems", "local", "cloud")], [43, 30, 13])
        self.assertIn(new, listed)
        self.assertNotIn(old, listed)
        self.assertEqual([(s["id"], s["replacement"]) for s in data["archived"]], [(old, new)])
        self.assertIn(old, data["cells"])
        self.assertEqual(data["judge2"]["model"], old)
        chart = ET.parse(ROOT / figures.OUT)
        labels = [node.text for node in chart.iter("{http://www.w3.org/2000/svg}text")]
        self.assertEqual([s for s in labels if s and "Astra" in s], ["GPT-6.3 Astra (OpenAI)"])

    def test_figure_labels(self):
        apple = dict(name="Apple Intelligence on-device model (Foundation Models)", developer="Apple")
        self.assertEqual(figures.label(apple, 14), "Apple Foundation Models (Apple) (14/18)")
        self.assertEqual(figures.label(dict(name="DeepL API", developer="DeepL"), 18), "DeepL API")
        self.assertEqual(figures.label(dict(name="Gemma 4 31B", developer="Google"), 18), "Gemma 4 31B (Google)")


if __name__ == "__main__":
    unittest.main()
