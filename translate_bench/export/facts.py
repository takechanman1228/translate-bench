"""The published numbers that the site data reads: the summary, speed, item rows, judge results and registry."""

from functools import cached_property
from pathlib import Path

from translate_bench import aggregate, judge_results, schema

REFERENCE = "deepl-api"  # the common reference of the judge comparisons


class JudgeV1:
    """One judge's entries in results/judges/summary.json (judge protocol v1: one fixed sample of 288 items, every
    system against DeepL API)."""

    def __init__(self, root, model=judge_results.PRIMARY):
        self.data = schema.read_json(Path(root) / judge_results.SUMMARY)
        self.model = model

    def _entry(self, stage, sid):
        for e in self.data[stage]:
            if e["system"] == sid and e["judge"] == self.model:
                return e
        return None

    def versus_reference(self, sid, scope="all"):
        e = self._entry("pairwise", sid)
        if e is None or scope not in e:
            return None
        x = e[scope]
        return dict(n=x["n"], wins=x["wins"], losses=x["losses"], ties=x["ties"], identical=x.get("identical"),
                    preferred=x["preferred"], net=x["net"], net_95=x["net_95"])

    def error_free(self, sid, scope="all"):
        e = self._entry("errors", sid)
        if e is None or scope not in e:
            return None
        x = e[scope]
        return dict(n=x["n"], error_free=x["error_free"], error_free_95=x["error_free_95"],
                    directions=x["directions"])


class Facts:
    """Read-only access to the release's numbers, with the registry's names."""

    def __init__(self, root):
        self.root = Path(root)
        self.summary = schema.read_json(self.root / schema.SUMMARY)
        self.speed = schema.read_json(self.root / schema.SPEED)
        self.registry = schema.read_json(self.root / schema.REGISTRY)
        self.systems = {s["id"]: s for s in self.registry["systems"]}
        self.judge = JudgeV1(self.root)

    def name(self, sid):
        return self.systems[sid]["name"]

    def block(self, sid):
        return self.summary["systems"][sid]

    def speed_entry(self, sid):
        return self.speed["systems"].get(sid) or {}

    @cached_property
    def release(self):
        return aggregate.Release(self.root)
