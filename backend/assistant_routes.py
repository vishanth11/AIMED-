"""Context-aware Gemini-style reasoning endpoint for AIMED."""

from __future__ import annotations

import os
from typing import Any
import httpx
from starlette.requests import Request
from starlette.routing import Route

from .aimed_library.routes.responses import ctx, fail, ok


def _region_physics_reason(region: str, device: dict[str, Any] | None) -> tuple[str, str]:
    r = region.lower()
    dname = (device or {}).get("name") or "this semiconductor device"
    if "drift" in r or "i-region" in r or "intrinsic" in r:
        return (
            f"The {region} in {dname} supports the main blocking electric field under reverse or off-state drain bias.",
            "Light doping widens the depletion region so peak electric field stays below the critical breakdown field (e.g. ~2.8 MV/cm in 4H-SiC), trading on-resistance R_on against blocking voltage V_BR.",
        )
    if "2deg" in r or "algan" in r:
        return (
            f"Spontaneous and piezoelectric polarization at the AlGaN/GaN heterojunction induces a confined 2D electron gas (2DEG) sheet.",
            "Band offsets create a deep quantum well at the interface without intentional channel doping, yielding ultra-high electron mobility and low R_on while avoiding impurity scattering.",
        )
    if "nanosheet" in r or "nanowire" in r or "fin" in r:
        return (
            f"The {region} provides 3D multi-side electrostatic gate control over an ultra-thin semiconductor channel.",
            "Surrounding the channel on 3 sides (FinFET) or all 4 sides (GAA nanosheet/nanowire) suppresses drain-induced barrier lowering (DIBL) and subthreshold leakage as gate lengths scale down.",
        )
    if "oxide" in r or "dielectric" in r or "box" in r or "barrier" in r or "spacer" in r:
        return (
            f"The {region} electrically isolates the control electrode/layers while transmitting capacitive or tunneling field coupling.",
            "High permittivity (or ultra-thin oxide thickness) maximizes gate-to-channel capacitance C_ox to modulate carrier density without allowing excessive gate leakage current.",
        )
    if "gate" in r or "wordline" in r:
        return (
            f"The {region} sets the surface electrostatic potential across the dielectric to invert, accumulate, or pinch off the channel.",
            "Applying gate voltage shifts semiconductor energy bands relative to the Fermi level, modulating carrier concentration exponentially in subthreshold and linearly above V_th.",
        )
    if "p-body" in r or "body" in r or "base" in r or "p-well" in r:
        return (
            f"The {region} forms the active junction barrier where minority-carrier or inversion conduction is controlled.",
            "Channel length and acceptor doping in this region determine threshold voltage V_th, short-channel punch-through immunity, and body-diode behavior.",
        )
    if "source" in r or "drain" in r or "emitter" in r or "collector" in r or "cathode" in r or "anode" in r:
        return (
            f"The {region} acts as a low-resistance carrier reservoir/contact interface for current injection or extraction.",
            "Heavy doping narrows the metal-semiconductor Schottky barrier so carriers tunnel cleanly (ohmic contact), minimizing parasitic contact resistance R_c and localized Joule heating.",
        )
    if "tsv" in r or "interposer" in r or "bump" in r or "thermal" in r:
        return (
            f"The {region} provides high-density die-to-die signal/power routing or vertical heat extraction across stacked tiers.",
            "Dense vertical vias and silicon interposers slash RC interconnect delay and energy per bit versus organic substrates, while stacked dies concentrate heat flux and require low-resistance thermal paths.",
        )
    if "tensor" in r or "core" in r or "compute" in r or "logic" in r or "dsp" in r:
        return (
            f"The {region} executes high-throughput arithmetic/logic switching, generating the primary dynamic power density on the die.",
            "High switching activity f·C·V^2 concentrates local heat generation here, driving thermal gradients across neighboring SRAM/analog blocks and package interfaces.",
        )
    if "cache" in r or "sram" in r or "memory" in r or "bram" in r or "ferroelectric" in r or "free layer" in r or "floating" in r or "switching" in r:
        return (
            f"The {region} stores state either via bistable transistor feedback, trapped charge, magnetic spin orientation, or resistive/ferroelectric polarization.",
            "Its geometry balances retention margin, read/write disturb immunity, leakage power, and physical proximity to compute clusters to avoid memory-wall latency.",
        )
    return (
        f"The {region} contributes a distinct structural/functional role inside {dname}.",
        "Its material properties, boundary interfaces, and spatial placement govern local field gradients, current crowding, and thermal/mechanical coupling.",
    )


