"""The Overall score (results/overall.json), from the published results.

Three pillars, each on a 0-100 scale, weigh equally; the Overall score is their mean, rounded to one
decimal (half up):

- Standard: COMET-22 x 100 over the directions the system covers (summary.json:
  systems.ID.comet22.overall_measured, sentences and passages 50:50 in each direction).
- Reliability: the mean of two LLM judges' error-free shares x 100 over their directions, Claude Fable 5.2
  and GPT-6.2 Astra (judges/summary.json: errors[].all.error_free; `reliability_by_judge` gives each). A
  system without both judges' shares gets no Overall score.
- Hard cases: the pass rate x 100 on the Last Translation Benchmark items in the release's directions
  (hard-cases/summary.json: systems.ID.our_directions, passed / items). A system below 18
  directions is scored on the items in the directions it covers (systems.ID.covered): items in the
  others leave the denominator instead of counting as failed.

A system gets an Overall score when every pillar covers at least MIN_DIRECTIONS of the 18 directions.
Below 18, each pillar is a mean over the directions the system covers, and `coverage` records how many
(the fewest of the three pillars) with `missing_languages`. A system without an Overall score keeps
the pillar values it has. MetricX-24 is not part of the Overall score, and it has no interval.

`by_language` gives the same score for each language, over its two directions with English: COMET-22
of the pair (summary.json: systems.ID.pairs), the judges' error-free share over the pair's
four cells from the judge rows (each cell weighs equally, as in the summary), and the pass rate on the
hard-case items in the pair's directions (hard-cases/summary.json: systems.ID.by_pair). A language
gets an Overall score only when all three pillars are measured for it: both directions covered with
both text types, and hard-case items in them (there are none for Brazilian Portuguese). For a system
that covers some directions only, the hard cases count the items in the directions it covers, as for
its overall figure; one that covers none is scored on all of them. `judge_items` and `hard_items` give
the sample sizes, about 32 and 20 to 40: close per-language scores are not distinguishable.

    python -m translate_bench.overall          # write results/overall.json
    python -m translate_bench.overall --check  # exit 1 if the file differs from a recomputation
"""

import argparse
import hashlib
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from translate_bench import judge_results, ltb, schema
from translate_bench.listing import listed_ids

PATH = schema.RESULTS / "overall.json"
SCHEMA = "translate-bench/overall@1"
JUDGE = judge_results.PRIMARY
JUDGES = judge_results.JUDGES  # the judges whose error-free shares the reliability pillar averages
JUDGE_NAMES = {JUDGE: "Claude Fable 5.2", judge_results.SECOND: "GPT-6.2 Astra"}
MIN_DIRECTIONS = 12
PILLARS = ("standard", "reliability", "hard_cases")
SOURCES = {"standard": schema.SUMMARY.as_posix(), "reliability": judge_results.SUMMARY.as_posix(),
           "hard_cases": (ltb.BASE / "summary.json").as_posix()}
AGGREGATION = (
    "The Overall score is the mean of three pillars on a 0-100 scale, weighted equally and rounded to one decimal: "
    "standard (COMET-22 over the directions the system covers, times 100), reliability (the mean of two LLM "
    "judges' shares of the sample with no error marked, Claude Fable 5.2 and GPT-6.2 Astra, in percent) and hard "
    "cases (the pass rate on the Last Translation Benchmark items in the release's directions, in percent; for a "
    "system below 18 directions, on the items in the directions it covers). MetricX-24 is not part of it, and it "
    "has no interval.")
ELIGIBILITY = (
    f"A system gets an Overall score when every pillar covers at least {MIN_DIRECTIONS} of the 18 directions. Below "
    "18, each pillar is a mean over the directions the system covers, and the coverage is published with the "
    "score. The other systems keep their pillar values.")


def r4(x):
    return None if x is None else round(float(x), 4) + 0.0


