import { lazy, Suspense, useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter, useLocation } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  Layers3,
  LayoutDashboard,
  Orbit,
  ScanLine,
  PencilRuler,
  Beaker,
  Atom,
  GitBranch,
  ChartNoAxesCombined,
  ShieldCheck,
  FlaskConical,
  FolderOpen,
  FileText,
  House,
  PanelLeft,
  ChevronRight,
  Cpu,
  ArrowUpRight,
  Network,
  ArrowRight,
  Radio,
  Menu,
  X,
} from "lucide-react";
import { Home } from "./Home";
import { Lab, Viewer, Field, type Entry, type LabConfig } from "./Lab";
import { Device, type BlueprintData } from "./Device";
import { download, request, useDevices, useMaterials, useSchema } from "./api";
import { saveEntry, entries } from "./archive";
import { RunComparison } from "./RunComparison";
import { GeminiOverlay, type AssistantContext } from "./GeminiOverlay";
import { createDraftFromDevice, type Draft, type Region } from "./Studio";
import "./style.css";
const Research = lazy(() => import("./Research")),
  DiscoveryLab = lazy(() => import("./DiscoveryLab")),
  Studio = lazy(() => import("./Studio")),
  ExternalValidation = lazy(() => import("./ExternalValidation")),
  MechanicalLab = lazy(() => import("./MechanicalLab")),
  ThermalLab = lazy(() => import("./ThermalLab")),
  ExperimentalDesignLab = lazy(() => import("./ExperimentalDesignLab"));