def _local_reason(message: str, context: dict[str, Any], catalog_svc: Any) -> dict[str, Any]:
    q = (message or "").strip()
    ql = q.lower()
    page = str(context.get("page") or "overview")
    device_id = context.get("device_id") or ""
    device = catalog_svc.get_device(device_id) if device_id else None
    selected_region = context.get("selected_region") or ""
    lab_cfg = context.get("lab_config") or {}
    last_run = context.get("last_run") or {}
    studio_draft = context.get("studio_draft") or {}

    thinking: list[str] = [
        f"Context check: active view is '{page}'" + (f", architecture '{device_id}'" if device_id else "") + (f", region '{selected_region}'" if selected_region else "") + ".",
    ]

    what_parts: list[str] = []
    why_parts: list[str] = []

    # 1) Simulation / Virtual Lab reasoning
    if page in ("lab", "experiments") or any(k in ql for k in ("simulat", "vds", "vgs", "temp", "heat", "stress", "traction", "clamped", "current", "joule")):
        vds = float(lab_cfg.get("vds_V", 8))
        vgs = float(lab_cfg.get("vgs_V", 12))
        tamb = float(lab_cfg.get("tamb_K", 300))
        traction = float(lab_cfg.get("top_traction_MPa", 0))
        side_mode = str(lab_cfg.get("side_mode", "free"))
        thinking.append(f"Evaluating operating point: Vds={vds} V, Vgs={vgs} V, Tamb={tamb} K, traction={traction} MPa, side_mode='{side_mode}'.")

        field_note = ""
        if last_run and isinstance(last_run, dict):
            ranges = last_run.get("field_ranges") or {}
            if ranges:
                field_note = (
                    f" Latest run `{last_run.get('id', 'run')}` produced peak temperature rise {ranges.get('temp_max', 'N/A')} "
                    f"and stress range [{ranges.get('stress_min', 'N/A')}, {ranges.get('stress_max', 'N/A')}]."
                )

        what_parts.append(
            f"The synthetic 2D electro-thermo-mechanical solver is evaluating a 4H-SiC MOSFET at Vds = {vds} V, Vgs = {vgs} V, Tamb = {tamb} K, "
            f"with {traction} MPa top mechanical traction and '{side_mode}' lateral boundary conditions.{field_note}"
        )

        reasons = []
        if vgs > 4:
            reasons.append(f"Gate bias Vgs = {vgs} V exceeds threshold, forming an inversion channel that lets Vds = {vds} V drive drain current and Joule heating Q = J · E.")
        else:
            reasons.append(f"Low gate bias Vgs = {vgs} V keeps the channel weakly inverted/off, limiting current flow and self-heating.")
        if tamb > 330 or vds * vgs > 120:
            reasons.append(f"Elevated temperature ({tamb} K plus self-heating) increases acoustic phonon scattering, reducing carrier mobility via μ(T) ∝ T^(-1.8).")
        if traction > 0 or side_mode == "clamped":
            reasons.append(
                f"Mechanical loading ({traction} MPa top traction, '{side_mode}' sides) induces internal strain; in Model A (FULL), hydrostatic stress directly modulates mobility via piezoresistive coupling (1 + η·σ_h), whereas clamped boundaries prevent lateral thermal expansion and amplify thermo-mechanical stress."
            )
        else:
            reasons.append("With zero external top traction and free sides, any hydrostatic stress comes purely from internal thermal-expansion gradients—making stress-transport coupling weak and harder to separate from contact resistance without an active bending load.")
        why_parts.extend(reasons)
        thinking.append("Causal synthesis: linked electrical bias -> Joule heating -> phonon mobility drop -> thermo-mechanical stress coupling.")

    # 2) Discovery / Comparison / Reliability reasoning
    elif page in ("discovery", "comparison", "reliability", "physics") or any(k in ql for k in ("discover", "equation", "model a", "model b", "confound", "fisher", "fim", "profile", "identif")):
        thinking.append("Inspecting Model A vs Model B structural discrepancy, parameter confounding, and active experiment design evidence.")
        what_parts.append(
            "AIMED compares Model B (baseline electro-thermal model missing stress-dependent mobility coupling) against Model A (full coupled electro-thermo-mechanical truth) and uses sparse symbolic regression (STLSQ + PySR) with Fisher Information / profile likelihood checks."
        )
        why_parts.append(
            "Why passive data fails: under passive electrical+thermal sweeps alone, stress scales collinearly with temperature rise ΔT, so an incorrect contact-resistance slope R_c(T) can mimic the true stress-mobility coefficient η (severe parameter confounding). "
            "Why active intervention works: applying an independent mechanical bending / top traction breaks the collinearity between ΔT and stress σ_h, increasing the Fisher Information Matrix rank and collapsing the profile-likelihood confidence interval."
        )
        thinking.append("Causal synthesis: connected collinearity under passive bias to FIM rank deficiency and active mechanical intervention.")

    # 3) Studio / Design Editor reasoning
    elif page in ("studio", "designs", "add") or any(k in ql for k in ("studio", "draft", "overlap", "region", "material", "edit")):
        regs = studio_draft.get("regions") or []
        dname = studio_draft.get("name") or "current draft"
        tpl = studio_draft.get("templateId") or "custom"
        thinking.append(f"Analyzing Studio draft '{dname}' (template '{tpl}', {len(regs)} regions).")
        missing_mat = [r.get("name") for r in regs if not r.get("material")]
        what_parts.append(
            f"You are editing '{dname}' ({len(regs)} schematic regions, template `{tpl}`)."
            + (f" Currently selected region: `{selected_region}`." if selected_region else "")
        )
        why_parts.append(
            "Each region's coordinates and material/doping assignments determine interface continuity and boundary conditions. "
            + (f"{len(missing_mat)} region(s) ({', '.join(missing_mat[:4])}{'…' if len(missing_mat) > 4 else ''}) still lack explicit material assignments, which blocks physical solver preflight until materials and physical µm dimensions are assigned." if missing_mat else "All current regions carry material labels; next verify non-overlapping bounds and physical scale (µm) before simulation.")
        )
        if selected_region:
            w_reg, y_reg = _region_physics_reason(selected_region, device)
            why_parts.append(f"Selected region insight: {w_reg} {y_reg}")

    # 4) Device Library / Device Explorer / Default architectural reasoning
    if not what_parts:
        if device:
            cat = (device.get("category") or "").replace("_", " ")
            phys = ", ".join(device.get("physics_modules") or []) or "multi-physics electrostatics"
            thinking.append(f"Inspecting catalog architecture '{device.get('name')}' ({cat}) with physics modules [{phys}].")
            what_parts.append(
                f"**{device.get('name')}** ({cat}): {device.get('short_description', '')} "
                + (device.get("operating_principle") or "")
            )
            why_parts.append(
                f"Its physical structure is shaped around `{phys}`: each layer/block separates carrier injection, electrostatic modulation, insulation, or heat/signal routing so parasitic coupling and breakdown/leakage stay controlled."
            )
            if selected_region:
                rw, ry = _region_physics_reason(selected_region, device)
                what_parts.append(f"**Selected region (`{selected_region}`):** {rw}")
                why_parts.append(f"**Why `{selected_region}` is structured this way:** {ry}")
        else:
            thinking.append("Evaluating overall AIMED multi-physics workspace context.")
            what_parts.append(
                "AIMED combines 36 distinct semiconductor, memory, and chip/package architectures with a 2D coupled electro-thermo-mechanical solver and identifiability-aware equation discovery."
            )
            why_parts.append(
                "Different devices behave differently because their layer topologies control electric field distribution (e.g., planar vs vertical trench vs GAA wrap), thermal resistance paths, and mechanical strain sensitivity."
            )
            if selected_region:
                rw, ry = _region_physics_reason(selected_region, None)
                what_parts.append(f"**Selected region (`{selected_region}`):** {rw}")
                why_parts.append(ry)

    # Address specific user question focus if provided
    if q and any(k in ql for k in ("differ", "unique", "compare", "vs")):
        thinking.append("Comparing structural topology differences across chip/device families.")
        why_parts.append(
            "Across the 36 designs, discrete power devices (SiC VDMOS, Trench UMOS, IGBT, GaN HEMT) optimize vertical drift breakdown and thermal spreading, "
            "scaled logic FETs (FinFET, GAA Nanosheet, Nanowire, FD-SOI) maximize 3D gate electrostatics against short-channel effects, "
            "memory cells (6T SRAM, 1T1C DRAM, 3D NAND, STT-MRAM, ReRAM, FeRAM) trade retention, area, and switching physics, "
            "and chip/integration architectures (CPU, GPU, AI Accelerator, FPGA, 2.5D Chiplet, 3D-IC) organize compute density, SRAM bandwidth, and TSV thermal dissipation."
        )

    suggestions = []
    if page in ("device", "library"):
        suggestions = [
            f"Why does {selected_region or 'this layer'} matter in {device['name'] if device else 'this chip'}?",
            "What fails physically if we scale voltage or temperature too high here?",
            "How does this architecture differ from a planar 4H-SiC MOSFET?",
        ]
    elif page in ("lab", "experiments"):
        suggestions = [
            "Why does increasing top traction change drain current and temperature?",
            "Why do clamped sides produce higher stress than free sides?",
            "How does Model A differ from Model B at this operating point?",
        ]
    elif page in ("discovery", "comparison", "reliability"):
        suggestions = [
            "Why is passive data confounded between contact resistance and stress?",
            "Why does active mechanical bending shrink the profile likelihood interval?",
            "What missing physical term did STLSQ/PySR recover?",
        ]
    else:
        suggestions = [
            "Why is every chip architecture shaped differently in this library?",
            "Explain what's happening on this screen and why it matters.",
            "How does thermo-mechanical stress affect carrier mobility in SiC?",
        ]

    return {
        "engine": "aimed-reasoning-local",
        "thinking_steps": thinking,
        "what_is_happening": " ".join(what_parts),
        "why_it_is_happening": " ".join(why_parts),
        "suggestions": suggestions,
    }


