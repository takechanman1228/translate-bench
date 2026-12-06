"""The published texts: what was translated and what each system produced.

    datasets/texts.jsonl                            {"id", "source", "reference"} per item of datasets/items.jsonl,
                                                    in its order, except the items of the WITHHELD origin datasets
    results/translations/SYSTEM.jsonl               {"id", "translation"} per ok row of results/scores/SYSTEM.jsonl
                                                    outside the withheld items, in row order
    results/hard-cases/texts.jsonl                  {"id", "source", "rules"} per item of
                                                    results/hard-cases/items.jsonl, in its order
    results/hard-cases/translations/SYSTEM.jsonl    {"id", "translation"} per row of
                                                    results/hard-cases/rows/SYSTEM.jsonl with a translation digest

Each text hashes, as SHA-256 of its UTF-8 bytes with no normalisation, to the digest published for it:
source_sha256 and reference_sha256 of datasets/items.jsonl, output_sha256 of the score rows, source_sha256 of the
hard-case items and translation_sha256 of the hard-case rows. The rules have no digest; an item has as many as its
`rules` count. A withheld item keeps its scores and digests and has no text anywhere.
"""

import hashlib
from pathlib import Path

from translate_bench import ltb, schema

TEXTS = Path("datasets/texts.jsonl")
TRANSLATIONS = schema.RESULTS / "translations"
HARD_TEXTS = ltb.BASE / "texts.jsonl"
HARD_TRANSLATIONS = ltb.BASE / "translations"
# Origin datasets (origin.dataset in datasets/items.jsonl) whose items have no published text.
WITHHELD = ("wmt12", "wmt13", "wmt23")
TEXT_FIELDS = ("id", "source", "reference")
TRANSLATION_FIELDS = ("id", "translation")
HARD_TEXT_FIELDS = ("id", "source", "rules")


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def standard_exists(root):
    return (Path(root) / TEXTS).is_file() or (Path(root) / TRANSLATIONS).is_dir()


def hard_exists(root):
    return (Path(root) / HARD_TEXTS).is_file() or (Path(root) / HARD_TRANSLATIONS).is_dir()


def exists(root):
    return standard_exists(root) or hard_exists(root)


def withheld_ids(items):
    return {it["id"] for it in items if (it.get("origin") or {}).get("dataset") in WITHHELD}


def _strings(row, fields):
    return all(isinstance(row[k], str) for k in fields)


def sequence_problems(label, rows, expected, withheld=frozenset()):
    """Rows whose ids are not exactly `expected`, in its order; texts of withheld items are named first."""
    ids = [r.get("id") if isinstance(r, dict) else None for r in rows]
    if ids == expected:
        return []
    leaked = [i for i in ids if i in withheld]
    if leaked:
        return [f"{label}: {len(leaked)} texts of withheld items ({', '.join(WITHHELD)}), e.g. {leaked[0]}"]
    have, want = set(ids), set(expected)
    missing, extra = [i for i in expected if i not in have], [i for i in ids if i not in want]
    if missing or extra:
        return [f"{label}: {len(missing)} expected ids missing, {len(extra)} unexpected, "
                f"e.g. {(missing or extra)[0]}"]
    return [f"{label}: ids are not in the expected order or repeat"]


def field_problems(label, rows, fields, text_fields):
    bad = [r.get("id") if isinstance(r, dict) else None for r in rows
           if not isinstance(r, dict) or list(r) != list(fields) or not _strings(r, text_fields)]
    return [f"{label}: {len(bad)} rows without exactly the fields {', '.join(fields)} as strings, e.g. {bad[0]}"] \
        if bad else []


def digest_problems(label, pairs):
    """`pairs` of (id, text, published digest); the ids whose text hashes to another digest."""
    off = [i for i, text, published in pairs if digest(text) != published]
    return [f"{label}: {len(off)} texts do not hash to their published digest, e.g. {off[0]}"] if off else []


