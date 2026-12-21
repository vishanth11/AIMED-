# Phase 5 scientific validation

## Python

- Baseline repository suite with `PYTHONPATH=src` produced **76 passes and one failure** in 650.27 s. The failing test was `TestAIMEDStage1.test_pysr_subprocess_extraction`. It received no PySR expression and the active interpreter had neither PySR nor juliacall installed.
- An unscoped root pytest run also collected a vendored external reproduction test requiring xgboost. The project suite is under `tests`.
- Focused post-change tests passed **15 of 15** using `python -m pytest tests/test_phase5_labs.py tests/test_phase5_mechanical.py tests/test_aimed_simulator.py -q`. This includes five new Phase 5 lab tests and ten existing simulator and mechanical tests. The full project collection with the new tests lists 82 cases.

The manufactured insulated cosine diffusion test checks temporal refinement against the discrete cosine eigenvalue and spatial refinement against the continuum eigenvalue. It also checks conservation of the integrated field under insulated diffusion. Separate tests cover zero-bias preservation of uniform 325 K, peak cooling after bias removal, field/API/CSV equality, exact temperature history, invalid index handling and owner isolation.

The design tests use explicitly simulated uploads. They exercise sequenced operator approval, append-only file retention, rejection of an out-of-tolerance upload, successful validation and changes in identifiability. Five noisy nearly confounded trials compare D-optimal information with random and grid-center selections, and A-optimal variance trace with random selections. These tests cover single-step policy scores. They do not establish equation recovery rates or experiments-to-threshold in laboratory conditions.

## Frontend

The TypeScript and Vite production build succeeded. The networked legacy browser runner timed out reaching localhost. The new Chrome test passed four scenarios covering thermal playback and mesh inspection, model comparison, synthetic campaign creation and ranking, and approval through re-analysis. It served the compiled UI through Playwright routing and called the real Starlette app through its in-process test client. To reproduce, build from `aimed-frontend`, set `PHASE5_IN_PROCESS=1`, and run `node tests/phase5.mjs`.

The synthetic browser campaign moved from FIM rank 2 to 4 and from insufficient information to partially identifiable. The updated condition number was 24,974.74. The fixture did not establish full practical identifiability. See the [recommendation](results_phase5/thermal/synthetic-recommendation.json) and [closed-loop report](results_phase5/thermal/synthetic-closed-loop.json).

No physical measurement campaign or device-specific operating envelope was used for validation. The simulated thermal fields do not validate the spatial model against hardware. No held-out prediction comparison or device calibration was performed.
