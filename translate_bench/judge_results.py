"""The release's judge results (judge protocol v1): files, aggregation and the check `verify` runs.

results/judges/ holds, for every system, the rows of its pairwise comparison with DeepL API
(`pairwise/SYSTEM__JUDGE.json`, Claude Fable 5.2 alone) and of the error annotation of its own translations by
two judges of different vendors (`errors/SYSTEM__JUDGE.json`, Claude Fable 5.2 and GPT-6.2 Astra), on the fixed
sample of datasets/judge-sample.json; `summary.json` with the aggregates and `agreement.json` comparing the two
error judges. No text: each row holds the item id, its cell and document, a status, the verdict and the counts.

The aggregates are those of `translate-bench judge` (translate_bench/judge.py), so a user's own judge
run is reported in the same terms:

- Each direction counts equally and its sentences and passages 50:50: item i of direction d and type t
  weighs 1 / (D * 2 * n_dt), with D the directions counted. "all" uses the directions in which the
  system has rows of both types; "sentence" and "passage" every direction with rows of that type.
- Pairwise: net = sum of w * v with v = +1 (preferred to DeepL API), -1 (DeepL API preferred) or 0 (a tie,
  judged or identical outputs); preferred = W+ / (W+ + W-), the share of the decided items' weight.
- Errors: error-free = the weighted share of items with no error counted; penalty = 25 per critical,
  5 per major and 1 per minor error.
- 95% intervals: percentiles of 2,000 paired document-bootstrap draws (seed string
  "translate-bench/v1/judge-bootstrap"), documents drawn within strata that cover the same cells of
  the release's inputs; a draw that leaves a needed cell without documents is skipped (`draws` counts
  the draws used).
"""

import json
from pathlib import Path

from translate_bench import schema

BASE = schema.RESULTS / "judges"
SUMMARY = BASE / "summary.json"
AGREEMENT = BASE / "agreement.json"
SUMMARY_SCHEMA = "translate-bench/judge-summary@1"
ROWS_SCHEMA = "translate-bench/judge-rows@1"
STAGES = ("pairwise", "errors")
# The summary stores four decimals; a value on a rounding boundary can land on either side on another platform.
TOLERANCE = 1.5e-4
ROW_FIELDS = {
    "pairwise": ("id", "direction", "type", "subset", "doc", "status", "reason", "winner", "shown_first",
                 "major_system", "major_against"),
    "errors": ("id", "direction", "type", "subset", "doc", "status", "reason", "critical", "major", "minor",
               "shared"),
}
STATUSES = {"pairwise": ("judged", "identical", "missing"), "errors": ("annotated", "missing")}
REASONS = (None, "not run", "failed")
PRIMARY = "claude-fable-5-2"  # the judge of both stages
SECOND = "gpt-6.2-astra"  # the second judge of the error annotation
JUDGES = (PRIMARY, SECOND)  # the judges of the error annotation, in the summary's order
AGREEMENT_SCHEMA = "translate-bench/judge-agreement@1"
# Vendor groups for the agreement file's own-vendor question; local systems form one group.
VENDOR_OF_JUDGE = {PRIMARY: "Anthropic", SECOND: "OpenAI"}


def exists(root):
    return (Path(root) / SUMMARY).is_file()


def load(root, judge=PRIMARY):
    """(summary, {stage: {system: file}}) of the published judge results; the files of one judge."""
    return schema.read_json(Path(root) / SUMMARY), load_rows(root, judge)


def load_rows(root, judge=PRIMARY):
    """{stage: {system: file}}: the row files of one judge (the release's by default)."""
    files = {stage: {} for stage in STAGES}
    for stage in STAGES:
        for path in sorted((Path(root) / BASE / stage).glob("*.json")):
            data = schema.read_json(path)
            if data["judge"] == judge:
                files[stage][data["system"]] = data
    return files


def attempted_directions(root):
    """{system: directions of its item rows}; a system's judge rows cover the sample there."""
    systems = schema.read_json(Path(root) / schema.REGISTRY)["systems"]
    out = {}
    for s in systems:
        path = Path(root) / schema.SCORES / f"{s['id']}.jsonl"
        out[s["id"]] = {r["direction"] for r in schema.read_jsonl(path)} if path.is_file() else set()
    return out


