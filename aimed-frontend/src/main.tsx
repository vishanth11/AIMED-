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
import { Lab, Viewer, Field, type Entry } from "./Lab";
import { Device } from "./Device";
import { download, request, useDevices, useMaterials, useSchema } from "./api";
import { saveEntry, entries } from "./archive";
import { RunComparison } from "./RunComparison";
import "./style.css";
const Research = lazy(() => import("./Research")),
  Studio = lazy(() => import("./Studio"));
const groups = [
  [
    "WORKSPACE",
    [
      ["Overview", "", House],
      ["Command center", "command", LayoutDashboard],
      ["Virtual lab", "lab", ScanLine],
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
      ["Model comparison", "comparison", ChartNoAxesCombined],
      ["Reliability", "reliability", ShieldCheck],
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
  ["device", "Inspect the MOSFET regions and material boundaries."],
  [
    "lab",
    "Run a synthetic AIMED solver benchmark using volts, kelvin and mechanical traction.",
  ],
  ["physics", "Review the missing physical coupling."],
  ["discovery", "Load a recorded symbolic discovery result."],
  ["comparison", "Compare baseline and recovered holdout predictions."],
  ["reliability", "Inspect likelihood intervals and constraint evidence."],
  ["reports", "Export the evidence collected during this session."],
];
function App() {
  const page = useLocation().pathname.slice(1),
    title = titles[page] || "Overview";
  const [menu, M] = useState(false),
    [scene, S] = useState(-1),
    [runs, R] = useState<Entry[]>([]),
    [ix, I] = useState(0),
    [search, Q] = useState("");
  const api = useSchema();
  const catalog = useDevices(search);
  const materialCatalog = useMaterials();
  const [storageError, W] = useState("");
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
                  />
                )}
                {page === "device" && <Viewer />}
                {page === "library" && (
                  <>
                    <div className="panel inset">
                      <small>ARCHITECTURE EXPLORER</small>
                      <label>
                        Search devices
                        <input
                          value={search}
                          onChange={(e) => Q(e.target.value)}
                          placeholder="Architecture or material"
                        />
                      </label>
                      <p>Catalog source: {api.data?.info.title || "Connecting to AIMED backend"}</p>
                    </div>
                    {catalog.isLoading && <p>Loading device catalog…</p>}
                    {catalog.error && <p role="alert">Catalog unavailable: {catalog.error.message}</p>}
                    {(catalog.data?.items || []).map((item) => (
                      <article className="catalog panel" key={item.id}>
                        <a href="#/device"><Device /></a>
                        <h3>{item.name} <ArrowUpRight size={16} /></h3>
                        <p>{item.category} · {item.short_description}</p>
                        <p>Catalog: {item.capability?.catalog_status || "status not supplied"} · Solver: {item.capability?.solver_status || "status not supplied"}</p>
                        <button className="btn" onClick={async () => {
                          try {
                            const cloned = await request<{design_id: string}>(`/api/v1/designs/from-template/${encodeURIComponent(item.id)}`, undefined, {name: `${item.name} copy`});
                            location.hash = "/studio";
                            window.alert(`Design cloned to backend as ${cloned.design_id}`);
                          } catch (error) { window.alert(error instanceof Error ? error.message : "Template clone failed"); }
                        }}>Clone design</button>
                      </article>
                    ))}
                    {!catalog.isLoading && !catalog.error && !catalog.data?.items?.length && <p>No catalog entries match this search.</p>}
                  </>
                )}
                {["studio", "designs", "add"].includes(page) && (
                  <Studio page={page} key={page} />
                )}
                {[
                  "discovery",
                  "comparison",
                  "reliability",
                  "experiments",
                ].includes(page) && <Research page={page} runs={runs} key={page} />}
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
