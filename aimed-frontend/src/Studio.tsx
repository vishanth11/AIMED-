import { useEffect, useState } from "react";
import { download, request, useDevices, type DeviceSummary } from "./api";
import { Device, getDeviceSpec } from "./Device";

export type Region = {
  id: string;
  name: string;
  x: number;
  y: number;
  width: number;
  height: number;
  material: string;
  doping: string;
  terminal: string;
  role?: string;
};

export type Draft = {
  id: string;
  name: string;
  templateId?: string;
  backendDesignId?: string;
  version: number;
  date: string;
  regions: Region[];
};

const key = "aimed.schematic.designs";

export function readDrafts(): Draft[] {
  try {
    return JSON.parse(localStorage.getItem(key) || "[]");
  } catch {
    return [];
  }
}

export function saveDrafts(v: Draft[]) {
  localStorage.setItem(key, JSON.stringify(v));
}

const seed: Region[] = [
  "N+ substrate",
  "N− drift",
  "P-body",
  "N+ source",
  "Gate oxide",
  "Gate electrode",
].map((name, i) => ({
  id: String(i),
  name,
  x: [20, 20, 20, 30, 90, 95][i],
  y: [135, 75, 65, 55, 55, 43][i],
  width: [260, 260, 85, 48, 110, 100][i],
  height: [25, 60, 10, 10, 8, 12][i],
  material: "",
  doping: "",
  terminal: "",
}));

export function regionsFromDevice(device?: DeviceSummary): Region[] {
  if (!device) return structuredClone(seed);
  const shapes = device.geometry_blueprint?.shapes || [];
  if (shapes.length) {
    const cw = device.geometry_blueprint?.coordinate_space?.width || 1000;
    const ch = device.geometry_blueprint?.coordinate_space?.height || 700;
    return shapes.map((s, i) => ({
      id: s.shape_id || `${device.id}-${i}`,
      name: (s.region_id || s.block_id || s.shape_id || `Region ${i + 1}`).replace(/_/g, " "),
      x: Math.round((s.x / cw) * 280 + 10),
      y: Math.round((s.y / ch) * 156 + 12),
      width: Math.max(12, Math.round((s.width / cw) * 280)),
      height: Math.max(8, Math.round((s.height / ch) * 156)),
      material: (device.material_slots && device.material_slots[i % device.material_slots.length]) || "",
      doping: "",
      terminal: "",
      role: s.role,
    }));
  }
  const spec = getDeviceSpec(device.id);
  return spec.blocks.map((blk, i) => ({
    id: `${device.id}-${i}`,
    name: blk.name,
    x: Math.round((blk.x / 225) * 260 + 20),
    y: Math.round((1 - (blk.z + blk.h) / 105) * 140 + 15),
    width: Math.max(14, Math.round((blk.w / 225) * 260)),
    height: Math.max(8, Math.round((blk.h / 105) * 140)),
    material: "",
    doping: "",
    terminal: "",
  }));
}

export function createDraftFromDevice(
  device: DeviceSummary,
  customName?: string,
  backendDesignId?: string,
): Draft {
  const id = crypto.randomUUID();
  const draft: Draft = {
    id,
    name: (customName || `${device.name} copy`).trim(),
    templateId: device.id,
    backendDesignId,
    version: 1,
    date: new Date().toISOString(),
    regions: regionsFromDevice(device),
  };
  const current = readDrafts();
  saveDrafts([...current, draft]);
  sessionStorage.setItem("aimed.edit", id);
  return draft;
}

const COLORS = [
  "#52768e",
  "#4597a6",
  "#9983b6",
  "#77b49a",
  "#bfd7d7",
  "#c89759",
  "#e69d73",
  "#79b2e8",
];