def documents_of(root):
    from translate_bench.judge import Documents, load_sample

    return Documents(load_sample(root), schema.read_jsonl(Path(root) / "datasets" / "items.jsonl"))


def aggregate(root, files, breakdown=False, documents=None):
    """The summary's pairwise and errors lists, recomputed from the rows. With `breakdown`, each errors entry also
    gives `by_language` and `by_direction`: the error-free share and its interval over the language's two
    directions (both text types, 50:50) or in one direction."""
    from translate_bench.judge import error_stats, pairwise_stats

    root = Path(root)
    documents = documents or documents_of(root)
    kinds = {s["id"]: s["kind"] for s in schema.read_json(root / schema.REGISTRY)["systems"]}
    out = {}
    for stage, stats in (("pairwise", pairwise_stats), ("errors", error_stats)):
        entries = []
        for system, data in sorted(files[stage].items()):
            rows = data["rows"]
            scored = [r for r in rows if r["status"] != "missing"]
            entry = dict(system=system, kind=kinds.get(system), judge=data["judge"],
                         missing=sum(r["status"] == "missing" for r in rows), **stats(scored, documents))
            if breakdown and stage == "errors":
                entry.update(error_free_breakdown(scored, documents))
            entries.append(entry)
        out[stage] = entries
    return out


def error_free_breakdown(rows, documents):
    """{by_language: {code: {n, error_free, error_free_95}}, by_direction: {...}} over the cells with both types."""
    from translate_bench.judge import describe

    out = dict(by_language={}, by_direction={})
    for key, members in (("by_language", {k: (f"en-{k}", f"{k}-en") for k in schema.LANGUAGES}),
                         ("by_direction", {d: (d,) for d in schema.DIRECTIONS})):
        for name, directions in members.items():
            x = [r for r in rows if r["direction"] in directions]
            present = {(r["direction"], r["type"]) for r in x}
            if any((d, t) not in present for d in directions for t in schema.TYPES):
                continue
            free = [float(r["critical"] + r["major"] + r["minor"] == 0) for r in x]
            entry = describe(x, {"error_free": free}, documents)
            out[key][name] = {k: entry[k] for k in ("n", "error_free", "error_free_95")}
    return out


def recomputed(root):
    """The summary's pairwise and errors lists: pairwise of the primary judge, errors of every judge."""
    documents = documents_of(root)
    out = dict(pairwise=[], errors=[])
    for judge in JUDGES:
        part = aggregate(root, load_rows(root, judge), True, documents)
        out["pairwise"] += part["pairwise"]
        out["errors"] += part["errors"]
    return out


def row_problems(root, files, summary, attempted=None, judge=PRIMARY):
    """Problems of one judge's row files: systems, fields, statuses and the sampled items of each system's
    directions (`attempted`: {system: directions}, by default from the item rows)."""
    sample = {i["id"]: i for i in schema.read_json(Path(root) / "datasets" / "judge-sample.json")["items"]}
    systems = {s["id"]: s for s in schema.read_json(Path(root) / schema.REGISTRY)["systems"]}
    attempted = attempted_directions(root) if attempted is None else attempted
    reference = summary.get("reference")
    problems = []
    expected = {"pairwise": set(systems) - {reference} if judge == PRIMARY else set(), "errors": set(systems)}
    for stage in STAGES:
        if set(files[stage]) != expected[stage]:
            problems.append(f"judges/{stage} ({judge}): systems differ from the registry")
        for system, data in files[stage].items():
            label = f"judges/{stage}/{system}__{judge}"
            if data.get("schema") != ROWS_SCHEMA or data.get("stage") != stage:
                problems.append(f"{label}: schema and stage must be {ROWS_SCHEMA}, {stage}")
                continue
            if stage == "pairwise" and data.get("against") != reference:
                problems.append(f"{label}: against must be the summary's reference")
            directions = attempted.get(system, set())
            ids = [r.get("id") for r in data["rows"]]
            wanted = [i for i, it in sample.items() if it["direction"] in directions]
            if sorted(ids) != sorted(wanted):
                problems.append(f"{label}: rows must be the sampled items of the system's directions")
            for r in data["rows"]:
                if tuple(r) != ROW_FIELDS[stage]:
                    problems.append(f"{label}: row fields must be {', '.join(ROW_FIELDS[stage])}")
                    break
                it = sample.get(r["id"])
                if it is None or any(r[k] != it[k] for k in ("direction", "type", "subset", "doc")):
                    problems.append(f"{label}: {r['id']} differs from datasets/judge-sample.json")
                    break
                if r["status"] not in STATUSES[stage] or r["reason"] not in REASONS:
                    problems.append(f"{label}: {r['id']} has an unknown status or reason")
                    break
                if (r["status"] == "missing") != (r["reason"] is not None):
                    problems.append(f"{label}: {r['id']}: a reason is given exactly for a missing item")
                    break
                if stage == "pairwise":
                    ok = {"judged": ("system", "against", "tie"), "identical": ("tie",), "missing": (None,)}
                    if r["winner"] not in ok[r["status"]]:
                        problems.append(f"{label}: {r['id']}: winner {r['winner']!r} with status {r['status']}")
                        break
                else:
                    counts = [r[k] for k in ("critical", "major", "minor")]
                    if r["status"] == "annotated" and not all(isinstance(c, int) and c >= 0 for c in counts):
                        problems.append(f"{label}: {r['id']}: error counts must be non-negative integers")
                        break
    return problems