def standard_problems(root):
    root = Path(root)
    if not (root / TEXTS).is_file() or not (root / TRANSLATIONS).is_dir():
        return [f"{TEXTS.as_posix()} and {TRANSLATIONS.as_posix()}/ are published together; one is missing"]
    items = schema.read_jsonl(root / "datasets/items.jsonl")
    withheld = withheld_ids(items)
    by_id = {it["id"]: it for it in items}
    label = TEXTS.as_posix()
    rows = schema.read_jsonl(root / TEXTS)
    problems = field_problems(label, rows, TEXT_FIELDS, ("source", "reference"))
    problems += sequence_problems(label, rows, [it["id"] for it in items if it["id"] not in withheld], withheld)
    if not problems:
        problems += digest_problems(label, [(r["id"], r["source"], by_id[r["id"]]["source_sha256"]) for r in rows]
                                    + [(r["id"], r["reference"], by_id[r["id"]]["reference_sha256"]) for r in rows])
    scores = {p.stem: p for p in sorted((root / schema.SCORES).glob("*.jsonl"))}
    files = {p.stem: p for p in sorted((root / TRANSLATIONS).glob("*.jsonl"))}
    for sid in sorted(set(files) - set(scores)):
        problems.append(f"{TRANSLATIONS.as_posix()}/{sid}.jsonl: no score rows of this system")
    for sid, path in scores.items():
        label = f"{TRANSLATIONS.as_posix()}/{sid}.jsonl"
        expected = [r for r in schema.read_jsonl(path) if r.get("output_sha256") and r["id"] not in withheld]
        if sid not in files:
            if expected:
                problems.append(f"{label}: missing, {len(expected)} ok rows have an output")
            continue
        rows = schema.read_jsonl(files[sid])
        found = field_problems(label, rows, TRANSLATION_FIELDS, ("translation",))
        found += sequence_problems(label, rows, [r["id"] for r in expected], withheld)
        if not found:
            found += digest_problems(label, [(r["id"], t["translation"], r["output_sha256"])
                                             for r, t in zip(expected, rows)])
        problems += found
    return problems


def hard_problems(root):
    root = Path(root)
    if not ltb.exists(root):
        return [f"{ltb.BASE.as_posix()}/: texts without the track's summary"]
    if not (root / HARD_TEXTS).is_file() or not (root / HARD_TRANSLATIONS).is_dir():
        return [f"{HARD_TEXTS.as_posix()} and {HARD_TRANSLATIONS.as_posix()}/ are published together; one is missing"]
    items, systems = ltb.load(root)
    label = HARD_TEXTS.as_posix()
    rows = schema.read_jsonl(root / HARD_TEXTS)
    problems = field_problems(label, rows, HARD_TEXT_FIELDS, ("source",))
    problems += sequence_problems(label, rows, [it["id"] for it in items])
    if not problems:
        problems += digest_problems(label, [(r["id"], r["source"], it["source_sha256"]) for r, it in zip(rows, items)])
        off = [r["id"] for r, it in zip(rows, items) if not (
            isinstance(r["rules"], list) and len(r["rules"]) == it["rules"]
            and all(isinstance(x, str) and x.strip() for x in r["rules"]))]
        if off:
            problems.append(f"{label}: {len(off)} items whose rules are not as many nonempty strings as items.jsonl "
                            f"counts, e.g. {off[0]}")
    files = {p.stem: p for p in sorted((root / HARD_TRANSLATIONS).glob("*.jsonl"))}
    for sid in sorted(set(files) - set(systems)):
        problems.append(f"{HARD_TRANSLATIONS.as_posix()}/{sid}.jsonl: no hard-case rows of this system")
    for sid, rs in systems.items():
        label = f"{HARD_TRANSLATIONS.as_posix()}/{sid}.jsonl"
        expected = [r for r in rs if r.get("translation_sha256") is not None]
        if sid not in files:
            if expected:
                problems.append(f"{label}: missing, {len(expected)} rows have a translation")
            continue
        rows = schema.read_jsonl(files[sid])
        found = field_problems(label, rows, TRANSLATION_FIELDS, ("translation",))
        found += sequence_problems(label, rows, [r["id"] for r in expected])
        if not found:
            found += digest_problems(label, [(r["id"], t["translation"], r["translation_sha256"])
                                             for r, t in zip(expected, rows)])
        problems += found
    return problems


def check(root):
    """Problems of the published texts; [] when none are published."""
    problems = []
    if standard_exists(root):
        problems += standard_problems(root)
    if hard_exists(root):
        problems += hard_problems(root)
    return problems


def counts(root):
    """What `check` covered, for verify's report."""
    root = Path(root)
    out = {}
    if standard_exists(root):
        items = schema.read_jsonl(root / "datasets/items.jsonl")
        withheld = [it for it in items if it["id"] in withheld_ids(items)]
        files = sorted((root / TRANSLATIONS).glob("*.jsonl"))
        out["standard"] = dict(items=len(schema.read_jsonl(root / TEXTS)), withheld=len(withheld),
                               datasets=sorted({it["origin"]["dataset"] for it in withheld}),
                               systems=len(files), translations=sum(len(schema.read_jsonl(p)) for p in files))
    if hard_exists(root):
        files = sorted((root / HARD_TRANSLATIONS).glob("*.jsonl"))
        texts = schema.read_jsonl(root / HARD_TEXTS)
        out["hard"] = dict(items=len(texts), rules=sum(len(r["rules"]) for r in texts), systems=len(files),
                           translations=sum(len(schema.read_jsonl(p)) for p in files))
    return out
