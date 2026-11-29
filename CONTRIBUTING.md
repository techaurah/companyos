# Contributing to DeptOS

Thank you for considering a contribution. The highest-leverage
contributions to DeptOS are **real tool integrations behind the
existing interfaces** (a live search provider, a real publishing
target), **new department workflows**, and **docs and examples** that
make the system easier to run.

One rule outranks the rest: DeptOS's approval gates are the product.
Any contribution that lets a department spend, publish, send, deploy,
or change pricing without passing the gate contract in
`src/deptos/approvals/` will be asked to rework, however good the
code is.

## Development setup (under 10 minutes)

```bash
git clone https://github.com/techaurah/deptos
cd deptos
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python examples/first_mission.py
```

You should see 92 tests pass and the demo mission complete offline.
Python 3.11 or newer is required. Please do not add new runtime
dependencies without discussing it in an issue first.

## Ways to contribute

- **A real tool integration**: implement one of the interfaces in
  `src/deptos/tools/` (web, files, publishing, code) against a real
  service, keeping the v1 safe default available and the gate
  downstream rule intact.
- **A new department**: one package under
  `src/deptos/departments/`, following the contract in
  [docs/development.md](docs/development.md), with unit tests and a
  section in [docs/departments.md](docs/departments.md).
- **A department workflow**: a new SOP inside an existing department
  (a new report type for Finance, a new brief type for Research).
- **A model provider**: implement the `CompanyModel` protocol and
  register a tier, per the development guide.
- **Docs and examples**: a worked example for a different industry
  than the clinic demo is an excellent first contribution.

## Claiming an issue

Comment on the issue to claim it. Issues labelled `good first issue`
are scoped to one file or one example, have acceptance criteria
written in the issue, and need no credentials or paid services. If a
claimed issue goes quiet for two weeks, we may unassign it kindly so
someone else can pick it up.

## Pull request rules

- Link the issue in the PR description (`Closes #...`). PRs without
  a linked issue may be asked to open one first.
- Include test evidence: the command you ran and its result (the
  `pytest` summary, the demo output), not just "tested locally".
- Keep PRs small and focused: one department, one tool, one fix.
- CI must pass: install and the test suite run on every PR.
- If your change touches a gated action class, say so in the
  description and show the gate still stopping it in a test.

## Code style

- Type hints on all public functions; Pydantic records for anything
  crossing a graph boundary.
- Deterministic control flow: budgets, policies, routing, and
  accounting never depend on parsing model free text.
- No credentials, real company data, or real channel identifiers in
  code, tests, or examples.

## Response rhythm

Issues are triaged weekly at minimum. Pull requests get a first human
response within a few days. If something is quiet for longer than
that, a polite ping on the thread is welcome.

## Code of conduct

Participation is covered by our [Code of Conduct](CODE_OF_CONDUCT.md).
