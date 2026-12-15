# Contributing to Dundie Voice Assistant Backend

## Development Setup

```bash
# Clone and install
git clone https://github.com/Victor1890/dundie-v1.git
cd dundie-v1/backend
./setup.sh              # Linux/macOS

# Install dev dependencies
uv sync --extra dev
pre-commit install
```

## Running Tests

```bash
pytest   # mocked, no GPU, no model server
```

## Code Style

- **Linting:** `ruff check . && ruff format .`
- **Type checking:** `mypy app`
- **Docstrings:** Google style (Args/Returns/Yields sections)
- **Logging:** `logging.getLogger(__name__)` per module, never `print()`
- **Commit messages:** [Conventional Commits](https://www.conventionalcommits.org/) — `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `build:`, `test:`

## Pull Request Process

1. Branch from `main`
2. Keep PRs focused — one logical change per PR
3. Run `ruff check . && ruff format . && mypy app` before pushing
4. Add tests for new features (mocked unit tests preferred)
5. Update `AGENTS.md` if your change affects architecture or conventions

## Architecture

See `AGENTS.md` for full codebase context, including the call path and known landmines.

Key rule: **one call at a time; the model server holds it.**

## Reporting Issues

Open a GitHub issue with:
- Steps to reproduce
- Expected vs actual behavior
- Relevant logs (server stdout/stderr)
