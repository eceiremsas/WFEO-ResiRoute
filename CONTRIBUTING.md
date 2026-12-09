# Contributing to ResiRoute

This document defines the engineering conventions of the project. All contributions are expected
to follow them.

## 1. Branching model

The repository follows a Git Flow branching model.

| Branch            | Purpose                                                        | Created from | Merged into        |
|-------------------|----------------------------------------------------------------|--------------|--------------------|
| `main`            | Released, tagged, production-quality code only                 | —            | —                  |
| `develop`         | Integration branch for the next release                        | `main`       | `release/*`        |
| `feature/<topic>` | One coherent capability (e.g. `feature/flood-model`)           | `develop`    | `develop`          |
| `docs/<topic>`    | Documentation-only work                                        | `develop`    | `develop`          |
| `release/<x.y.z>` | Release stabilisation (version, changelog)                     | `develop`    | `main` + `develop` |
| `hotfix/<topic>`  | Urgent fix of a released version                               | `main`       | `main` + `develop` |

Rules:

* Every merge into `develop` or `main` uses `--no-ff` so that each capability remains visible as a
  unit in the history.
* Every release on `main` is tagged with an annotated semantic version tag (`vX.Y.Z`).
* Direct commits to `main` and `develop` are not permitted.

## 2. Commit messages

Commits follow the [Conventional Commits 1.0.0](https://www.conventionalcommits.org/) specification:

```
<type>(<scope>): <imperative summary, max. 72 characters>

<body: what and why, wrapped at 72 characters>
```

Allowed types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`.
Typical scopes: `core`, `flood`, `hazards`, `network`, `access`, `decision`, `dissemination`,
`wallet`, `validation`, `api`, `web`, `cli`.

Each commit must leave the test suite green.

## 3. Quality gates

```
python -m pytest
python -m ruff check src tests scripts
```

Both commands are executed by the continuous integration workflow in `.github/workflows/ci.yml`.
Ruff is pinned in the `dev` extra (`ruff==0.17.6` in `pyproject.toml`), so a local run and CI
apply the same rules; raise the pin in its own commit.

## 4. Data labelling policy

Every value produced by the system carries a provenance label: `measured`, `simulated`,
`synthetic` or `estimate` (`resiroute.provenance.Provenance`). Documentation of input data may
also use `reported` and `assumption`; the vocabulary is defined once in
[docs/DATA_AND_LIMITATIONS.md](docs/DATA_AND_LIMITATIONS.md). Synthetic data (team positions,
card taps, demo network) must never be presented as observed data.

## 5. Live demo and screenshots

The dashboard on GitHub Pages runs on a snapshot of the engine's output. When a change alters
results, regenerate it so that the repository copy and the live demo agree. The Pages workflow
(`.github/workflows/pages.yml`) rebuilds it, but deploys only after the CI workflow has passed on
a push to `main`; a manual run (*workflow_dispatch*) lints and tests first, because CI did not run
for it:

```
resiroute static-demo
```

README screenshots are captured, not drawn. With a static server on port 8010:

```
python -m http.server 8010 --directory src/resiroute/web
node scripts/capture-screenshots.mjs "<path to chrome>"
```
