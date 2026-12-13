# Reproduce

Run the commands from the checkout with Python 3.11 or 3.12. Each command lists its options with `--help`.

## Verify

`verify` recomputes the summary, rankings, intervals and judge aggregates from the item rows, the hard-case pass rates and intervals from their verdict rows, and the Overall score from those summaries, offline.

```sh
python -m pip install -e .
translate-bench verify
```

Speed, memory and cloud outputs cannot be recomputed from the published rows.

`verify` includes archived measurements. The [listing rules](../translate_bench/listing.py) determine which systems appear in the chart and current rankings.

`leaderboard` prints the table, ranked by the Overall score. Use `--metric` to rank by another measure. For metrics computed from individual items, `--pairs` selects language pairs and `--view` selects text types.

```sh
translate-bench leaderboard                          # Overall score, with COMET-22, error-free and hard cases
translate-bench leaderboard --metric comet22 --pairs en-ja
```

## Rebuild the charts

Run `python -m pip install -e '.[figures]'` and then `make figures` from the repository root. This rebuilds the [size comparison](model-size-vs-comet.png) and [Overall ranking](overall.svg) from the published files. The size comparison uses `parameters` from the registry and `comet22.overall_measured` from the summary, multiplied by 100. Each line connects the measured sizes of one family.

## Prepare

`prepare` downloads the test sets from their publishers, checks them against the published hashes and writes `private/inputs/`.

```sh
translate-bench prepare                  # --pairs en-ja,en-de for some language pairs only
```

## Run

`run` translates the inputs through an OpenAI-compatible endpoint, one item per request, and resumes where it stopped.

```sh
translate-bench run --model my-model --base-url http://127.0.0.1:8080/v1 --out private/runs/my-model
```

| Server | Base URL | `--model` |
| --- | --- | --- |
| llama-server | `http://127.0.0.1:8080/v1` | any name |
| Ollama | `http://127.0.0.1:11434/v1` | the model tag, for example `qwen3:8b` |
| LM Studio | `http://127.0.0.1:1234/v1` | the model identifier LM Studio shows |
| vLLM | `http://127.0.0.1:8000/v1` | the served model name |
| A hosted API | the provider's base URL | the provider's model id |

- **Hosted API.** `--api-key-env VAR` names the environment variable that holds the key, which is never written to a file.
- **Rejected fields.** `--seed none`, `--temperature none` and `--max-tokens none` leave a field out, and `--extra-body JSON` adds others.
- **Thinking models.** Turn thinking off as the benchmark did, for example `--extra-body '{"chat_template_kwargs": {"enable_thinking": false}}'`.
- **Loading.** Ollama and LM Studio load a model on its first request, so send one item with `--limit 1` to a scratch directory first.
- **Parallel requests.** `--concurrency N` sends N requests at once.


## Score

`--predictions` takes a JSONL file with an `id` and a `translation` per line, so translations made another way can be scored too. `score` checks that the inputs are the benchmark's and writes per-item rows in the published format. `'.[metricx]'` adds MetricX-24.

```sh
python -m pip install -e '.[comet]'
translate-bench score --predictions private/runs/my-model/predictions.jsonl \
    --system-name my-model --metrics chrf,comet22 --out private/runs/my-model/score
```

## Compare

`compare` ranks the system among currently listed systems on the directions it covers, with paired intervals. You can name an archived system with `--against` for a direct comparison. Its score stays outside the ranking.

```sh
translate-bench compare --results private/runs/my-model/score    # --against SYSTEM_ID ... for other systems
```

## Evaluate

`evaluate` runs `run`, `score` and `compare` in one command.

```sh
translate-bench evaluate --model my-model --base-url http://127.0.0.1:8080/v1 \
    --metrics chrf,comet22 --out private/runs/my-model
```

## Judge

`judge` runs the [reliability](methodology.md#reliability) protocol on the fixed sample with a judge model you choose. Results are comparable only with those of the same judge model.

```sh
translate-bench judge --predictions private/runs/my-model/predictions.jsonl --system-name my-model \
    --judge-model judge-model --base-url https://api.example.com/v1 --api-key-env PROVIDER_API_KEY \
    --out private/judge/my-model
translate-bench compare --results private/runs/my-model/score --judge private/judge/my-model
```

`--against-predictions FILE` judges your outputs pairwise against another system's instead of counting errors.

## Example: a GGUF model with llama-server

The 26 GGUF models ran through llama-server.

```sh
llama-server -m my-model-Q4_K_M.gguf --host 127.0.0.1 --port 8080 -c 4096 -np 1 --jinja
```

For N parallel requests, start the server with `-np N -c $((4096 * N))` and pass `--concurrency N` to `run`. For the Hy-MT3 quality runs, use 4 for 1.8B and 7B and 1 for 30B-A3B.

Try a few items first. A partial run gets scores but no rank, and the first COMET-22 score downloads the checkpoint (about 2.3 GB).

```sh
translate-bench evaluate --model my-model --base-url http://127.0.0.1:8080/v1 \
    --pairs en-ja --limit 5 --metrics chrf,comet22 --out private/runs/my-model-smoke
```

The defaults are a generic instruction, temperature 0, at most 512 tokens, seed 42 and a 120-second deadline. To use a published prompt format, pass `--prompt-profile hy-mt`, `index-translate`, `plamo` or `translategemma`, or `--prompt-file FILE` with `{source}`, `{target}` and `{text}`.

## Rerun a published system

`--settings-from SYSTEM_ID` takes the system's prompt, decoding settings and deadline from [`results/systems.json`](../results/systems.json). Check the weight file against `weights.sha256` there first.

```sh
shasum -a 256 gemma-4-E4B-it-Q4_0.gguf
translate-bench run --model gemma-4-e4b-it --base-url http://127.0.0.1:8080/v1 \
    --settings-from gemma-4-e4b-it --concurrency 4 --out private/runs/gemma-4-e4b-it
translate-bench score --predictions private/runs/gemma-4-e4b-it/predictions.jsonl \
    --system-name gemma-4-e4b-it --metrics chrf,comet22 --out private/runs/gemma-4-e4b-it/score
translate-bench compare --results private/runs/gemma-4-e4b-it/score --against gemma-4-e4b-it
```

Systems that sample, such as Gemma 4, give close but not equal scores. `--settings-from` covers every llama-server system here except Seed-X-PPO 7B.
