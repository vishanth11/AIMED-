# AIMED Frontend

React/Vite frontend connected to the AIMED Python backend in the repository root. Discovery and evidence read the original saved Phase 1, Phase 2, and newer AIMED results with their provenance labels. The Lab calls the standalone synthetic AIMED solver; it does not claim to simulate an unvalidated device design.

## Delivery inventory

| Module | Implementation |
|---|---|
| Overview and command center | Cinematic SVG architecture preview, research navigation, service and experiment status |
| Device library and explorer | Searchable local schematic, selectable regions, exploded layers, visibility, pan, zoom and fit |
| Virtual lab | Validated operating point form, explicit live benchmark execution, time and channel selectors, dirty configuration indicator |
| Studio, Add Design and My Designs | Local editable 2D rectangular regions, position and size controls, material/doping/terminal annotations, undo/redo, versioned browser drafts, copy, rename, delete and export |
| Materials and physics | Explicit catalog gap and conceptual coupling diagram |
| Discovery | Opt-in recorded synthetic evidence, KaTeX equations, recovered and missing support, coefficient errors |
| Comparison and reliability | Held-out error metrics and traces, profile intervals, intervention narrowing and constraint evidence |
| Experiments and reports | Passive replays, IndexedDB run archive with submitted inputs, timestamp, version and full solver response, reference-run comparisons, JSON exports |
| Judge Mode | Seven guided scenes with manual advancement. Users explicitly launch computations and load archived evidence |

The active solver uses a nondimensional synthetic domain with no device design ID. The archive records that absence as null. The MOSFET illustration has no calibrated physical dimensions. Engineering drafts are local sketches and cannot enter this solver. Server-backed design operations, CAD imports, calibrated uncertainty and new discovery training require additional API support. See [the endpoint map](../docs/AIMED_API_ENDPOINT_MAPPING.md).

## Project structure

- src/main.tsx — shell, routing, guided demonstration and workspace pages
- src/Home.tsx, src/style.css — landing composition and responsive design
- src/Device.tsx, src/Lab.tsx — interactive schematic, simulation form and field viewer
- src/Studio.tsx — local design manager and editor
- src/Research.tsx — lazy-loaded evidence workstations
- src/api.ts, src/contracts.ts — service client and typed research payloads
- src/archive.ts, src/RunComparison.tsx — persisted solver outputs and sensitivity comparison
- tests/verify.mjs — live Playwright workflows
- docs/AIMED_API_ENDPOINT_MAPPING.md — frontend routes and saved-result provenance

## Build and verify

```powershell
npm.cmd run build
npm.cmd test
```

Build runs TypeScript and Vite. Tests require the dev server, local Chrome and the AIMED API. They exercise saved-result provenance, evidence routes, the live solver, run replay and the local design editor.

Core versions at delivery: React and React DOM 19.3.1, TypeScript 7.1.2, Vite 8.4.4, React Router 7.18.8, TanStack Query 5.108.8, Zod 4.6.7, KaTeX 0.19.1, Lucide React 1.94.0 and Playwright 1.66.1. The lockfile pins the dependency tree.

## Run locally

Install Python 3.12 and a supported Node.js LTS release (Node.js/npm must be available on `PATH`). From a fresh clone, run once in PowerShell:

```powershell
Set-Location C:\path\to\AIMED-
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[api,ml,app,test]"
Set-Location .\aimed-frontend
npm.cmd ci
Set-Location ..
.\start-aimed.ps1
```

The launcher starts the Python API, the existing Streamlit app, and Vite. It uses the system Node.js/npm installation and the checked-in lockfile; it does not depend on a Node executable stored in the repository. Open the presentation directly at **http://127.0.0.1:5173/#/discovery**. To start only the API and React frontend, run these in separate PowerShell windows:

```powershell
# Repository root
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

```powershell
# aimed-frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

The Vite development proxy forwards `/aimed-api` to `VITE_AIMED_API_BASE_URL` (default `http://127.0.0.1:8000`). For a production build, set that variable to the deployed API origin before `npm.cmd run build`.

`npm.cmd run build` checks TypeScript and creates the Vite build. `npm.cmd test` runs the Playwright workflow and requires Chrome plus the API and frontend services.
