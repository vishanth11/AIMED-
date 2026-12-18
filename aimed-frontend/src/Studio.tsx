import { useState } from "react";
import { download } from "./api";
type Region = {
  id: string;
  name: string;
  x: number;
  y: number;
  width: number;
  height: number;
  material: string;
  doping: string;
  terminal: string;
};
type Draft = {
  id: string;
  name: string;
  version: number;
  date: string;
  regions: Region[];
};
const key = "aimed.schematic.designs";
function read(): Draft[] {
  try {
    return JSON.parse(localStorage.getItem(key) || "[]");
  } catch {
    return [];
  }
}
const seed = [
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
export default function Studio({ page }: { page: string }) {
  const [list, L] = useState(read),
    [draft, D] = useState<Draft>(
      () =>
        read().find((x) => x.id === sessionStorage.getItem("aimed.edit")) || {
          id: crypto.randomUUID(),
          name: "Planar MOSFET sketch",
          version: 0,
          date: "",
          regions: structuredClone(seed),
        },
    ),
    [sel, S] = useState("1"),
    [past, P] = useState<Draft[]>([]),
    [future, F] = useState<Draft[]>([]),
    [msg, M] = useState("");
  const r = draft.regions.find((x) => x.id === sel);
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
    localStorage.setItem(key, JSON.stringify(v));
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
        <p>Backend design management is unavailable.</p>
        <a className="btn" href="#/add">
          Add design
        </a>
        {list.map((d) => (
          <div className="result" key={d.id}>
            <h3>{d.name}</h3>
            <p>
              Version {d.version} · {d.date}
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
          const id = crypto.randomUUID();
          persist([
            ...list,
            {
              ...draft,
              id,
              regions: structuredClone(seed),
              version: 1,
              date: new Date().toISOString(),
            },
          ]);
          open(id);
        }}
      >
        <small>NEW LOCAL SCHEMATIC</small>
        <label>
          Design name
          <input
            required
            value={draft.name}
            onChange={(e) => D({ ...draft, name: e.target.value })}
          />
        </label>
        <p>
          Start with an editable planar MOSFET sketch. Geometry uses drawing
          coordinates.
        </p>
        <button className="primary">Create draft</button>
      </form>
    );
  return (
    <section className="panel inset">
      <small>LOCAL SCHEMATIC EDITOR</small>
      <label>
        Design name
        <input
          value={draft.name}
          onChange={(e) => change({ ...draft, name: e.target.value })}
        />
      </label>
      <svg className="editor" viewBox="0 0 300 180">
        {draft.regions.map((v, i) => (
          <rect
            key={v.id}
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
            fill={
              [
                "#52768e",
                "#4597a6",
                "#9983b6",
                "#77b49a",
                "#bfd7d7",
                "#c89759",
              ][i % 6]
            }
            stroke={v.id === sel ? "white" : "#19222b"}
          />
        ))}
      </svg>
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
                  x: 0,
                  y: 0,
                  width: 30,
                  height: 15,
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
      <button
        className="primary"
        onClick={() => {
          const v = {
            ...draft,
            date: new Date().toISOString(),
            version: draft.version + 1,
          };
          persist([...read().filter((x) => x.id !== v.id), v]);
          D(v);
          sessionStorage.setItem("aimed.edit", v.id);
          M("Saved version " + v.version);
        }}
      >
        Save schematic
      </button>
      <p role="status">{msg}</p>
    </section>
  );
}
