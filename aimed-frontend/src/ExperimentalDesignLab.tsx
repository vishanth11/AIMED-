import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { download, request } from "./api";

type Candidate = {
  experiment_id: string; theta: number; s_recon: number; information_gain: number;
  rank: number; condition_number: number | null; minimum_eigenvalue: number;
  trace_reduction: number; discrimination: number; feasibility: string; reason: string;
};
type Event = {
  sequence: number; state: string; operator: string; created_at: string;
  payload: {
    device_id?: string; source?: string; candidates?: Candidate[]; policy_picks?: Record<string, string>;
    candidate?: Candidate; analysis?: object; after?: object; csv?: string;
  };
};
const path = "/api/v1/experimental-design";

async function fields(form: HTMLFormElement) {
  const data = new FormData(form);
  const values: Record<string, unknown> = Object.fromEntries(data);
  if (values.csv instanceof File) values.csv = await values.csv.text();
  return values;
}

function UploadFields({ physical = false }: { physical?: boolean }) {
  return <>
    <label>Dataset ID <input required name="dataset_id" /></label>{" "}
    <label>Sensor metadata <input required name="sensor" /></label>{" "}
    <label>Calibration reference <input required name="calibration" /></label>{" "}
    <label>Measurement file <input required name="csv" type="file" accept=".csv,text/csv" /></label>{" "}
    {physical && <>
      <label>Specimen ID <input required name="specimen_id" /></label>{" "}
      <label>Experiment ID <input required name="experiment_id" /></label>{" "}
      <label>Actual conditions reference <input required name="condition_ref" /></label>{" "}
      <label>Raw parent record reference <input required name="raw_parent_ref" /></label>{" "}
      <label>Acquisition timestamp <input required name="acquired_at" placeholder="ISO 8601 with offset" /></label>
    </>}
  </>;
}

