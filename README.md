# Translate Bench

A benchmark of machine translation for local models and cloud services. It compares translation quality on shared test items and measures speed and memory for local systems.

**[Open the leaderboard](https://translatebench.com/)** to see all results and filter them by language.

[Read the benchmark write-up on Towards Data Science](https://towardsdatascience.com/i-tested-40-translation-systems-local-llms-kept-up-until-the-hard-cases/).

## How does model size affect translation quality?

![COMET-22 versus total parameters for seven local model families. Hy-MT3 rises from 84.34 at 1.8B to 85.20 at 7B and levels off at 85.15 at 30B-A3B.](docs/model-size-vs-comet.png)

Hy-MT3 scored nearly the same on COMET-22 at 7B and 30B-A3B. At all three sizes, Hy-MT2 had a higher COMET-22 score and Hy-MT3 had a higher error-free rate and [Overall score](#how-quality-is-scored).

Compare the two generations at [1.8B](https://translatebench.com/#compare?sys=hy-mt2-1.8b%2Chy-mt3-1.8b), [7B](https://translatebench.com/#compare?sys=hy-mt2-7b%2Chy-mt3-7b) or [30B-A3B](https://translatebench.com/#compare?sys=hy-mt2-30b-a3b%2Chy-mt3-30b-a3b).

The horizontal axis shows [total parameters](results/systems.json) on a log scale. This can differ from the model label. For example, Gemma 4 E2B has 5.12 billion parameters. Each point shows [COMET-22 × 100](results/summary.json) over 18 translation directions, or 16 for PLaMo 3 Translate. The dotted line marks DeepL API.

## What was measured

- The **43 systems on the leaderboard** include 30 local configurations (including Gemma, Qwen, TranslateGemma, Index-Translate, PLaMo, Hy-MT2, Hy-MT3 and Apple Intelligence) and 13 cloud services (GPT, Claude, Gemini and DeepL). 42 systems have an Overall score.
- The **18 translation directions** pair English with Japanese, Simplified Chinese, Spanish, Korean, French, German, Brazilian Portuguese, Arabic and Indonesian in both directions.
- The **3,960 standard items** include 200 news sentences (NTREX-128) and 20 longer passages (WMT) per direction. A separate set contains **208 hard cases** from the Last Translation Benchmark.
- Local systems ran on one **Apple M6 with 32 GiB of memory**. Downloadable models used 4-bit weights.

## How quality is scored

| Score | Question it answers | How it is measured |
| --- | --- | --- |
| **Standard** (COMET-22) | Is the translation close to a human translation? | A learned metric compares each output with a reference translation. |
| **Reliability** (Error-free) | How often is the translation free of errors? | Two LLM judges, Claude Fable 5.2 and GPT-6.2 Astra, mark errors. The score is the share of translations with none. |
| **Hard cases** | Does it handle texts that need cultural knowledge or careful reading? | The share of 208 hard items that meet all their handwritten rules. |
| **Overall** | Which system is best in general? | The mean of the three scores above, from 0 to 100. |

Speed and peak memory are reported for local models. [Methodology](docs/methodology.md) explains each score, how every system was run, and the limits of the benchmark.

![Overall scores for the 42 ranked systems, local in blue and cloud in orange](docs/overall.svg)

## Check the numbers

You need Python 3.11 or 3.12. No GPU, API key or download of test data is needed.

```sh
git clone https://github.com/takechanman1228/translate-bench.git && cd translate-bench
python -m pip install -e .
translate-bench verify          # recompute every score and ranking from the per-item results
translate-bench leaderboard     # print the table
```

## Evaluate your own model

`evaluate` works with any OpenAI-compatible endpoint, such as llama-server, Ollama, LM Studio, vLLM or a hosted API. It sends the test texts to the endpoint you choose.

```sh
python -m pip install -e '.[comet]'
translate-bench prepare         # download the test sets and check their hashes
translate-bench evaluate --model my-model --base-url http://127.0.0.1:8080/v1 \
    --metrics chrf,comet22 --out private/runs/my-model
```

This gives your model's COMET-22 and chrF++ and its rank among the listed systems. It does not give an Overall score, because that also needs the two LLM judges and the hard cases. [Reproduce](docs/reproduce.md) has every step, including how to rerun a published system with its exact settings.

## What is in this repository

| Path | Content |
| --- | --- |
| [`results/overall.json`](results/overall.json) | The Overall score and its three parts for every system |
| [`results/systems.json`](results/systems.json) | Every system: weights, revision, prompt and settings |
| [`results/translations/`](results/translations/) | What each system wrote for each item |
| [`results/scores/`](results/scores/) | Per-item COMET-22, MetricX-24 and chrF++ scores |
| [`results/judges/`](results/judges/) | The LLM judges' decisions per item |
| [`results/hard-cases/`](results/hard-cases/) | The hard cases with their rules, each system's translation, and pass or fail |
| [`results/speed.json`](results/speed.json) | Speed and memory of the local systems |
| [`datasets/texts.jsonl`](datasets/texts.jsonl) | The source text and the reference translation of each item |
| [`datasets/`](datasets/) | Where each item comes from and how it was selected |
| [`translate_bench/`](translate_bench/) | The command-line tool |
| [`site/`](site/) | The leaderboard page |

Every file uses the same item ids, so you can put a source text, its reference, each system's translation and the scores side by side. The texts of 60 passages (Japanese, Chinese and Spanish into English, from older WMT test sets) are not included; their scores are.

## Feedback

To suggest a model, report a wrong number or ask a question, please [open an issue](https://github.com/takechanman1228/translate-bench/issues). See [CONTRIBUTING.md](CONTRIBUTING.md) before sending code.

## Citation

takechanman1228 (2026). *Translate Bench v0.1: a benchmark of machine translation for local models and cloud services.* https://github.com/takechanman1228/translate-bench

Machine-readable: [CITATION.cff](CITATION.cff)

## Licences

- **Code:** Apache-2.0 ([LICENSE](LICENSE)).
- **Results and figures:** CC BY 4.0.
- **Test texts and translations:** the licence of the test set they come from (CC BY-SA 4.0, Apache-2.0 or CC BY 4.0). They are for evaluation, not for training models.
- **Model weights and services:** their own terms.

Details are in [LICENSES.md](LICENSES.md).
