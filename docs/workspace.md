# SponsorGraph workspace

[Open the InnovateATL workspace](https://sponsorgraph-workspace.vercel.app/).

The workspace opens on research planning. The baseline is the reviewed InnovateATL snapshot dated November 30, 2026, with 25 prospects, 176 accepted claims and 60 distinct source documents. Cash eligibility consists of 22 unknown and 3 ineligible prospects. In-kind eligibility is unknown for all 25.

## Interface

| View | Analytical interaction |
| --- | --- |
| Research planner | Set separate fit and eligibility minute budgets, choose a support mode and cutoff, and compare strategies on the same catalog. Inspect distinct targets, task base time, and one-time setup per budget. |
| Overview | Review evidence coverage, mode-specific eligibility, snapshot limitations, and top-five membership bounds. |
| Prospects | Filter and sort the register. Select a prospect to inspect reviewer utility ranges, missing evidence, eligibility routes, prior-event links, and original source citations. |
| Evidence graph | Filter the actual typed relationship graph. Select a node or edge, highlight documented event paths, or use the relationship list for a keyboard-friendly alternative. Pan by dragging the graph background or using arrow keys while the graph stage is focused. |
| Uncertainty | Change the top-k cutoff and compare the full utility box against a selected joint scenario with selected cells fixed at their low, center, or high values. View Python-computed collective-only witnesses and separate exact rank bounds for each scenario. |

The visual references were Linear's triage navigation and split-view evidence detail, Obsidian's graph filtering and neighborhood exploration, Observable Plot's directly labeled marks, and Vercel Analytics' hierarchy of metrics and detail panels. The resulting identity uses a warm, low-contrast shell around crisp analytical surfaces, with deep teal for emphasis, amber for unknowns and hypothetical states, and explicit labels on evidence states. The visual references informed layout and hierarchy. SponsorGraph has original artwork and chart styling. [Linear](https://linear.app/now/cx-in-linear) · [Obsidian](https://obsidian.md/help/plugins/graph) · [Observable](https://observablehq.github.io/framework/lib/plot) · [Vercel Analytics](https://vercel.com/docs/analytics/using-web-analytics) · [Unslop design guidance](https://github.com/heydamir/unslop)

## Architecture

The application serves HTML, CSS and native JavaScript modules from `public/`. A single read-only Python Vercel Function serves the snapshot projection, selected uncertainty scenarios and budget comparisons. It reads the versioned pilot and invokes the existing SponsorGraph and pinned RankLab modules directly. JavaScript filters and sorts rows, positions graph nodes for display, and renders the results. Authoritative rank bounds and plan computations run in Python. Playwright compares HTTP responses and rendered values against independent calls to the existing Python CLI, covering ties, eligibility, shared setup, and overlapping targets.

There is no client-side optimization engine to keep in sync. The function uses an allowlisted public projection and accepts enumerated, bounded parameters. The browser sends budget, support mode, top-k and preset settings. Applicant details and ledger review metadata stay outside the response. The interface requires no sign-in, secret, external AI service or database. [Python runtime](https://vercel.com/docs/functions/runtimes/python)

Vercel deployed the source files directly because linking this GitHub repository returned an integration requirement. A future deployment can send source again or use an installed Vercel GitHub integration. The shorter requested hostname was already allocated to another deployment. The production hostname is `sponsorgraph-workspace.vercel.app`.

## Reproduce locally

```sh
python -m pip install '.[dev]'
npm ci
npx playwright install --with-deps chromium firefox webkit
python scripts/serve_workspace.py
```

Open `http://127.0.0.1:4173`. The test runner can start the Python server itself.

```sh
python -m pytest
npm run test:browser
```

Use `WORKSPACE_URL` to point browser tests at a deployment. Use `PYTHON` to select the interpreter with the engine installed. Capturing screenshots also requires Pillow in the screenshot interpreter. With the local server running, use `npm run screenshots`. The desktop and mobile entry views are captured at 2× pixel density and saved as lossless WebP. Set `SCREENSHOT_PYTHON` to choose the Pillow interpreter.

## Verified results

GitHub Actions passed the original 120 Python tests on Python 3.10, 3.12, and 3.13. The browser job passed six Playwright tests each in Chromium, Firefox, and WebKit, including the mobile layout and automated Axe checks. Production smoke checks inspected the public snapshot, recomputed a non-default in-kind budget, and loaded a joint uncertainty scenario. [GitHub Actions run](https://github.com/soumithkondamadugula/sponsorgraph/actions/runs/46565241906)

## Interpretation and limitations

- The workspace analyzes one fixed snapshot and a fixed task catalog with hypothetical costs. Each budget accepts 0–600 minutes. In-kind and cash use the same fit utilities with distinct eligibility gates.
- The rank extrema for different candidates can require different realizations. Each joint preset fixes a documented group at one common endpoint setting. The collective-only witness can use a different combination within the group. The UI offers exact interval analysis, while probabilistic weight simulation remains available through the Python CLI.
- The stored Phase 3 comparison uses twelve hypothetical resolution worlds and treats each completed task as fully resolving its targets. Its displayed means summarize those worlds. Neither estimated time nor score coverage establishes actual time savings, outreach authorization, or sponsorship outcomes.
- Confirmed eligibility requires applicant-specific evidence. Planner tasks and uncertainty scenarios are read-only analysis and leave the ledger untouched.