export default function ExperimentalDesignLab() {
  const [campaign, setCampaign] = useState("");
  const [operator, setOperator] = useState("");
  const [source, setSource] = useState("SIMULATED");
  const [candidate, setCandidate] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const list = useQuery({ queryKey: ["design-loops"], queryFn: ({ signal }) => request<string[]>(path, signal) });
  const detail = useQuery({ queryKey: ["design-loop", campaign], enabled: !!campaign,
    queryFn: ({ signal }) => request<Event[]>(`${path}/${campaign}`, signal) });
  const events = detail.data ?? [];
  const state = events.at(-1)?.state;
  const recommendation = [...events].reverse().find(e => e.state === "RECOMMENDED");
  const approval = [...events].reverse().find(e => e.state === "APPROVED");
  const analysis = [...events].reverse().find(e => e.state === "ANALYZED");

  async function submit(body: Record<string, unknown>, creating = false) {
    setBusy(true); setError("");
    try {
      const result = await request<{ campaign: string }>(creating ? path : `${path}/${campaign}`, undefined, { ...body, operator });
      if (creating) { setCampaign(result.campaign); await list.refetch(); }
      else await detail.refetch();
    } catch (e) { setError(String(e)); } finally { setBusy(false); }
  }

  async function handle(form: HTMLFormElement, action: string) {
    try {
      const values = await fields(form);
      if (action === "recommend") {
        values.candidates = JSON.parse(String(values.candidates));
      }
      if (action === "create" && values.limits) {
        values.limits = JSON.parse(String(values.limits));
      } else {
        delete values.limits;
      }
      for (const key of ["verified", "quality_checked"]) {
        if (key in values) values[key] = values[key] === "on";
      }
      await submit({ ...values, action }, action === "create");
    } catch (e) { setError(String(e)); }
  }

  const disabled = busy || !operator.trim();
  return <section className="card" style={{ padding: 20 }}>
    <h2>Experimental Design Lab</h2>
    <label>Operator <input value={operator} onChange={e => setOperator(e.target.value)} /></label>{" "}
    <label>Campaign <select value={campaign} onChange={e => { setCampaign(e.target.value); setCandidate(""); }}>
      <option value="">New campaign</option>
      {list.data?.map(id => <option value={id} key={id}>{id}</option>)}
    </select></label>
    <p role="status">{error || String(list.error ?? detail.error ?? "")}</p>
    {!campaign && <form onSubmit={e => { e.preventDefault(); void handle(e.currentTarget, "create"); }}>
      <h3>Baseline observations</h3>
      <p>CSV columns in order are <code>time_s,theta,s_recon,y_norm,y_std,s_std</code>. Temperature, stress, response and their uncertainty columns use the campaign’s dimensionless normalization. Record the normalization and uncertainty method in the calibration reference.</p>
      <label>Device ID <input required name="device_id" /></label>{" "}
      <label>Provenance <select name="source" value={source} onChange={event => setSource(event.target.value)}><option value="SIMULATED">Simulated fixture</option><option value="OPERATOR_SUPPLIED_MEASUREMENT">Operator-supplied measurement</option></select></label>{" "}
      <label>Documented limits (optional JSON) <textarea name="limits" rows={2}
        placeholder='{"reference":"Procedure section","theta":[0,0.2],"s_recon":[-0.3,0.3]}' /></label>{" "}
      <UploadFields physical={source === "OPERATOR_SUPPLIED_MEASUREMENT"} />{" "}<button disabled={disabled}>Create campaign</button>
    </form>}
    {state && <p>{events[0].payload.device_id} · {events[0].payload.source} · {state}</p>}
    {state && <details><summary>Equation discovery and identifiability</summary>
      <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(analysis?.payload.after ?? events[0].payload.analysis, null, 2)}</pre>
    </details>}
    {["DRAFT", "RECOMMENDED", "ANALYZED"].includes(state ?? "") && <form onSubmit={e => { e.preventDefault(); void handle(e.currentTarget, "recommend"); }}>
      <h3>Candidate conditions</h3>
      <label>Candidate grid as JSON <textarea name="candidates" required rows={5} cols={55}
        placeholder={'[{"theta":0.1,"s_recon":0.2},{"theta":0.2,"s_recon":-0.2}]'} /></label>{" "}
      <button disabled={disabled}>{state === "RECOMMENDED" ? "Recalculate modified candidates" : "Rank candidates"}</button>
    </form>}
    {recommendation && <div style={{ overflowX: "auto" }}>
      <table><thead><tr>{["Candidate", "θ", "Normalized stress", "Information gain", "Rank", "Condition number",
        "Minimum eigenvalue", "Variance trace reduction", "Model separation", "Feasibility"].map(s => <th key={s}>{s}</th>)}</tr></thead>
        <tbody>{recommendation.payload.candidates?.map(c => <tr key={c.experiment_id}>
          <td title={c.reason}>{c.experiment_id}</td><td>{c.theta}</td><td>{c.s_recon}</td><td>{c.information_gain.toPrecision(4)}</td>
          <td>{c.rank}</td><td>{c.condition_number?.toPrecision(4) ?? "Unresolved"}</td><td>{c.minimum_eigenvalue.toPrecision(4)}</td>
          <td>{c.trace_reduction.toPrecision(4)}</td><td>{c.discrimination.toPrecision(4)}</td><td>{c.feasibility}</td>
        </tr>)}</tbody>
      </table>
      <p>{Object.entries(recommendation.payload.policy_picks ?? {}).map(([policy, pick]) => `${policy} · ${pick}`).join(" | ")}</p>
    </div>}
    {state === "RECOMMENDED" && <>
      <form onSubmit={e => { e.preventDefault(); void handle(e.currentTarget, "approve"); }}>
        <label>Recommendation <select required name="experiment_id" value={candidate} onChange={e => setCandidate(e.target.value)}>
          <option value="">Select candidate</option>
          {recommendation?.payload.candidates?.map(c => <option key={c.experiment_id}>{c.experiment_id}</option>)}
        </select></label>{" "}
        <label>Approved procedure reference <input required name="procedure_ref" /></label>{" "}
        <label><input type="checkbox" required name="verified" /> I checked the device, equipment and laboratory limits for these conditions</label>{" "}
        <button disabled={disabled}>Approve recommendation</button>
      </form>
      <form onSubmit={e => { e.preventDefault(); void handle(e.currentTarget, "reject"); }}>
        <label>Reason <input required name="reason" /></label>{" "}<button disabled={disabled}>Reject recommendation</button>
      </form>
    </>}
    {approval && <button onClick={() => download(`${campaign}-protocol`, approval)}>Export approved protocol record</button>}
    {state === "APPROVED" && <button disabled={disabled} onClick={() => void submit({ action: "await" })}>Await measurement</button>}
    {["AWAITING_MEASUREMENT", "DATA_UPLOADED"].includes(state ?? "") &&
      <form onSubmit={e => { e.preventDefault(); void handle(e.currentTarget, "upload"); }}>
        <input type="hidden" name="source" value={events[0].payload.source} />
        <UploadFields physical={events[0].payload.source === "OPERATOR_SUPPLIED_MEASUREMENT"} />{" "}<button disabled={disabled}>Upload measurement</button>
      </form>}
    {state === "DATA_UPLOADED" && <form onSubmit={e => { e.preventDefault(); void handle(e.currentTarget, "validate"); }}>
      <label>Procedure θ tolerance <input required name="theta_tolerance" type="number" min="0" step="any" /></label>{" "}
      <label>Procedure stress tolerance <input required name="stress_tolerance" type="number" min="0" step="any" /></label>{" "}
      <label><input required name="quality_checked" type="checkbox" /> Sensor quality and synchronization reviewed</label>{" "}
      <button disabled={disabled}>Validate upload</button>
    </form>}
    {state === "VALIDATED" && <button disabled={disabled} onClick={() => void submit({ action: "analyze" })}>Run updated analysis</button>}
    {state === "ANALYZED" && <button disabled={disabled} onClick={() => void submit({ action: "close" })}>Close campaign</button>}
    {analysis && <button onClick={() => download(`${campaign}-analysis`, analysis)}>Export before and after report</button>}
    {events.length > 0 && <details><summary>Campaign history</summary><ol>{events.map(event =>
      <li key={event.sequence}>{event.state} · {event.operator} · {event.created_at} UTC</li>)}</ol></details>}
  </section>;
}
