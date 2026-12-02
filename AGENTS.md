# Build your own coding agent

Teaching code. Twelve modules, each a single `agent.py` that adds one idea to the agent loop.

## Commands
- `make setup` installs the packages with uv and makes `.env` from `env.example`.
- `make 01-agent-loop` (or any module folder name) runs one module. `make run` runs 01.
- `make test` runs the offline tests in `tests.py`. A fake `llm.chat` plays the model.
- `make check` runs `scripts/check.py`. It must print `check: 0 problems`.
- `make verify` runs `scripts/verify.py`, the paid proof on real models. It reads `scripts/verify.toml`.

## Layout
- `NN-name/agent.py` with `README.md`, `GUIDE.md` and `EXERCISES.md` beside it.
- `llm.py` is the only file that calls a model or names one. It is copied from the workshop kit. Do not edit it.
- `scripts/check.py`, `scripts/verify.py` and `.github/workflows/check.yml` also come from the kit.
- `skills/` holds the sample skills that module 05 loads.
- `docs/images/` holds the README picture.

## Rules
- Every module puts the repo root on `sys.path`, imports `llm` and runs its own loop on `llm.chat`.
- No model names, no `temperature`, no direct SDK calls outside `llm.py`.
- Plain English in every Markdown file: grade 6, short sentences, no em dashes.
- `env.example` lists every setting the code reads. Never commit `.env` or a key.
- Never break the first run: `make setup`, then `make run`.
