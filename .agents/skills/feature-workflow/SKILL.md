---
name: Feature & Bugfix Workflow
description: Use when building a new feature, fixing a bug, or implementing a planned change in this repo - covers the full loop from plan first, to exhaustive layered tests, version bump, tests/ruff verification, and semantic commits.
---

# Feature & Bugfix Workflow

The proven workflow for adding features and fixing bugs in **ManiPDF**.
Follow every phase in order; do not skip the plan, the tests, or the verification.
Pair with the `manipdf-maintainer` skill for ManiPDF's architecture, packaging,
efficiency, and UI design standards.

## Phase 1 — Plan before code

1. **Research the actual source first.** Read the relevant modules
   (`src/manipdf/core/`, `src/manipdf/cli/main.py`, `src/manipdf/gui/main.py`,
   `src/manipdf/gui/widgets/`, `pyproject.toml`, and `docs/plans/DISTRIBUTION_PHASES_PLAN.md`)
   before proposing anything.
2. **Never hallucinate CLI commands, flags, or defaults.** Every claim in the
   plan or docs must be grounded in the real source. If the code and the docs
   disagree, the code wins — document actual behavior.
3. Write the plan as a doc when the change is non-trivial
   (e.g. `docs/plans/<feature-plan>.md`): inventory each finding/fix with a
   clear scope, acceptance criteria, and the file/line it lives in.
4. Present the plan for approval before implementing.

## Phase 2 — Branch

- Never commit directly to `main`.
- Name the branch in ManiPDF's semantic style: `<type>/<semantic-description>`,
  e.g. `fix/gui-layout-widgets-theme-selector`, `feat/pyinstaller-gui-cli-bundle`.

## Phase 3 — Implement + tests to the limits

Write the fix, then push test coverage across ManiPDF's 3-tier test pyramid
(never place loose test files in the root `tests/` directory):

- **Unit tests (`tests/unit/`)** — pure core logic, widgets, runtime/path
  helpers, spies/mocks proving guards fire, plus real-run counterparts so a
  broken guard cannot hide behind a stub.
- **Integration tests (`tests/integration/`)** — real Typer `CliRunner` wiring,
  `MainWindow` layout/QSS/bounds checks, and packaging config checks using
  isolated `tmp_path` fixtures from `tests/conftest.py`.
- **E2E tests (`tests/e2e/`)** — real subprocess CLI runs, real `QThreadPool`
  GUI-to-core workflows, and frozen bundle smoke tests (`skipif` when unbuilt).
- **Non-vacuity guards** — assert the test actually did work
  (e.g. output file exists, starts with `b"%PDF-"`, expected page count/text
  via `fitz.open(...)`), so a silently-skipped operation cannot pass.
- **Control tests** — a negative/control case proving the test setup itself
  would catch a regression (e.g. missing input file, invalid page interval,
  busy-guard rejection).

Test file naming: one focused file per concern inside its tier, e.g.
`tests/unit/test_<module>.py`, `tests/integration/test_<feature>.py`,
`tests/e2e/test_<workflow>_e2e.py`.

## Phase 4 — Version bump (if the branch ships a release)

Bump **everywhere** in the branch, not just one file:

- `pyproject.toml`, `src/manipdf/core/version.py` (`VERSION`), `uv.lock`,
  `tests/unit/test_version.py`, `docs/CHANGELOG.md` (new section with date),
  and any plan doc referencing the version or branch.

## Phase 5 — Verify before every commit

```powershell
$env:PYTHONUTF8 = "1"
uv run ruff check .          # zero new errors
uv run mypy src/             # strict typing clean
uv run pytest -v             # all green
```

- `PYTHONUTF8=1` is required on Windows (`cp1252` console breaks Rich/emoji
  output otherwise).
- Ruff baseline must stay at zero new errors — fix new violations in the same
  change that introduces them.
- If a lint fix touches tests, re-run the suite: autofixers can remove an
  assignment whose right-hand side had side effects.

## Phase 6 — Semantic commits, never one bulk dump

Split work into commits by meaning, each with a good one-line subject and a
body explaining *why*:

- `feat(scope): ...` — new features
- `fix(scope): ...` — behavior fixes
- `test(...)` / `fix(test): ...` — test additions and test corrections
- `docs(...): ...` — documentation
- `style: ...` / `chore(lint): ...` — lint and formatting
- `refactor(scope): ...` — structural changes with no behavior change
- `chore(release): ...` — release/version bumps as their own commit

Never `git add -A` everything into one commit. Stage file by file
(`git add <path>`) and commit each semantic unit separately. Write the commit
body: what changed and why it is safe (e.g. "no control-flow or exit-code
changes", "full suite re-run: N passed").
