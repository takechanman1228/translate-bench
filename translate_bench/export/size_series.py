"""Model size and measured COMET-22 for the figure."""

from pathlib import Path

from translate_bench import listing, schema

FAMILIES = (
    "Hy-MT3",
    "Hy-MT2",
    "PLaMo 3 Translate",
    "Index-Translate",
    "TranslateGemma",
    "Gemma 4",
    "Qwen3.5",
)


def size_series(root):
    """Return points ordered by total parameter count and the DeepL API score."""
    root = Path(root)
    registry = schema.read_json(root / schema.REGISTRY)
    measured = schema.read_json(root / schema.SUMMARY)["systems"]
    systems = {system["id"]: system for system in registry["systems"]}
    series = {family: [] for family in FAMILIES}

    for sid in listing.listed_ids(systems):
        system = systems[sid]
        family = system["family"]
        if system["kind"] == "local" and family in series:
            parameters = system["parameters"] / 1e9
            score = measured[sid]["comet22"]["overall_measured"] * 100
            series[family].append((sid, parameters, score))

    for points in series.values():
        points.sort(key=lambda point: point[1])

    deepl = measured["deepl-api"]["comet22"]["overall_measured"] * 100
    return series, deepl
