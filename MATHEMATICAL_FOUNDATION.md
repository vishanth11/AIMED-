# MATHEMATICAL FOUNDATION — 2D Electro-Thermo-Mechanical 4H-SiC Equations

## 1. Nondimensionalization & Parameter Provenance (`src/aimed/config.py`)
- Spatial coordinates: $\tilde{x} = x / L_0$, $\tilde{y} = y / L_0$ with $L_0 = 20\,\mu\text{m}$.
- Temperature: $\theta = (T - T_0)/T_0$, $T_0 = 300\,\text{K}$.
- Potential: $\tilde{\phi} = \phi / V_0$, $V_0 = 10\,\text{V}$.
- Stress & displacement: $s = \sigma_h / \sigma_0$, $\sigma_0 = 100\,\text{MPa}$; $\tilde{\mathbf{u}} = \mathbf{u} / u_0$, $u_0 = L_0 \sigma_0 / E_{\text{SiC}}$.
- Time: $\tilde{t} = t / \tau_0$, $\tau_0 = \rho c_p L_0^2 / k_0$.

| Parameter | Value | Provenance (`PARAMETER_PROVENANCE`) |
| --- | --- | --- |
| $\mu_0, \gamma_T, E_{\text{sat}}, k_0, \rho, c_p, \alpha, \varepsilon_r$ | $950\,\text{cm}^2/\text{Vs}, 1.8, 2\times 10^5\,\text{V/cm}, 370\,\text{W/mK}, 3210\,\text{kg/m}^3, 690\,\text{J/kgK}, 4.2\times 10^{-6}/\text{K}, 9.7$ | Literature 4H-SiC reference (isotropic approx for $E=410\,\text{GPa}, \nu=0.19$) |
| $V_{\text{th},0}, \partial V_{\text{th}}/\partial T, \text{Bi}, \Pi_J$ | $2.5\,\text{V}, -0.004\,\text{V/K}, 0.6, 0.35$ | Assumed benchmark MOSFET / BC parameters |
| $a_1, a_2, a_3$ | $-0.45, +0.35, -0.12$ | Synthetic planted coefficients (not measured SiC constants) |

## 2. Electrical PDE (`src/aimed/simulator.py`)
Reduced nonlinear drift-conduction with velocity saturation and gate-overdrive channel carrier proxy:
$$-\nabla \cdot \left(\tilde{\sigma}_{\text{eff}}(\tilde{x}, \tilde{y}, \theta, s, |\nabla\tilde{\phi}|)\nabla\tilde{\phi}\right) = 0, \qquad \tilde{\sigma}_{\text{eff}} = \tilde{n}(\tilde{x},\tilde{y},V_{\text{gs}},\theta)\,\tilde{\mu}(\theta,s)\,\left(1 + \left(\frac{|\nabla\tilde{\phi}|}{\tilde{E}_{\text{sat}}}\right)^2\right)^{-1/2}$$
BCs: Drain $\tilde{\phi}(\tilde{x}, 0) = V_{\text{ds}}/V_0$; Source $\tilde{\phi}(\tilde{x} \le w_{\text{ch}}, 1) = 0$; Gate/oxide and sides $\partial_n\tilde{\phi} = 0$.
The solver also evaluates implied Poisson space-charge density $\tilde{\rho}_q = -\nabla\cdot(\varepsilon_r \nabla\tilde{\phi})$ (`compute_space_charge`) and electrical power consistency $\int_\Omega \mathbf{J}\cdot\mathbf{E}\,dA$ vs. $V_{\text{ds}} I_d$.

## 3. Thermal PDE
Backward-Euler transient heat equation:
$$\frac{\theta^{n+1} - \theta^n}{\Delta\tilde{t}} - \nabla \cdot \left(\tilde{k}(\theta)\nabla\theta^{n+1}\right) = \Pi_J\,\tilde{\sigma}_{\text{eff}}|\nabla\tilde{\phi}|^2$$
BCs: Bottom heatsink Robin $-\tilde{k}\partial_{\tilde{y}}\theta = \text{Bi}(\theta - \theta_{\text{amb}})$; top and sides adiabatic ($\partial_n\theta = 0$).

## 4. Mechanical PDE (2D Plane Strain)
Quasi-static linear thermo-elasticity ($\varepsilon_{zz} = 0$):
$$\nabla \cdot \boldsymbol{\sigma} = \mathbf{0}, \quad \boldsymbol{\sigma} = \lambda_{\text{nd}}\operatorname{tr}(\boldsymbol{\varepsilon})\mathbf{I} + 2G_{\text{nd}}\boldsymbol{\varepsilon} - (3\lambda_{\text{nd}} + 2G_{\text{nd}})\tilde{\alpha}_{\text{th}}\theta\mathbf{I}$$
Out-of-plane plane-strain stress $\sigma_{zz} = \lambda_{\text{nd}}(\varepsilon_{xx} + \varepsilon_{yy}) - (3\lambda_{\text{nd}} + 2G_{\text{nd}})\tilde{\alpha}_{\text{th}}\theta$, giving consistent hydrostatic stress $s = (\sigma_{xx} + \sigma_{yy} + \sigma_{zz})/3$.
BCs: Fixed bottom die-attach $\mathbf{u} = \mathbf{0}$; controllable side mode (`free` zero traction or `clamped` Dirichlet); controllable top normal traction.

## 5. Verification
All 3 PDEs individually verified to second-order $O(h^2)$ spatial convergence via Method of Manufactured Solutions on $N \in \{9, 17, 33\}$ in `tests/test_aimed_simulator.py`.