async def _try_gemini_api(message: str, context: dict[str, Any], history: list[dict[str, str]], local_fallback: dict[str, Any]) -> dict[str, Any] | None:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return None
    system_prompt = (
        "You are AIMED Gemini, an expert semiconductor physics and chip-architecture reasoning assistant embedded as an overlay inside the AIMED Virtual Semiconductor Lab. "
        "Always clearly explain BOTH (1) What is happening in the user's current view/device/simulation, and (2) Why it is happening from first principles (electrostatics, Joule heating, mobility, strain/piezoresistivity, identifiability, or chip floorplan physics). "
        "Ground your reasoning strictly in the provided context without fabricating unmeasured numbers."
    )
    ctx_blob = f"Live Workspace Context: {context}\nLocal Physics Grounding: {local_fallback}"
    contents = []
    for h in (history or [])[-6:]:
        role = "user" if h.get("role") == "user" else "model"
        contents.append({"role": role, "parts": [{"text": str(h.get("text", ""))}]})
    contents.append({"role": "user", "parts": [{"text": f"{ctx_blob}\n\nUser Question: {message}"}]})

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                },
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return {
                "engine": "gemini-2.5-flash",
                "thinking_steps": local_fallback["thinking_steps"] + ["Synthesized response via Gemini API grounded in live AIMED state."],
                "what_is_happening": text,
                "why_it_is_happening": "",
                "suggestions": local_fallback["suggestions"],
            }
    except Exception:
        return None


async def reason_endpoint(request: Request):
    try:
        body = await request.json()
    except Exception:
        return fail("INVALID_JSON", "Request body must be valid JSON", 400)

    message = str(body.get("message") or "").strip()
    if not message:
        return fail("MISSING_MESSAGE", "Field 'message' is required", 400)
    context = body.get("context") if isinstance(body.get("context"), dict) else {}
    history = body.get("history") if isinstance(body.get("history"), list) else []

    local_res = _local_reason(message, context, ctx(request).catalog_svc)
    gemini_res = await _try_gemini_api(message, context, history, local_res)
    return ok(gemini_res or local_res, "Reasoning generated")


async def assistant_status(request: Request):
    has_key = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    return ok(
        {
            "available": True,
            "mode": "gemini_api_with_local_fallback" if has_key else "local_physics_reasoning_engine",
        },
        "Assistant ready",
    )


ROUTES = [
    Route("/api/v1/assistant/reason", reason_endpoint, methods=["POST"]),
    Route("/api/v1/assistant/status", assistant_status, methods=["GET"]),
]
