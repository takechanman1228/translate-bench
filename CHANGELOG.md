# Changelog

## 0.1.1

- The texts are now in the repository: the source and reference of each item (`datasets/texts.jsonl`), what each system wrote (`results/translations/`), and the hard cases with their rules and each system's translation (`results/hard-cases/`). `translate-bench verify` checks every text against its published hash. The texts of 60 passages from WMT12, WMT13 and WMT23 are not included. No score changed.

## 0.1.0

First release.

- Results for 40 systems (27 local, 13 cloud) in 18 directions between English and nine languages: per-item scores, two LLM judges, 208 hard cases, speed and memory, and the Overall score (`results/`).
- Commands: `verify`, `leaderboard`, `prepare`, `run`, `score`, `compare`, `evaluate` and `judge`.
- The leaderboard site (`site/`).
