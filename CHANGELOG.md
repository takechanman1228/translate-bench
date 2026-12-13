# Changelog

## 0.1.3 (2026-12-12)

- The leaderboard, chart and CLI now show GPT-6.3 Astra as the sole Astra translation system. The 43 listed systems include 30 local and 13 cloud systems, with 42 Overall scores.
- Existing measurements, judge identities and scores are unchanged. The previous Astra detail URL opens an unranked archive entry.

## 0.1.2 (2026-12-12)

- Added GPT-6.3 Astra and Hy-MT3 1.8B, 7B and 30B-A3B. The leaderboard now covers 44 systems (30 local, 14 cloud), with 43 Overall scores.
- The four additions cover all 18 directions and are scored on the same 208 hard cases as the original 40 systems. Hy-MT3 30B-A3B recorded one standard-set timeout.
- Kept both generations on the leaderboard. The Compare button on each Astra or Hy-MT detail page opens the two corresponding versions side by side.

## 0.1.1

- The texts are now in the repository: the source and reference of each item (`datasets/texts.jsonl`), what each system wrote (`results/translations/`), and the hard cases with their rules and each system's translation (`results/hard-cases/`). `translate-bench verify` checks every text against its published hash. The texts of 60 passages from WMT12, WMT13 and WMT23 are not included. No score changed.

## 0.1.0

First release.

- Results for 40 systems (27 local, 13 cloud) in 18 directions between English and nine languages: per-item scores, two LLM judges, 208 hard cases, speed and memory, and the Overall score (`results/`).
- Commands: `verify`, `leaderboard`, `prepare`, `run`, `score`, `compare`, `evaluate` and `judge`.
- The leaderboard site (`site/`).