def check(root):
    """Differences between the judge summary and a recomputation from the rows, plus row problems."""
    from translate_bench.verify import differences

    if not exists(root):
        return []
    summary = schema.read_json(Path(root) / SUMMARY)
    label = SUMMARY.as_posix()
    found = []
    if summary.get("schema") != SUMMARY_SCHEMA:
        found.append(f"{label}: schema must be {SUMMARY_SCHEMA}")
    attempted = attempted_directions(root)
    for judge in JUDGES:
        found += row_problems(root, load_rows(root, judge), summary, attempted, judge)
    if found:
        return found
    again = recomputed(root)
    for stage in STAGES:
        found += differences(summary[stage], again[stage], f"{label} {stage}", limit=20, tolerance=TOLERANCE)
    found += agreement_problems(root)
    return found


def entry(summary, stage, system, scope="all", judge=PRIMARY):
    """One system's aggregate of one stage and scope by one judge (the release's by default), or None."""
    for e in summary[stage]:
        if e["system"] == system and e["judge"] == judge:
            return e.get(scope)
    return None


def agreement(root):
    """The content of judges/agreement.json: how the two judges of the error annotation agree, item by item and
    system by system, and what each gives each vendor's systems."""
    import numpy as np

    from translate_bench.judge import weights

    documents = documents_of(root)
    registry = {s["id"]: s for s in schema.read_json(Path(root) / schema.REGISTRY)["systems"]}
    rows = {j: load_rows(root, j)["errors"] for j in JUDGES}
    first, second = JUDGES
    systems, pooled = {}, []
    for sid in sorted(rows[first]):
        a = {r["id"]: r for r in rows[first][sid]["rows"] if r["status"] == "annotated"}
        b = {r["id"]: r for r in rows[second][sid]["rows"] if r["status"] == "annotated"}
        ids = [i for i in a if i in b]
        x = [a[i] for i in ids]
        fa = np.array([float(a[i]["critical"] + a[i]["major"] + a[i]["minor"] == 0) for i in ids])
        fb = np.array([float(b[i]["critical"] + b[i]["major"] + b[i]["minor"] == 0) for i in ids])
        ma = np.array([float(a[i]["critical"] + a[i]["major"] > 0) for i in ids])
        mb = np.array([float(b[i]["critical"] + b[i]["major"] > 0) for i in ids])
        pooled.append((fa, fb, ma, mb))
        cells = [(r["direction"], r["type"]) for r in x]
        keep = [k for k, r in enumerate(x) if r["direction"] in {d for d, t in cells if t == "passage"}
                and r["direction"] in {d for d, t in cells if t == "sentence"}]  # the 'all' scope
        cells_all = [cells[k] for k in keep]
        w = weights(cells_all)
        diff = (fb - fa)[keep]
        (lo, hi), _ = documents.interval(diff, cells_all, [x[k]["doc"] for k in keep])
        systems[sid] = dict(
            kind=registry[sid]["kind"], developer=registry[sid]["developer"], n=len(ids),
            error_free={first: round(float(w @ fa[keep]), 4), second: round(float(w @ fb[keep]), 4)},
            difference=round(float(w @ diff), 4), difference_95=[round(lo, 4), round(hi, 4)],
            agreement=round(float((fa == fb).mean()), 4), kappa=kappa(fa, fb),
            critical_major_agreement=round(float((ma == mb).mean()), 4))
    fa, fb, ma, mb = (np.concatenate([p[k] for p in pooled]) for k in range(4))
    groups = {}
    for sid, e in systems.items():
        groups.setdefault("local" if e["kind"] == "local" else e["developer"], []).append(sid)
    vendors = {}
    for name, members in sorted(groups.items()):
        means = {j: round(float(np.mean([systems[s]["error_free"][j] for s in members])), 4) for j in JUDGES}
        vendors[name] = dict(systems=members, error_free=means, difference=round(means[second] - means[first], 4))
    own = {}
    for j, vendor in VENDOR_OF_JUDGE.items():
        other = second if j == first else first
        mine = [s for s in systems if systems[s]["kind"] == "cloud" and systems[s]["developer"] == vendor]
        rest = [s for s in systems if s not in mine]

        def gap(members, judge, against):
            if not members:
                return None
            return round(float(np.mean([systems[s]["error_free"][judge] - systems[s]["error_free"][against]
                                        for s in members])), 4)
        mine_gap, rest_gap = gap(mine, j, other), gap(rest, j, other)
        own[j] = dict(vendor=vendor, own_systems=mine, own_minus_other_judge=mine_gap,
                      others_minus_other_judge=rest_gap,
                      excess=None if mine_gap is None or rest_gap is None else round(mine_gap - rest_gap, 4))
    return dict(
        schema=AGREEMENT_SCHEMA, release=schema.RELEASE, judges=list(JUDGES), stage="errors",
        description=(
            "The unit is a system's annotated item: both judges' counts for the same output (each distinct output "
            "is annotated once per judge and shared by the systems that produced it). "
            "error_free is each judge's weighted share of the system's items with no error counted, as in the "
            "summary ('all': directions with both text types, 50:50, directions equal); difference is the second "
            "judge's minus the first's, with a paired document-bootstrap 95% interval. agreement is the share of "
            "items on which the two judges agree whether the item is error-free, kappa is Cohen's kappa on that, "
            "and critical_major_agreement the share on which they agree whether it has a critical or major error. "
            "vendors gives the mean over a group's systems of each judge's error-free share (cloud systems by "
            "developer; local systems as one group). own_vendor asks whether a judge favours its own vendor's "
            "systems: the mean of its error-free share minus the other judge's on those systems, the same on all "
            "other systems, and the excess of the first over the second."),
        overall=dict(n=int(len(fa)), agreement=round(float((fa == fb).mean()), 4), kappa=kappa(fa, fb),
                     critical_major_agreement=round(float((ma == mb).mean()), 4),
                     error_free={first: round(float(fa.mean()), 4), second: round(float(fb.mean()), 4)}),
        systems=systems, vendors=vendors, own_vendor=own)


def kappa(a, b):
    """Cohen's kappa of two binary vectors (1.0 when chance agreement is complete)."""
    agree = float((a == b).mean())
    pa, pb = float(a.mean()), float(b.mean())
    chance = pa * pb + (1 - pa) * (1 - pb)
    return round((agree - chance) / (1 - chance), 4) if chance < 1 else 1.0


def agreement_problems(root):
    """Differences between results/judges/agreement.json and a recomputation."""
    from translate_bench.verify import differences

    label = AGREEMENT.as_posix()
    path = Path(root) / AGREEMENT
    if not path.is_file():
        return [f"{label}: missing"]
    published = schema.read_json(path)
    if published.get("schema") != AGREEMENT_SCHEMA:
        return [f"{label}: schema must be {AGREEMENT_SCHEMA}"]
    return differences(published, json.loads(json.dumps(agreement(root))), label, limit=20, tolerance=TOLERANCE)
