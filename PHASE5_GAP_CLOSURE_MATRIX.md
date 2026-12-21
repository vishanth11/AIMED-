# Phase 5 gap closure matrix

| Feature | Implementation | Test evidence | Real-data evidence | Status |
| --- | --- | --- | --- | --- |
| Active experiment recommendation | Upload-conditioned normalized FIM design | Noisy, nearly confounded candidates across five seeds | No independently excited lab dataset supplied | Partial |
| Human approval | Approval events and procedure references | Transition and approval assertions | Synthetic approval record only | Verified with fixture |
| Experimental upload | CSV ingestion, immutable revision history and validation | Synthetic upload, tolerance rejection and acceptance | Physical file pending | Verified with fixture |
| Closed-loop identifiability | Re-analysis on accumulated validated data | Synthetic before/after rank comparison | Physical closed loop pending | Partial |
| 2D temporal thermal solver | Existing PDE solver with optional zero-bias cooling | Uniform initial condition, cooling, archive parity | Solver output | Verified for benchmark |
| Thermal field API | SQLite index, NPZ and frame/point/CSV routes | Array parity, range and ownership checks | Simulation provenance | Verified for benchmark |
| 2D thermal visualization | React + canvas | Chrome playback and viewport smoke test | Solver output | Verified for benchmark |
| Thermal time playback | Discrete timestamp navigation and speed control | Chrome stepping, restart and pause | Solver arrays | Verified for benchmark |
| Spatial inspection | Mesh-aware hover, click and cut | Point value parity in Chrome; API point history parity | Solver arrays | Partial coverage |
| Model comparison | Matching-grid Model A/B comparison | Chrome comparison of separate solver runs | Physical reference unavailable | Verified for benchmark |
