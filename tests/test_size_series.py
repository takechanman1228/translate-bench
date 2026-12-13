"""Regression checks against the published model sizes and measured scores."""

import unittest
from pathlib import Path

from translate_bench.export.size_series import size_series

ROOT = Path(__file__).resolve().parents[1]


class SizeSeriesTest(unittest.TestCase):
    def test_published_series(self):
        series, deepl = size_series(ROOT)
        self.assertEqual(
            list(series),
            ["Hy-MT3", "Hy-MT2", "PLaMo 3 Translate", "Index-Translate",
             "TranslateGemma", "Gemma 4", "Qwen3.5"],
        )
        self.assertEqual([len(points) for points in series.values()], [3, 3, 4, 3, 3, 4, 4])
        for family, points in series.items():
            with self.subTest(family=family):
                sizes = [point[1] for point in points]
                self.assertEqual(sizes, sorted(sizes))

        self.assertEqual(series["PLaMo 3 Translate"][0][:2], ("plamo-3-translate-0.8b", 0.89034496))
        self.assertIsInstance(deepl, float)
        self.assertAlmostEqual(deepl, 85.7571)

        expected = [
            ("hy-mt3-1.8b", 1.791080448, 84.3361),
            ("hy-mt3-7b", 7.50456832, 85.1955),
            ("hy-mt3-30b-a3b", 30.064725888, 85.1549),
        ]
        for actual, (sid, size, score) in zip(series["Hy-MT3"], expected, strict=True):
            self.assertEqual(actual[:2], (sid, size))
            self.assertAlmostEqual(actual[2], score)
