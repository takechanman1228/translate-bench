# Methodology

How each number on the [leaderboard](https://translatebench.com/) was made, and where its data is in this repository.

| Leaderboard column | Section | Data |
| --- | --- | --- |
| Overall | [Overall score](#overall-score) | [`results/overall.json`](../results/overall.json) |
| COMET-22, MetricX-24, chrF++ | [Standard quality](#standard-quality) | [`results/scores/`](../results/scores/), [`results/summary.json`](../results/summary.json) |
| — | [Test data](#test-data) | [`datasets/texts.jsonl`](../datasets/texts.jsonl), [`results/translations/`](../results/translations/) |
| Error-free, Preferred to DeepL API | [Reliability](#reliability) | [`results/judges/`](../results/judges/) |
| Hard cases | [Hard cases](#hard-cases) | [`results/hard-cases/`](../results/hard-cases/) |
| Peak memory, seconds per sentence | [Speed and memory](#speed-and-memory) | [`results/speed.json`](../results/speed.json) |

The leaderboard, chart and command-line rankings show the most recently measured Astra version. The earlier version remains available at its original URL without a rank. The error judges are unchanged.

**Archived results.** The [registry](../results/systems.json) retains all 44 systems. The `rankings` and `versus_leader` fields in [summary.json](../results/summary.json) and the counts in [overall.json](../results/overall.json) describe that full archive, including 43 Overall scores. For current ranks, use `translate-bench leaderboard` or apply the [listing rules](../translate_bench/listing.py) before sorting.

## Overall score

The Overall score is the mean of three scores on a 0–100 scale, weighted equally and rounded to one decimal:

1. **Standard:** COMET-22 × 100.
2. **Reliability:** the share of error-free translations, in percent, averaged over the two judges.
3. **Hard cases:** the pass rate on the hard cases, in percent.

It measures quality only. Speed and memory are shown next to it. MetricX-24 and chrF++ are not part of it, and it has no confidence interval.

**Coverage.** A system gets an Overall score when each of the three scores covers at least 12 of the 18 directions. 42 of the 43 listed systems have one. Seven of them cover 16 or 14 directions, shown as 16/18 or 14/18. For these, each score is a mean over the directions the system covers, so their Overall score is not over exactly the same test as the others'.

**By language.** The same score is computed for each language over its two directions with English (`by_language` in `overall.json`). The samples are small, 32 judged items and about 20 to 40 hard cases per language, so small differences are not meaningful. Brazilian Portuguese has no hard cases. For it the leaderboard shows *Overall\**, the mean of the first two scores only. Overall\* is for comparing systems within Brazilian Portuguese and is not in the result files.

## Standard quality

**Metrics.** Each translation is compared with a human reference translation.

| Metric | Version | Scale |
| --- | --- | --- |
| COMET-22 | `Unbabel/wmt22-comet-da`, unbabel-comet 2.2.7 | Higher is better |
| MetricX-24 | `google/metricx-24-hybrid-large-v2p6`, with and without the reference | 0–25, lower is better |
| chrF++ | sacreBLEU 2.5.1 | 0–100, higher is better |

COMET-22 is the one in the Overall score. These metrics reward closeness to one human translation, so a correct translation in other words can score lower. Near the top, most systems are within a few thousandths of COMET-22 of each other.

**Aggregation.** In each direction, the 200 sentences and the 20 passages each count for half. The 18 directions then count equally. A system is ranked on a selection of directions only if it translated all of it.

**Intervals.** Two systems are compared on the items both translated. The 95% interval of their difference comes from 2,000 paired bootstrap draws that resample source documents, with a fixed seed (`translate_bench/stats.py`). When the interval includes zero, the two systems are tied.

**Failures.** A timeout, an empty output or an output cut off at the token limit is a failed item. Failed items count against completion and are never retried with other settings. An output that copies the source, refuses, or is in the wrong language is scored as it is. The four December 12 additions each attempted 3,960 items across 18 directions. The only failure was one Hy-MT3 30B-A3B timeout.

## Reliability

Two LLM judges read every system's translations of a fixed sample: 8 items per direction and text type, 288 items in total ([`datasets/judge-sample.json`](../datasets/judge-sample.json)). The judges see the source and the translation, but no reference.

- **Error-free.** Each judge counts critical, major and minor errors in a translation, ignoring style. Error-free is the share of translations with no error. The leaderboard shows the mean of the two judges.
- **Preferred to DeepL API.** One judge, Claude Fable 5.2, sees the source and two translations in a blind, fixed order: the system's and DeepL API's. It picks the better one or calls a tie. The score is the share of non-tied items the system won.

The judges are Claude Fable 5.2 (through Claude Code) and GPT-6.2 Astra (through Codex CLI), both at high reasoning effort. The December 12 run used Claude Code 2.1.334 and Codex CLI 0.177.3. For an identical output on the same item, we reused the existing annotation from the same judge.

**How far the judges agree.** They agree on whether a translation is error-free for 89.4% of 12,171 system outputs (Cohen's kappa 0.78). Claude Fable 5.2 marks 3.2 percentage points more outputs as error-free. This agreement calculation covers the full measurement archive. Relative to the other judge, each gives its own vendor's systems a 2–3 percentage point advantage over its ratings of other systems. [`results/judges/agreement.json`](../results/judges/agreement.json) has the numbers per system and per vendor.

## Hard cases

The hard cases come from the [Last Translation Benchmark](https://github.com/zouharvi/last-translation-benchmark) (Zouhar et al., 2026, [arXiv:2609.04173](https://arxiv.org/abs/2609.04173)). These are human-written examples chosen to break translation systems. Each comes with handwritten rules, such as a word the translation must or must not use. Systems used the same prompts and settings as on the standard test.

- **Scoring.** Claude Sonnet 5.5 checks each rule with the benchmark's own verification prompt. An item passes when all its rules pass. An empty translation fails.
- **Items.** The common test has 208 items across 11 of the 18 directions, each into or out of English. For systems with partial language coverage, Overall uses only the covered directions. The original 40 systems also have a separate result on all 911 items. The four additions were evaluated only on the 208 leaderboard items. The other 703 items were not run, so the full-dataset field `all` is null. [Hard-case summary](../results/hard-cases/summary.json).
- **Intervals.** 2,000 bootstrap draws of items. With 208 items, a pass rate near 50% has a 95% interval about 13 points wide.
- **Not official numbers.** The Last Translation Benchmark's own leaderboard uses Gemini 3.8 Flash as the verifier. As a check, ten cloud systems were verified again with it. The two verifiers gave the same verdict on 97.1% of 2,080 items, and no system's pass rate moved by more than 3.4 points ([`second-verifier.json`](../results/hard-cases/second-verifier.json)).

## Speed and memory

Each local system was timed alone on the machine, one request at a time, with the generation settings of its quality run. A run loaded the model once, discarded one warm-up request, then translated the same 30 sentences and 30 passages three times.

- **Seconds per sentence** is the median time per successful sentence, pooled across the three repetitions. Hy-MT3 30B-A3B met the starting conditions, but all three repetitions were flagged during timing. The table retains those measurements, so interpret its speed with caution. [Speed measurements](../results/speed.json).
- **Peak memory** is the highest resident memory of the inference process, sampled every second. It is not the amount of RAM a computer needs.
- Apple's on-device systems run inside system services, so their memory could not be measured.
- Cloud systems have no speed or memory on the leaderboard. They ran in batches through client tools, which is not comparable.

## Test data

Each of the 18 directions has 200 sentences and 20 passages, 3,960 items in all.

**Sentences.** The same 200 lines of [NTREX-128](https://github.com/MicrosoftTranslator/NTREX) news, from 61 articles, in every direction. Each line is translated on its own. Out of English, the source is the English original and the reference is NTREX's human translation. Into English, the two exchange roles.

**Passages.** Excerpts of several sentences from WMT test documents, at most 140 words (360 characters for Japanese and Chinese sources).

- English to Japanese, Chinese and Spanish: 20 English [WMT24++](https://huggingface.co/datasets/google/wmt24pp) documents, five each of news, social media, speech and literary text.
- Japanese, Chinese and Spanish to English: 20 documents written in that language. Japanese and Chinese come from the WMT23 test sets, Spanish from newstest2012 and 2013.
- The other twelve directions: 20 WMT24++ documents, of which 14 are speech transcripts. Into English, source and reference exchange roles.

**Selection.** Every sample was fixed from identifiers before any system was run. [`datasets/selection.json`](../datasets/selection.json) records each rule and its result, and `translate-bench prepare` recomputes them from the upstream files.

**Texts.** [`datasets/texts.jsonl`](../datasets/texts.jsonl) has the source and the reference of each item, and [`results/translations/`](../results/translations/) has what each system wrote. The hard cases are in [`results/hard-cases/texts.jsonl`](../results/hard-cases/texts.jsonl), with their rules, and each system's translation of them in `results/hard-cases/translations/`. The 60 passages from the WMT12, WMT13 and WMT23 test sets (Japanese, Chinese and Spanish into English) are scored, but their texts are not included. [`datasets/items.jsonl`](../datasets/items.jsonl) lists every item with the SHA-256 of its source and reference, and `translate-bench verify` checks every published text against these hashes.

## How the systems were run

**Local.** One Apple M6 with 32 GiB of unified memory, macOS 27.0, one item per request.

- 26 GGUF models ran through llama.cpp's `llama-server` on Metal, from one pinned build. They used 4-bit weights (Q4_K_M, or Q4_0 for Gemma 4), a 4,096-token context, at most 512 output tokens and seed 42.
- Qwen-MT-Lumen ran through MLX at 4 bits.
- Apple's three on-device systems ran through the operating system: the Foundation Models framework with a generic instruction (once with the default guardrails, once with the permissive ones), and the Translation framework.

Each model family used the prompt format its developer published. Models with a thinking switch ran with it off. The templates are under `prompt_profiles` in `systems.json`. Each Hy-MT3 size used its official Q4_K_M GGUF weights and the prompt profile and generation settings of the corresponding Hy-MT2 model. The registry pins the exact GGUF revision and file hash for each Hy-MT3 size. The base checkpoint revision was not recorded.

| Prompt format | Systems |
| --- | --- |
| Source as the user message, language codes as chat-template arguments | PLaMo 3 Translate |
| Chinese instruction naming both languages | Index-Translate |
| Chinese instruction when Chinese is involved, otherwise English | Hy-MT2 and Hy-MT3 |
| The published TranslateGemma text template | TranslateGemma |
| The published Seed-X prompt with a target tag | Seed-X-PPO |
| Generic English instruction naming both languages | Gemma 4, Qwen3.5, EuroLLM, Apple Foundation Models |
| Minimal prompt with an empty guidelines block | Qwen-MT-Lumen |

**Cloud.** GPT models ran through Codex CLI, Claude models through Claude Code and Gemini models through Antigravity CLI, all at medium reasoning effort. Each request carried up to 25 sentences or 5 passages of one direction, from different source documents. DeepL API ran through its translation API on the same batches. GPT-6.3 Astra ran through Codex CLI 0.177.3, one request at a time. The first 21 batches followed the same 120-second spacing rule as GPT-6.2 Astra. After two shorter pauses, batches ran back to back, starting with batch 24. Every GPT-6.3 Astra batch finished on its first attempt.

**Settings for listed systems.**

| System | Kind | Runtime or client | Directions | Not supported | Items per request | Concurrent requests | Reasoning | Decoding | Completion |
| --- | --- | --- | ---: | --- | --- | ---: | --- | --- | ---: |
| Hy-MT2 1.8B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 1 | off | sampled (T 0.7, top-p 0.6, top-k 20) | 100% |
| Hy-MT2 7B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | sampled (T 0.7, top-p 0.6, top-k 20) | 100% |
| Hy-MT2 30B-A3B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 1 | off | sampled (T 0.7, top-p 1.0, top-k off) | 100% |
| Hy-MT3 1.8B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | sampled (T 0.7, top-p 0.6, top-k 20) | 100% |
| Hy-MT3 7B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | sampled (T 0.7, top-p 0.6, top-k 20) | 100% |
| Hy-MT3 30B-A3B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 1 | off | sampled (T 0.7, top-p 1.0, top-k off) | 99.97% (1 timeout) |
| PLaMo 3 Translate 0.8B | local | llama.cpp, Q4_K_M | 16 | Brazilian Portuguese | 1 / 1 | 4 | off | greedy | 99.9% (2 failed) |
| PLaMo 3 Translate 2B | local | llama.cpp, Q4_K_M | 16 | Brazilian Portuguese | 1 / 1 | 1 | off | greedy | 100% |
| PLaMo 3 Translate 8B | local | llama.cpp, Q4_K_M | 16 | Brazilian Portuguese | 1 / 1 | 1 | off | greedy | 100% |
| PLaMo 3 Translate 31B | local | llama.cpp, Q4_K_M | 16 | Brazilian Portuguese | 1 / 1 | 3 | off | greedy | 99.97% (1 failed) |
| Index-Translate 2B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 1 | off | greedy | 100% |
| Index-Translate 9B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | greedy | 99.9% (3 failed) |
| Index-Translate 35B-A3B preview | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 2 | off | greedy | 100% |
| TranslateGemma 4B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | greedy | 100% |
| TranslateGemma 12B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 1 | off | greedy | 100% |
| TranslateGemma 27B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | greedy | 100% |
| Gemma 4 E2B IT | local | llama.cpp, Q4_0 | 18 | — | 1 / 1 | 1 | off | sampled (T 1.0, top-p 0.95, top-k 64) | 100% |
| Gemma 4 E4B IT | local | llama.cpp, Q4_0 | 18 | — | 1 / 1 | 4 | off | sampled (T 1.0, top-p 0.95, top-k 64) | 100% |
| Gemma 4 12B IT | local | llama.cpp, Q4_0 | 18 | — | 1 / 1 | 1 | off | sampled (T 1.0, top-p 0.95, top-k 64) | 100% |
| Gemma 4 31B IT | local | llama.cpp, Q4_0 | 18 | — | 1 / 1 | 2 | off | sampled (T 1.0, top-p 0.95, top-k 64) | 99.9% (2 failed) |
| Qwen3.5 2B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 1 | off | sampled (T 0.7, top-p 0.8, top-k 20) | 100% |
| Qwen3.5 4B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | sampled (T 0.7, top-p 0.8, top-k 20) | 100% |
| Qwen3.5 9B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | sampled (T 0.7, top-p 0.8, top-k 20) | 100% |
| Qwen3.5 27B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | sampled (T 0.7, top-p 0.8, top-k 20) | 100% |
| Seed-X-PPO 7B | local | llama.cpp, Q4_K_M | 18 | — | 1 / 1 | 4 | off | greedy | 99.9% (3 failed) |
| EuroLLM-Instruct-2512 22B | local | llama.cpp, Q4_K_M | 16 | Indonesian | 1 / 1 | 2 | off | greedy | 99.8% (7 failed) |
| Qwen-MT-Lumen | local | MLX, 4-bit | 5 (sentences 5, passages 6) | see note | 1 / 1 | 1 | off | greedy | 100% |
| Apple Intelligence on-device model (Foundation Models) | local | Apple FoundationModels framework | 14 | Arabic, Indonesian | 1 / 1 | 1 | off | greedy | 92.8% (223 failed) |
| Apple Intelligence on-device model (Foundation Models, permissive guardrails) | local | Apple FoundationModels framework | 14 | Arabic, Indonesian | 1 / 1 | 1 | off | greedy | 100% |
| Apple Translation framework (on-device) | local | Apple Translation framework | 18 | — | 1 / 1 | 1 | off | framework (highFidelity) | 100% |
| GPT-6.3 Astra | cloud | Codex CLI 0.177.3 | 18 | — | 25 / 5 | 1 | medium | service default | 100% |
| GPT-6.2 Sol | cloud | Codex CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| GPT-6.1 Terra | cloud | Codex CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| GPT-6 Luna | cloud | Codex CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Claude Fable 5.2 | cloud | Claude Code | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Claude Opus 5.5 | cloud | Claude Code | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Claude Sonnet 5.5 | cloud | Claude Code | 18 | — | 25 / 5 | — | medium | service default | 99.4% (25 failed) |
| Claude Haiku 5.5 | cloud | Claude Code | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Gemini 4 Argon | cloud | Antigravity CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Gemini 4 Neon | cloud | Antigravity CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Gemini 4 Hydrogen | cloud | Antigravity CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| Gemini 3.8 Flash | cloud | Antigravity CLI | 18 | — | 25 / 5 | — | medium | service default | 100% |
| DeepL API | cloud | DeepL API | 18 | — | 25 / 5 | — | none | none (translation API) | 100% |

Items per request: sentences / passages. Concurrent requests: how many requests ran at once during quality measurement. Completion: items with a scored translation, of those attempted. Qwen-MT-Lumen: English to Korean, German, Indonesian, Japanese and Simplified Chinese, and English to Arabic on passages only (the Egyptian locale of WMT24++); every other direction is unsupported.

## Limitations

- **No human ratings.** Reliability and hard cases are graded by language models. Claude Fable 5.2 and Claude Sonnet 5.5 are also ranked systems.
- **Local and cloud systems ran under different conditions.** Local models got one item per request at 4-bit quantization. Cloud models got batches at medium reasoning effort.
- **One machine.** All speed and memory figures come from one Apple M6 with 32 GiB.
- **A small test set.** 200 sentences and 20 passages per direction separate systems over all 18 directions, but often not within one direction. The judge sample of 8 items per direction and text type is too small for results by direction.
- **Passages differ by direction.** In twelve directions most passages are speech transcripts, so a difference between directions can reflect genre as well as language.
- **Into English, the sentence sources are translations.** They are NTREX's human translations of English news, and the English original is the reference.
- **Public test sets.** The benchmark does not check whether a model was trained on them.
- **Outputs are published as they were scored.** A few contain the model's own notes or reasoning next to the translation.
- **The Overall score is one weighting.** Its three parts count equally. Another weighting would order the systems differently. Because its hard-cases part rests on 208 items, two systems a point or two apart are not separated.