def one_decimal(x):
    """Half-up rounding to one decimal, so a value never turns on binary floating point."""
    return float(Decimal(repr(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def exists(root):
    return (Path(root) / PATH).is_file()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def missing_languages(block):
    """Languages with a direction lacking a complete sentence or passage cell, in the release's order."""
    kinds = block["directions"]
    covered = {d for d in schema.DIRECTIONS if d in kinds["sentence"] and d in kinds["passage"]}
    return [k for k in schema.LANGUAGES if not {f"en-{k}", f"{k}-en"} <= covered]


def covered_directions(block):
    """Directions with both text types complete; all of them for a system that covers none (its hard cases then
    count every item, as for its overall figure)."""
    kinds = block["directions"]
    covered = [d for d in schema.DIRECTIONS if d in kinds["sentence"] and d in kinds["passage"]]
    return covered or list(schema.DIRECTIONS)


def judge_cells(rows):
    """{(type, direction): [items with no error counted, items annotated]} of one system's judge error rows."""
    cells = {}
    for r in rows:
        if r["status"] == "missing":
            continue
        cell = cells.setdefault((r["type"], r["direction"]), [0, 0])
        cell[0] += r["critical"] + r["major"] + r["minor"] == 0
        cell[1] += 1
    return cells


def release_direction(ltb_direction):
    """The release's direction of a Last Translation Benchmark direction ("eng-jpn" to "en-ja"), else None."""
    source, target = (ltb.RELEASE_LANGUAGES.get(code) for code in ltb_direction.split("-", 1))
    return f"{source}-{target}" if source and target and source != target and "en" in (source, target) else None


def language_entry(language, block, by_judge, hard):
    """One system's Overall score and pillars for one language (0-100), with the judge and hard-case n.

    `by_judge` holds judge_cells of each judge: the reliability is their mean, `reliability_by_judge` each."""
    pair = [f"en-{language}", f"{language}-en"]
    comet = ((block.get("pairs") or {}).get(language) or {}).get("overall")
    keys = [(t, d) for d in pair for t in schema.TYPES]
    judged = all(c.get(k) for c in by_judge for k in keys)
    shares = [100 * sum(c[k][0] / c[k][1] for k in keys) / len(keys) for c in by_judge] if judged else None
    reliability = sum(shares) / len(shares) if judged else None
    cells = by_judge[0]
    covered = set(covered_directions(block))
    items = passed = 0
    for direction, counts in ((hard or {}).get("by_pair") or {}).items():
        if release_direction(direction) in pair and release_direction(direction) in covered:
            items += counts["items"]
            passed += counts["passed"]
    values = dict(standard=None if comet is None else 100 * comet, reliability=reliability,
                  hard_cases=100 * passed / items if items else None)
    complete = all(v is not None for v in values.values())
    return dict(overall=one_decimal(sum(values.values()) / len(PILLARS)) if complete else None,
                **{k: r4(values[k]) for k in PILLARS},
                judge_items=sum(cells[k][1] for k in keys) if judged else 0, hard_items=items,
                reliability_by_judge=[r4(x) for x in shares] if judged else None)


def combined(entries):
    """The reliability of several judges' 'all' entries: their mean error-free share over the fewest directions,
    or None unless every judge has one."""
    if not entries or any(e is None for e in entries):
        return None
    return dict(error_free=sum(e["error_free"] for e in entries) / len(entries),
                directions=min(e["directions"] for e in entries))


def system_entry(block, errors, hard):
    """One system's pillars (0-100, unrounded), their directions, coverage and eligibility."""
    n = len(schema.DIRECTIONS)
    comet = block["comet22"]["overall_measured"] if block["comet22"]["overall"] is None else block["comet22"]["overall"]
    standard_dirs = block["overall_measured_directions"] if comet is not None else 0
    reliability_dirs = errors["directions"] if errors else 0
    hard_value, hard_dirs, hard_items = None, 0, None
    if hard:
        figure = hard["our_directions"] if standard_dirs == n or not (hard.get("covered") or {}).get("items") \
            else hard["covered"]
        hard_value = 100 * figure["passed"] / figure["items"] if figure["items"] else None
        hard_dirs = figure.get("directions", n)
        hard_items = figure["items"]
    values = dict(standard=None if comet is None else 100 * comet,
                  reliability=None if errors is None else 100 * errors["error_free"], hard_cases=hard_value)
    directions = dict(standard=standard_dirs, reliability=reliability_dirs, hard_cases=hard_dirs)
    coverage = min(directions.values())
    eligible = all(v is not None for v in values.values()) and coverage >= MIN_DIRECTIONS
    return values, directions, coverage, hard_items, eligible


def build(root):
    """The content of results/overall.json, recomputed from the results."""
    root = Path(root)
    files = SOURCES
    summary = schema.read_json(root / files["standard"])
    judge = schema.read_json(root / files["reliability"])
    hard_path = root / files["hard_cases"]
    hard = schema.read_json(hard_path) if hard_path.is_file() else {}
    errors = {j: {e["system"]: e["all"] for e in judge["errors"] if e["judge"] == j and "all" in e} for j in JUDGES}
    rows = {j: {sid: f["rows"] for sid, f in judge_results.load_rows(root, j)["errors"].items()} for j in JUDGES}
    systems = {}
    for system in schema.read_json(root / schema.REGISTRY)["systems"]:
        sid = system["id"]
        block = summary["systems"][sid]
        mine = [errors[j].get(sid) for j in JUDGES]
        values, directions, coverage, items, eligible = system_entry(block, combined(mine),
                                                                     (hard.get("systems") or {}).get(sid))
        cells = [judge_cells(rows[j].get(sid, [])) for j in JUDGES]
        hard_block = (hard.get("systems") or {}).get(sid)
        systems[sid] = dict(overall=one_decimal(sum(values.values()) / len(PILLARS)) if eligible else None,
                            **{k: r4(values[k]) for k in PILLARS}, coverage=coverage, directions=directions,
                            hard_cases_items=items, missing_languages=missing_languages(block),
                            by_language={k: language_entry(k, block, cells, hard_block) for k in schema.LANGUAGES},
                            reliability_by_judge=[None if e is None else r4(100 * e["error_free"]) for e in mine])
    with_overall = [s for s in systems.values() if s["overall"] is not None]
    n = len(schema.DIRECTIONS)
    return dict(
        schema=SCHEMA, release=schema.RELEASE, results=schema.RELEASE, aggregation=AGGREGATION, rule=ELIGIBILITY,
        min_directions=MIN_DIRECTIONS, directions=n,
        pillars=dict(
            standard=dict(name="Standard", description="COMET-22 over the directions the system covers, times 100",
                          source=files["standard"]),
            reliability=dict(name="Reliability", description="Mean of the judges' shares of the sample with no error "
                             "marked, in percent; reliability_by_judge gives each, in the order of judges",
                             source=files["reliability"], judges=list(JUDGES)),
            hard_cases=dict(name="Hard cases", description="Pass rate on the Last Translation Benchmark items in "
                            "the directions the system covers, in percent", source=files["hard_cases"],
                            verifier=(hard.get("verifier") or {}).get("model"),
                            items=(hard.get("dataset") or {}).get("our_direction_items"))),
        sources={rel: digest(root / rel) for rel in files.values() if (root / rel).is_file()},
        counts=dict(systems=len(systems), overall=len(with_overall),
                    full=sum(s["coverage"] == n for s in with_overall),
                    partial=sum(s["coverage"] < n for s in with_overall),
                    without_overall=len(systems) - len(with_overall)),
        systems=systems,
    )


def ranked(data, members=None):
    """Listed systems with an Overall score, highest first, with COMET-22 breaking ties."""
    systems = data["systems"]
    pool = [s for s in listed_ids(systems) if systems[s]["overall"] is not None
            and (members is None or s in members)]
    return sorted(pool, key=lambda s: (-systems[s]["overall"], -systems[s]["standard"], s))


def check(root):
    """Differences between results/overall.json and a recomputation; [] when the file is absent."""
    from translate_bench.verify import differences

    root = Path(root)
    if not exists(root):
        return []
    published = schema.read_json(root / PATH)
    return differences(published, json.loads(json.dumps(build(root))), PATH.as_posix())


def write(root):
    target = Path(root) / PATH
    schema.write_json(target, build(root))
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, help="the translate-bench checkout (default: found from here)")
    parser.add_argument("--check", action="store_true", help="compare with the committed file instead of writing")
    args = parser.parse_args(argv)
    root = schema.find_root(args.root)
    if args.check:
        found = check(root) if exists(root) else [f"{PATH}: missing"]
        for line in found:
            print(line)
        print(f"overall: {'differs from the results' if found else 'matches the results'} ({PATH})")
        return 1 if found else 0
    written = write(root)
    print(f"wrote {PATH} ({written.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
