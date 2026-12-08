# Contributing

This started as a solo portfolio project, but pull requests are welcome.

## Setup

```bash
pip install -r requirements-dev.txt
```

## Before opening a PR

```bash
ruff check .      # lint
mypy              # types
pytest -v         # tests
```

## Guidelines

- Keep `sea_level_predictor.py` and `main.py` (the original freeCodeCamp
  certification solution) unchanged — new analysis belongs in `src/`.
- New functions get type hints and a docstring.
- New behavior gets a test in `tests/`.
- Prefer small, focused PRs over large ones.
