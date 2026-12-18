# AIMED Virtual Semiconductor Lab

Independent React workstation for exploring a schematic 4H-SiC planar MOSFET and the available CouplingLab research backend.

## Start the frontend

From the mathathon fe workspace in PowerShell:

```powershell
cd .\aimed-frontend
npm.cmd ci
Copy-Item .env.example .env.local
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173. The separately running API is configured by VITE_AIMED_API_BASE_URL. The Streamlit interface and Python solver remain independent. VITE_AIMED_DEMO_MODE defaults to false. Loading a synthetic benchmark from a research page explicitly enables its display. Offline operation supports schematic inspection and local design editing.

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

The active solver uses a nondimensional synthetic domain with no device design ID. The archive records that absence as null. The MOSFET illustration has no calibrated physical dimensions. Engineering drafts are local sketches and cannot enter this solver. Server-backed design operations, CAD imports, calibrated uncertainty and new discovery training require additional API support. See [the integration map](docs/BACKEND_INTEGRATION_MAP.md).

## Project structure

- src/main.tsx — shell, routing, guided demonstration and workspace pages
- src/Home.tsx, src/style.css — landing composition and responsive design
- src/Device.tsx, src/Lab.tsx — interactive schematic, simulation form and field viewer
- src/Studio.tsx — local design manager and editor
- src/Research.tsx — lazy-loaded evidence workstations
- src/api.ts, src/contracts.ts — service client and typed research payloads
- src/archive.ts, src/RunComparison.tsx — persisted solver outputs and sensitivity comparison
- tests/verify.mjs — live Playwright workflows
- docs/BACKEND_INTEGRATION_MAP.md — observed contract and missing dependencies

## Build and verify

```powershell
npm.cmd run build
npm.cmd test
```

Build runs TypeScript and Vite. Tests require the dev server, local Chrome and the live CouplingLab API. They exercise the actual solver, evidence routes, editor, guided flow and JSON download, and intercept network requests only for the disconnection check.

Core versions at delivery: React and React DOM 19.3.1, TypeScript 7.1.2, Vite 8.4.4, React Router 7.18.8, TanStack Query 5.108.8, Zod 4.6.7, KaTeX 0.19.1, Lucide React 1.94.0 and Playwright 1.66.1. The lockfile pins the dependency tree.
# AIMED Frontend

This is the supplied React/Vite research frontend, preserved and incrementally connected to the AIMED Device Design Library API in the repository root. Current live integrations: API identity/schema, device catalog search, material catalog listing, and template cloning. The lab and research pages remain clearly separate benchmark views until their corresponding backend routes are exposed.

## Run locally

Start the backend from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Then in this folder:

```powershell
Copy-Item .env.example .env.local
npm ci
npm run dev
```

The Vite development proxy forwards `/aimed-api` to `VITE_AIMED_API_BASE_URL` (default `http://127.0.0.1:8000`). For a production build, set that variable to the deployed API origin before `npm run build`. The backend currently allows wildcard CORS; production deployments should configure an explicit frontend origin.

`npm test` runs the supplied Playwright verification script and expects Chrome plus a running frontend and backend. The existing Streamlit research application remains separate at the repository root (`python -m streamlit run app.py`).
