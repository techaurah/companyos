# Development guide

## Setup

```bash
git clone https://github.com/techaurah/deptos.git
cd deptos
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

92 tests should pass, offline, in a couple of seconds. The suite
runs on the fake model and in-memory persistence; if a test needs a
network or a key, that is a bug in the test.

## Layout

The map is in [architecture.md](architecture.md) section C. The
short version: `state/` is the contract everything hangs off,
`graph/` is the company, `departments/` is the workforce,
`approvals/` is the law, and `api/`, `scheduler/`, `models/`,
`memory/`, `observability/`, and `tools/` are the surfaces around
them.

## The department contract

Every department subgraph has the same internal shape:

```text
lead_plan -> execute -> (approval proposal) -> dept_report
```

and returns the same `DeptResult` dict: `status`, `result_summary`,
`artifact_ids`, `artifacts`, `approval_request`, `cost_usd`,
`failures`. Departments receive a private `DeptState` (task, context,
drafts, sources, scratch) and never write company state directly;
their results merge through the reducers in `state/reducers.py`.

Rules that keep the system honest:

- Control flow is deterministic code. The model drafts text inside
  steps; budgets, policies, routing, and accounting never depend on
  parsing free text.
- A department may propose at most one approval per result, and the
  gate lives in the company graph, never inside a department.
- Failures are reported as structured failure records with a bucket
  (transient, permanent, needs_human, fatal), never swallowed.

## Adding a department

1. Create `src/deptos/departments/<name>/` with `dept.py`,
   `graph.py`, and `prompts.py`, building on `departments/base.py`.
2. Register the department in the company graph's dispatch routing
   (`graph/routing.py`) and give it a `DepartmentState` entry.
3. If it can take a risky action, route that action through the
   policy table in `approvals/policies.py`. Do not invent a private
   gate.
4. Add unit tests next to the existing department tests in
   `tests/unit/` (one file per department is the house pattern) and
   cover it in the real-departments integration test if it joins the
   demo mission.
5. Document it in [departments.md](departments.md).

## Adding a model provider

Implement the `CompanyModel` protocol (defined in
`models/registry.py`: one `respond(role, prompt)` surface), register
it in the same registry with its tier, and read its key from the
environment. Nothing else
changes: departments, gates, and accounting are model-agnostic, and
the fake model stays the default for tests.

## Adding a tool

Tools live in `tools/` behind small interfaces (web, files,
publishing, code). A real integration replaces a v1 safe default
behind the same interface, and any tool that can spend, publish,
send, deploy, or price must sit downstream of the approval gate.
That ordering is the project's core invariant; PRs that bypass it
will be asked to rework.

## Testing

- Unit tests per module in `tests/unit/`, integration tests for the
  full missions in `tests/integration/`.
- The demo mission (`examples/first_mission.py`) is a test too: if
  it stops running offline end to end, the build is broken.
- Name pre-existing failures honestly in your PR if you find any;
  never adjust a test to hide a regression.

## Style

- Type hints on public functions; Pydantic records for anything that
  crosses a graph boundary.
- No credentials, real company data, or real channel identifiers in
  code, tests, or examples.
- Prose (docs, prompts, README) uses plain language and no em dashes.