export default function Studio({
  page,
  onDraftChange,
}: {
  page: string;
  onDraftChange?: (draft: Draft, selectedRegion?: Region) => void;
}) {
  const devicesQuery = useDevices("");
  const devices = devicesQuery.data?.items || [];
  const [list, L] = useState(readDrafts),
    [draft, D] = useState<Draft>(
      () =>
        readDrafts().find((x) => x.id === sessionStorage.getItem("aimed.edit")) || {
          id: crypto.randomUUID(),
          name: "Planar MOSFET sketch",
          templateId: "sic_planar_mosfet",
          version: 0,
          date: "",
          regions: structuredClone(seed),
        },
    ),
    [addTemplateId, setAddTemplateId] = useState("sic_planar_mosfet"),
    [sel, S] = useState(() => draft.regions[0]?.id || "1"),
    [past, P] = useState<Draft[]>([]),
    [future, F] = useState<Draft[]>([]),
    [msg, M] = useState(""),
    [readinessInfo, setReadinessInfo] = useState<{ readiness?: Record<string, boolean>; blocking_errors?: string[] } | null>(null);

  useEffect(() => {
    const edited = readDrafts().find((x) => x.id === sessionStorage.getItem("aimed.edit"));
    if (edited && edited.id !== draft.id) {
      D(edited);
      S(edited.regions[0]?.id || "");
    }
  }, [page]);

  const r = draft.regions.find((x) => x.id === sel);

  useEffect(() => {
    onDraftChange?.(draft, r);
  }, [draft, r?.id, r?.name, r?.x, r?.y, r?.width, r?.height, r?.material]);

  function change(v: Draft) {
    P([...past, draft]);
    F([]);
    D(v);
    M("Unsaved changes");
  }
  function update(k: string, v: string | number) {
    change({
      ...draft,
      regions: draft.regions.map((x) => (x.id === sel ? { ...x, [k]: v } : x)),
    });
  }
  function persist(v: Draft[]) {
    saveDrafts(v);
    L(v);
  }
  function open(id: string) {
    sessionStorage.setItem("aimed.edit", id);
    location.hash = "/studio";
  }

  if (page === "designs")
    return (
      <section className="panel inset">
        <small>BROWSER WORKSPACE</small>
        <h3>Local schematic drafts</h3>
        <p>Each cloned chip or custom design keeps its own geometry and region list.</p>
        <a className="btn" href="#/add">
          Add design
        </a>
        {list.map((d) => (
          <div className="result" key={d.id}>
            <h3>{d.name}</h3>
            <p>
              {d.templateId ? `Architecture: ${d.templateId} · ` : ""}
              {d.regions.length} regions · Version {d.version} · {d.date}
            </p>
            <div className="actions">
              <button onClick={() => open(d.id)}>Edit</button>
              <button
                onClick={() =>
                  persist([
                    ...list,
                    {
                      ...d,
                      id: crypto.randomUUID(),
                      name: d.name + " copy",
                      version: 1,
                    },
                  ])
                }
              >
                Duplicate
              </button>
              <button onClick={() => download(d.name, d)}>Export</button>
              <button
                onClick={() => {
                  if (confirm("Delete " + d.name + "?"))
                    persist(list.filter((x) => x.id !== d.id));
                }}
              >
                Delete
              </button>
            </div>
          </div>
        ))}
      </section>
    );

  if (page === "add")
    return (
      <form
        className="panel inset"
        onSubmit={(e) => {
          e.preventDefault();
          const chosen = devices.find((d) => d.id === addTemplateId);
          const newRegions =
            addTemplateId === "sic_planar_mosfet" && !chosen?.geometry_blueprint?.shapes?.length
              ? structuredClone(seed)
              : chosen
                ? regionsFromDevice(chosen)
                : structuredClone(seed);
          const id = crypto.randomUUID();
          const next: Draft = {
            ...draft,
            id,
            templateId: addTemplateId,
            regions: newRegions,
            version: 1,
            date: new Date().toISOString(),
          };
          persist([...list, next]);
          open(id);
        }}
      >
        <small>NEW ARCHITECTURE DRAFT</small>
        <label>
          Design name
          <input
            required
            value={draft.name}
            onChange={(e) => D({ ...draft, name: e.target.value })}
          />
        </label>
        <label>
          Base architecture template
          <select
            value={addTemplateId}
            onChange={(e) => setAddTemplateId(e.target.value)}
          >
            <option value="sic_planar_mosfet">4H-SiC Planar MOSFET (default)</option>
            {devices
              .filter((d) => d.id !== "sic_planar_mosfet")
              .map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.category?.replace(/_/g, " ")})
                </option>
              ))}
          </select>
        </label>
        <p>
          Start with a unique 2D + 3D architectural layout seeded from the chosen template.
        </p>
        <button className="primary">Create draft</button>
      </form>
    );

  return (
    <section className="panel inset">
      <div className="panelhead">
        <div>
          <small>ARCHITECTURE & SCHEMATIC EDITOR</small>
          {draft.templateId && <span className="tag" style={{ marginLeft: 10 }}>{draft.templateId}</span>}
        </div>
        {draft.backendDesignId && <span className="tag">Backend ID: {draft.backendDesignId}</span>}
      </div>
      <label>
        Design name
        <input
          value={draft.name}
          onChange={(e) => change({ ...draft, name: e.target.value })}
        />
      </label>
      <div className="labgrid">
        <svg className="editor" viewBox="0 0 300 180">
          {draft.regions.map((v, i) => (
            <g key={v.id}>
              <rect
                role="button"
                aria-label={v.name}
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter") S(v.id);
                }}
                onClick={() => S(v.id)}
                x={v.x}
                y={v.y}
                width={v.width}
                height={v.height}
                fill={COLORS[i % COLORS.length]}
                stroke={v.id === sel ? "white" : "#19222b"}
                strokeWidth={v.id === sel ? 2 : 1}
              />
              {v.width >= 38 && v.height >= 14 && (
                <text
                  x={v.x + v.width / 2}
                  y={v.y + v.height / 2 + 3}
                  textAnchor="middle"
                  fontSize="7"
                  fill="#0b1116"
                  fontWeight="600"
                  pointerEvents="none"
                >
                  {v.name.slice(0, 14)}
                </text>
              )}
            </g>
          ))}
        </svg>
        <div className="viewport" style={{ minHeight: 220 }}>
          <Device
            designId={draft.templateId}
            selected={r?.name}
            select={(name) => {
              const hit = draft.regions.find((reg) => reg.name === name);
              if (hit) S(hit.id);
            }}
            blueprint={{
              coordinate_space: { width: 300, height: 180 },
              shapes: draft.regions.map((reg) => ({
                shape_id: reg.id,
                region_id: reg.name,
                x: reg.x,
                y: reg.y,
                width: reg.width,
                height: reg.height,
                role: reg.role,
              })),
            }}
          />
        </div>
      </div>
      <div className="toolbar">
        <button
          disabled={!past.length}
          onClick={() => {
            F([draft, ...future]);
            D(past[past.length - 1]);
            P(past.slice(0, -1));
          }}
        >
          Undo
        </button>
        <button
          disabled={!future.length}
          onClick={() => {
            P([...past, draft]);
            D(future[0]);
            F(future.slice(1));
          }}
        >
          Redo
        </button>
        <button
          onClick={() => {
            const id = crypto.randomUUID();
            change({
              ...draft,
              regions: [
                ...draft.regions,
                {
                  ...seed[0],
                  id,
                  name: "New region",
                  x: 10,
                  y: 10,
                  width: 36,
                  height: 18,
                },
              ],
            });
            S(id);
          }}
        >
          Add region
        </button>
        <button
          disabled={!r}
          onClick={() =>
            change({
              ...draft,
              regions: draft.regions.filter((x) => x.id !== sel),
            })
          }
        >
          Delete region
        </button>
      </div>
      {r && (
        <div className="formrow">
          {(
            [
              "name",
              "x",
              "y",
              "width",
              "height",
              "material",
              "doping",
              "terminal",
            ] as const
          ).map((k) => (
            <label key={k}>
              {k}
              {typeof r[k] === "number" ? " (drawing units)" : ""}
              <input
                type={typeof r[k] === "number" ? "number" : "text"}
                value={r[k]}
                onChange={(e) =>
                  update(
                    k,
                    typeof r[k] === "number"
                      ? Math.max(
                          k === "width" || k === "height" ? 1 : 0,
                          +e.target.value,
                        )
                      : e.target.value,
                  )
                }
              />
            </label>
          ))}
        </div>
      )}
      <div className="actions">
        <button
          className="primary"
          onClick={() => {
            const v = {
              ...draft,
              date: new Date().toISOString(),
              version: draft.version + 1,
            };
            persist([...readDrafts().filter((x) => x.id !== v.id), v]);
            D(v);
            sessionStorage.setItem("aimed.edit", v.id);
            M("Saved version " + v.version);
          }}
        >
          Save schematic
        </button>
        <button
          type="button"
          className="btn"
          onClick={async () => {
            try {
              let did = draft.backendDesignId;
              if (!did) {
                const tpl = draft.templateId || "sic_planar_mosfet";
                const cloned = await request<{ design_id: string }>(`/api/v1/designs/from-template/${encodeURIComponent(tpl)}`, undefined, { name: draft.name });
                did = cloned.design_id;
                const updated = { ...draft, backendDesignId: did };
                persist([...readDrafts().filter((x) => x.id !== updated.id), updated]);
                D(updated);
              }
              const rep = await request<{ readiness: Record<string, boolean>; blocking_errors: string[] }>(`/api/v1/designs/${did}/validate`, undefined, {});
              setReadinessInfo(rep);
              M(`Synced & validated in backend (${did})`);
            } catch (e) {
              M(e instanceof Error ? e.message : String(e));
            }
          }}
        >
          Validate in backend
        </button>
      </div>
      <p role="status">{msg}</p>
      {readinessInfo?.readiness && (
        <div className="inset" style={{ padding: 12 }}>
          <small>BACKEND 10-STAGE READINESS</small>
          <p>{Object.entries(readinessInfo.readiness).map(([k, v]) => `${k}: ${v ? "READY" : "NO"}`).join(" · ")}</p>
          {readinessInfo.blocking_errors?.length ? <p role="alert">{readinessInfo.blocking_errors[0]}</p> : null}
        </div>
      )}
    </section>
  );
}
