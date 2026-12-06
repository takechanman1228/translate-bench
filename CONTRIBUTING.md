# Contributing

- **Suggest a model, report a wrong number or ask a question:** [open an issue](https://github.com/takechanman1228/translate-bench/issues). For a wrong number, give the system, the metric and how to reproduce the difference.
- **Code:** install with `python -m pip install -e '.[dev]'` (Python 3.11 or 3.12) and run `make check` before opening a pull request. CI runs the same checks.

Never put logs, local paths or credentials in a commit, an issue or a pull request. Test texts and model outputs belong only in the generated files (`datasets/texts.jsonl`, `results/translations/` and `results/hard-cases/`); keep your own runs in `private/`, which Git ignores. If you find a credential or a local path in the repository, report it through GitHub's private vulnerability reporting instead of a public issue.
