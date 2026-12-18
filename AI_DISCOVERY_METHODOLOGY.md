# AI DISCOVERY METHODOLOGY — Formulation, Schedules & Results

## 1. Coupling Parameterization (`src/aimed/discovery.py:LearnableCoupling`)
$$\frac{\mu(\theta, s)}{\mu_0} = 0.05 + \operatorname{softplus}\!\left(1 + a_1\theta + a_2 s + a_3\theta s + 0.02\,\text{MLP}_{2\to 8\to 1}(\theta, s) - 0.05\right)$$
Positivity ($\mu/\mu_0 > 0.05$) is enforced architecturally by construction.

## 2. Composite Loss Function
$$\mathcal{L} = \mathcal{L}_{\text{data}} + \lambda_1 \mathcal{L}_{\text{physics}} + \lambda_2 \mathcal{L}_{\text{boundary}} + \lambda_3 \mathcal{L}_{\text{sparsity}}$$
with weights $(\lambda_1, \lambda_2, \lambda_3) = (0.05, 0.005, 10^{-5})$:
- $\mathcal{L}_{\text{data}}$: RMS-normalized MSE on drain current $I_d$, temperature sensors $T_s$, and surface displacement $u_y$.
- $\mathcal{L}_{\text{physics}}$: $\operatorname{mean}(\operatorname{ReLU}(\partial_\theta \mu)^2)$ discouraging unphysical mobility rise with temperature.
- $\mathcal{L}_{\text{boundary}}$: Bottom heatsink Robin flux residual.
- $\mathcal{L}_{\text{sparsity}}$: $L_1$ on $(a_1, a_2, a_3)$ plus $L_2$ ridge on neural residual weights.

## 3. Optimization & Schedules
Each stage uses Adam warm-start (`lr=0.10`) followed by L-BFGS (`max_iter=6, max_eval=10`):
- **Joint**: Optimizes $(a_1, a_2, a_3)$ together, then polishes with MLP residual.
- **Hybrid**: Stage A estimates $a_1$ on the low-stress free-BC subset, then Stage B jointly refines $(a_1, a_2, a_3)$ and MLP residual.
- **Staged**: Stage A estimates $a_1$ on free-BC subset and **freezes** $a_1$ during Stage B.

## 4. Symbolic Extraction (`STLSQ` & Subprocess `PySR`)
- **STLSQ**: Sequential thresholded least squares (`threshold=0.03`) over $\{1, \theta, s, \theta s, \theta^2, s^2\}$ + SymPy simplification.
- **PySR (`src/aimed/pysr_worker.py`)**: Isolated child Python process (avoiding `torch`-before-`juliacall` conflict) running `PySRRegressor` with `+`, `-`, `*`.

## 5. Verified Discovery Results (`results_final/discovery/discovery_results.json`, `standard`, 1% noise)
Ground truth: $1 - 0.45\theta + 0.35 s - 0.12\theta s$.

| Schedule | STLSQ/SymPy Expression | PySR/SymPy Expression | Precision / Recall | Train NRMSE | Unseen Test NRMSE | Evals |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| **Joint** | `-0.0792*sigma*theta + 0.3463*sigma - 0.4273*theta + 1.0007` | `0.3396*sigma - 0.3396*theta + 0.9930` | **1.00 / 1.00** | **0.21%** | **0.43%** | 50 |
| **Hybrid** | `0.1122*sigma*theta + 0.3129*sigma - 0.3484*theta + 0.9905` | `0.3226*sigma - 0.4219*theta + 0.9969` | **1.00 / 1.00** | **0.88%** | **1.84%** | 58 |
| **Staged** | `0.3807*sigma*theta + 0.1308*sigma - 1.1415*theta + 1.0085` | — | 1.00 / 1.00 | 1.32% | 14.43% | 65 |

- **Good-fit, wrong-equation case**: A $\theta$-only fit on passive free-BC data achieved `1.15%` train NRMSE with `0.50` recall and `4.62%` unseen NRMSE (`good_fit_wrong_equation = True`).