const groups = [
  [
    "WORKSPACE",
    [
      ["Overview", "", House],
      ["Command center", "command", LayoutDashboard],
      ["Virtual lab", "lab", ScanLine],
      ["Thermal Visualization Lab", "thermal-lab", Cpu],
      ["Device library", "library", Layers3],
    ],
  ],
  [
    "ENGINEERING",
    [
      ["Design studio", "studio", PencilRuler],
      ["Material explorer", "materials", Beaker],
      ["Physics explorer", "physics", Atom],
    ],
  ],
  [
    "RESEARCH",
    [
      ["Equation discovery", "discovery", GitBranch],
      ["Identifiability lab", "identifiability-lab", ChartNoAxesCombined],
      ["Model comparison", "comparison", ChartNoAxesCombined],
      ["Reliability", "reliability", ShieldCheck],
      ["External validation", "external", Radio],
      ["Mechanical coupling lab", "mechanical-lab", Cpu],
      ["Experimental Design Lab", "experimental-design", FlaskConical],
    ],
  ],
  [
    "PROJECT",
    [
      ["Experiments", "experiments", FlaskConical],
      ["My designs", "designs", FolderOpen],
      ["Reports", "reports", FileText],
    ],
  ],
] as const;
const titles: Record<string, string> = {
  device: "4H-SiC Planar MOSFET",
  add: "Add design",
};
groups.forEach(([, items]) => items.forEach(([t, p]) => (titles[p] = t)));
const scenes = [
  ["device", "Inspect 4H-SiC MOSFET regions and check the 11-layer capability status (1 of 36 devices has a verified PDE solver adapter)."],
  ["lab", "Run a parametric SiC device design or Model A vs B benchmark — a low fit error alone never proves an equation captures all coupling physics."],
  ["physics", "Inspect electro-thermo-mechanical coupling: Joule heat drives temperature, and thermal strain creates stress that can confound passive observations."],
  ["discovery", "Inspect recovered symbolic laws, term stability across noise/sensors, and held-out NRMSE — sparse or noisy data can hide weak interaction terms."],
  ["comparison", "Compare in-range interpolation vs. out-of-range extrapolation and Level-2 independent solver validation (Level 3 remains blocked without lab CSV data)."],
  ["reliability", "Inspect empirical 50/80/90/95% conformal calibration, Wilson CIs, and Active OED — high nominal coverage must be checked empirically, not assumed."],
  ["reports", "Export reproducible run records, design versions, config hashes, and saved synthetic benchmark evidence."],
];
function App() {
  const loc = useLocation(),
    page = loc.pathname.slice(1),
    deviceParam = new URLSearchParams(loc.search).get("id") || undefined;
  const [menu, M] = useState(false),
    [scene, S] = useState(-1),
    [runs, R] = useState<Entry[]>([]),
    [ix, I] = useState(0),
    [search, Q] = useState(""),
    [categoryFilter, setCategoryFilter] = useState("all"),
    [cloneStatus, setCloneStatus] = useState("");
  const api = useSchema();
  const catalog = useDevices(search);
  const materialCatalog = useMaterials();
  const [storageError, W] = useState("");
  const [inspectInfo, setInspectInfo] = useState<{
    deviceId?: string;
    deviceName?: string;
    selectedRegion?: string;
    regionDetail?: string;
  }>({});
  const [labCtx, setLabCtx] = useState<{
    cfg?: LabConfig;
    run?: Entry | null;
  }>({});
  const [studioCtx, setStudioCtx] = useState<{
    draft?: Draft;
    region?: Region;
  }>({});

  const activeDeviceId = deviceParam || "sic_planar_mosfet";
  const matchedDevice = (catalog.data?.items || []).find((d) => d.id === activeDeviceId);
  const title =
    page === "device"
      ? matchedDevice?.name || inspectInfo.deviceName || titles.device
      : titles[page] || "Overview";
  useEffect(() => {
    entries()
      .then((list) =>
        R((current) => [
          ...current,
          ...list.filter(
            (item) => !current.some((c) => c.run.id === item.run.id),
          ),
        ]),
      )
      .catch(() =>
        W("Browser archive unavailable. Export results to retain a copy."),
      );
  }, []);
  function guide(i: number) {
    S(i);
    if (i >= 0) location.hash = "/" + scenes[i][0];
  }
  return (
    <div className="shell">
      <aside className={menu ? "open" : ""}>
        <a className="brand" href="#/">
          <span className="brandicon">
            <Layers3 />
          </span>
          <b>AIMED</b>
        </a>
        <div className="branddesc">SEMICONDUCTOR LAB</div>
        <nav>
          {groups.map(([name, items]) => (
            <section key={name}>
              <small>{name}</small>
              {items.map(([t, p, Icon]) => (
                <a
                  key={p}
                  href={"#/" + p}
                  className={page === p ? "active" : ""}
                  onClick={() => M(false)}
                >
                  <Icon size={16} />
                  {t}
                  {page === p && <i />}
                </a>
              ))}
            </section>
          ))}
        </nav>
        <div className="sidefoot">
          <Network size={16} /> Research workspace
        </div>
      </aside>
      <main>
        <header>
          <button
            className="menubtn"
            aria-label="Toggle navigation"
            onClick={() => M(!menu)}
          >
            <Menu />
          </button>
          <PanelLeft size={16} />
          <span className="divider" />
          Workspace <ChevronRight size={13} />
          <b>{title}</b>
          <span className="status">
            <i style={{ background: api.data ? "#76d6a8" : "#dba964" }} />
            {api.isLoading
              ? "Connecting"
              : api.data
                ? "API connected"
                : "API disconnected"}
          </span>
        </header>
        <div className="content">
          {storageError && <p role="alert">{storageError}</p>}
          {scene >= 0 && (
            <div className="guide">
              <small>JUDGE MODE · {scene + 1} / 7</small>
              <p>{scenes[scene][1]}</p>
              <button disabled={!scene} onClick={() => guide(scene - 1)}>
                Back
              </button>
              <button onClick={() => guide(scene === 6 ? -1 : scene + 1)}>
                {scene === 6 ? "Finish" : "Next"}
              </button>
              <button aria-label="Exit demonstration" onClick={() => guide(-1)}>
                <X />
              </button>
            </div>
          )}
          {!page ? (
            <Home demo={() => guide(0)} />
          ) : (
            <>
              <div className="heading">
                <div>
                  <small>RESEARCH WORKSPACE</small>
                  <h1>
                    {title}
                    <span>.</span>
                  </h1>
                </div>
              </div>
              <Suspense fallback={<p>Loading workspace…</p>}>
                {page === "lab" && (
                  <Lab
                    save={(e) => {
                      R((current) => [e, ...current]);
                      I(0);
                      saveEntry(e).catch(() =>
                        W(
                          "Run retained in session only. Export JSON to keep this result.",
                        ),
                      );
                    }}
                    onContextUpdate={(cfg, run) => setLabCtx({ cfg, run })}
                  />
                )}
                {page === "device" && (
                  <Viewer
                    designId={activeDeviceId}
                    onInspect={(info) => setInspectInfo(info)}
                  />
                )}
                {page === "library" && (() => {
                  const allItems = catalog.data?.items || [];
                  const categories = Array.from(new Set(allItems.map((i) => i.category || "other"))).sort();
                  const visibleItems =
                    categoryFilter === "all"
                      ? allItems
                      : allItems.filter((i) => (i.category || "other") === categoryFilter);
                  return (
                    <>
                      <div className="panel inset">
                        <small>ARCHITECTURE EXPLORER · CATALOG BENCHMARK</small>
                        <h3>Semiconductor, memory &amp; chip templates</h3>
                        <p>Each architecture keeps its own layer geometry, material slots, and coupled physics modules.</p>
                        <div className="formrow">
                          <label>
                            Search devices
                            <input
                              value={search}
                              onChange={(e) => Q(e.target.value)}
                              placeholder="Architecture or material"
                            />
                          </label>
                          <label>
                            Category
                            <select
                              value={categoryFilter}
                              onChange={(e) => setCategoryFilter(e.target.value)}
                            >
                              <option value="all">All categories ({allItems.length})</option>
                              {categories.map((cat) => (
                                <option key={cat} value={cat}>
                                  {cat.replace(/_/g, " ")}
                                </option>
                              ))}
                            </select>
                          </label>
                        </div>
                        <p>
                          <span className="tag">{api.data?.info.title || "Connecting to AIMED backend"}</span>{" "}
                          <span className="tag">{visibleItems.length} architectures shown</span>
                        </p>
                        {cloneStatus && <p role="status">{cloneStatus}</p>}
                      </div>
                      {catalog.isLoading && <p>Loading device catalog…</p>}
                      {catalog.error && <p role="alert">Catalog unavailable: {catalog.error.message}</p>}
                      <div className="catalog-grid">
                        {visibleItems.map((item) => (
                          <article className="catalog panel" key={item.id}>
                            <div className="panelhead" style={{ padding: "12px 16px" }}>
                              <small>{(item.category || "device").replace(/_/g, " ").toUpperCase()}</small>
                              <span className="tag">{item.design_level || "device"}</span>
                            </div>
                            <a className="viewport" href={`#/device?id=${encodeURIComponent(item.id)}`}>
                              <Device
                                designId={item.id}
                                blueprint={item.geometry_blueprint as BlueprintData}
                              />
                            </a>
                            <div className="inset" style={{ padding: 16, display: "flex", flexDirection: "column", flex: 1 }}>
                              <h3>
                                <a href={`#/device?id=${encodeURIComponent(item.id)}`}>
                                  {item.name} <ArrowUpRight size={15} />
                                </a>
                              </h3>
                              <p>{item.short_description}</p>
                              <p>
                                <span className="tag">Catalog: {item.capability?.catalog_status || "n/a"}</span>{" "}
                                <span className="tag">Solver: {item.capability?.solver_status || "n/a"}</span>
                              </p>
                              <div className="actions">
                                <a className="primary" href={`#/device?id=${encodeURIComponent(item.id)}`}>Inspect 3D</a>
                                <button className="btn" onClick={async () => {
                                  try {
                                    const cloned = await request<{design_id: string}>(`/api/v1/designs/from-template/${encodeURIComponent(item.id)}`, undefined, {name: `${item.name} copy`});
                                    createDraftFromDevice(item, `${item.name} copy`, cloned.design_id);
                                    setCloneStatus(`Cloned ${item.name} (${cloned.design_id})`);
                                    location.hash = "/studio";
                                  } catch (error) {
                                    createDraftFromDevice(item, `${item.name} copy`);
                                    setCloneStatus(error instanceof Error ? `Local draft created (${error.message})` : "Opened local draft");
                                    location.hash = "/studio";
                                  }
                                }}>Clone design</button>
                              </div>
                            </div>
                          </article>
                        ))}
                      </div>
                      {!catalog.isLoading && !catalog.error && !visibleItems.length && <p>No catalog entries match this search.</p>}
                    </>
                  );
                })()}
                {["studio", "designs", "add"].includes(page) && (
                  <Studio
                    page={page}
                    key={page}
                    onDraftChange={(draft, region) => setStudioCtx({ draft, region })}
                  />
                )}
                {[
                  "discovery",
                  "comparison",
                  "reliability",
                  "experiments",
                ].includes(page) && <Research page={page} runs={runs} key={page} />}
                {page === "identifiability-lab" && <DiscoveryLab />}
                {page === "external" && <ExternalValidation />}
                {page === "mechanical-lab" && <MechanicalLab />}
                {page === "thermal-lab" && <ThermalLab />}
                {page === "experimental-design" && <ExperimentalDesignLab />}
                {page === "materials" && (
                  <section className="panel inset">
                    <Beaker />
                    <h3>Backend material catalog</h3>
                    {materialCatalog.isLoading && <p>Loading material records…</p>}
                    {materialCatalog.error && <p role="alert">Material catalog unavailable: {materialCatalog.error.message}</p>}
                    {(materialCatalog.data?.materials || []).map((mat) => <article key={mat.material_id} className="panel inset"><b>{mat.name}</b><p>{mat.family || "Material family not specified"} · {mat.material_id}</p><a href={`#/materials`}>Material properties are available from the catalog detail endpoint.</a></article>)}
                  </section>
                )}
                {page === "physics" && (
                  <section className="panel inset">
                    <small>CONCEPTUAL COUPLING DIAGRAM</small>
                    <h3>Electro-thermo-mechanical coupling</h3>
                    <div className="flow">
                      <b>Electrical transport</b>
                      <ArrowRight />
                      <b>Joule heating</b>
                      <ArrowRight />
                      <b>Temperature response</b>
                    </div>
                    <p>
                      The benchmark investigates whether stress-dependent
                      transport can be distinguished from an alternative contact
                      mechanism.
                    </p>
                    <a href="#/reliability">Inspect intervention evidence →</a>
                  </section>
                )}
                {page === "command" && (
                  <section className="panel inset">
                    <small>RESEARCH STATUS</small>
                    <h3>{api.data?.info.title || "API unavailable"}</h3>
                    <p>
                      {api.data
                        ? Object.keys(api.data.paths).length +
                          " documented API paths"
                        : "Waiting for backend schema"}{" "}
                      · {runs.length} archived experiments
                    </p>
                    <p>Active device preview · 4H-SiC planar MOSFET</p>
                    <div className="actions">
                      {[
                        "lab",
                        "library",
                        "experiments",
                        "discovery",
                        "comparison",
                      ].map((k) => (
                        <a key={k} className="btn" href={"#/" + k}>
                          {titles[k]} →
                        </a>
                      ))}
                    </div>
                  </section>
                )}
                {["reports", "experiments"].includes(page) && (
                  <section className="panel inset">
                    <small>BROWSER EXPERIMENT ARCHIVE</small>
                    <h3>Experiment results</h3>
                    {runs.length ? (
                      <>
                        <label>
                          Select run
                          <select
                            value={ix}
                            onChange={(e) => I(+e.target.value)}
                          >
                            {runs.map((r, i) => (
                              <option key={r.run.id} value={i}>
                                {r.run.id}
                              </option>
                            ))}
                          </select>
                        </label>
                        <p>
                          {runs[ix].date} · Synthetic · {runs[ix].run.dataset}
                        </p>
                        <pre>{JSON.stringify(runs[ix].config, null, 2)}</pre>
                        <Field run={runs[ix].run} />
                        <RunComparison runs={runs} active={runs[ix]} />
                        <button
                          onClick={() => download(runs[ix].run.id, runs[ix])}
                        >
                          Export JSON report
                        </button>
                      </>
                    ) : (
                      <p>
                        Run the benchmark solver to collect a configuration,
                        field maps and observations.{" "}
                        <a href="#/lab">Open virtual lab →</a>
                      </p>
                    )}
                  </section>
                )}
              </Suspense>
            </>
          )}
        </div>
        <footer>
          <Orbit size={14} /> AIMED Research Platform{" "}
          <span>Virtual Semiconductor Lab</span>
        </footer>
      </main>
      <GeminiOverlay
        context={(() => {
          const r = labCtx.run?.run;
          const tempVals = r?.fields?.[0]?.[1]?.flat() || [];
          const stressVals = r?.fields?.[0]?.[2]?.flat() || [];
          const ctxObj: AssistantContext = {
            page: page || "overview",
            device_id:
              page === "studio"
                ? studioCtx.draft?.templateId || "sic_planar_mosfet"
                : activeDeviceId,
            device_name:
              page === "studio"
                ? studioCtx.draft?.name
                : matchedDevice?.name || inspectInfo.deviceName,
            selected_region:
              page === "studio"
                ? studioCtx.region?.name
                : inspectInfo.selectedRegion,
            region_detail: inspectInfo.regionDetail,
            lab_config: labCtx.cfg,
            last_run: r
              ? {
                  id: r.id,
                  mode: r.mode,
                  units: r.units,
                  field_ranges: {
                    temp_max: tempVals.length ? Math.max(...tempVals).toPrecision(4) : "N/A",
                    stress_min: stressVals.length ? Math.min(...stressVals).toPrecision(4) : "N/A",
                    stress_max: stressVals.length ? Math.max(...stressVals).toPrecision(4) : "N/A",
                  },
                }
              : null,
            studio_draft: studioCtx.draft
              ? {
                  name: studioCtx.draft.name,
                  templateId: studioCtx.draft.templateId,
                  regions: studioCtx.draft.regions.map((reg) => ({
                    name: reg.name,
                    material: reg.material,
                  })),
                }
              : null,
          };
          return ctxObj;
        })()}
      />
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider
    client={
      new QueryClient({
        defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
      })
    }
  >
    <HashRouter>
      <App />
    </HashRouter>
  </QueryClientProvider>,
);
