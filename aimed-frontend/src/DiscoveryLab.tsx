import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import katex from "katex";
import "katex/dist/katex.min.css";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { download, request } from "./api";

type Config = { scenario: string; n: number; temperature: number; stress: number; noise: number;
  seed: number; library: string; algorithm: string };
type Candidate = { name: string; terms: string[]; rank: number; expression: string | null;
  train_rmse: number | null; validation_rmse: number | null; test_rmse: number | null;
  complexity: number; admissible: boolean | null; score: number | null };
type Fisher = { rank: number; size: number; condition: number | null; regularized_condition: number;
  matrix: number[][]; correlation: (number | null)[][]; singular_values: number[];
  eigenvalues: number[]; sensitivity_norms: number[]; standard_errors: (number | null)[] };
type Run = { run_id: string; dataset_id: string; validation_status: string; configuration: Config;
  counts: { train: number; validation: number; heldout: number }; observations: Point[];
  diagnostics: { selected: Candidate | null; candidates: Candidate[]; fisher: Fisher; library_fisher: Fisher;
    structural: string; practical: string; design_alias: string | null; selection_rule: string;
    alias_witness: { combined_linear_slope: number; representatives: number[][]; maximum_training_prediction_gap: number } | null;
    coefficient_intervals: { term: string; estimate: number; profile_ci95: number[] }[];
    algorithm_note: string | null };
  evaluation: { reference_equation: string; relative_equation_error: number | null;
    heldout: Point[]; coefficients: { term: string; estimate: number; reference: number;
      absolute_error: number; relative_error: number | null }[] };
};
type Point = { theta: number; stress: number; observed: number; reference?: number; predicted?: number; residual?: number };
type Intervention = { before: Run; after: Run; policy: string;
  recommendations: { step: number; theta: number; stress: number; information_gain: number }[] };

const endpoint = "/api/v1/research/p0";
const labels = ["a₀", "a₁", "a₂", "a₃"];
const format = (value: number | null | undefined) => value == null ? "—" : value.toPrecision(4);
const termLabel: Record<string, string> = { "1": "1", theta: "θ", s: "s", "theta*s": "θs", "theta^2": "θ²", "s^2": "s²" };
const numberFields = [
  ["n", "Training observations", 12, 512, 1], ["temperature", "Maximum normalized temperature θ", .02, .8, .01],
  ["stress", "Maximum absolute normalized stress s", .05, 1, .01], ["noise", "Noise standard deviation", 0, .2, .001],
  ["seed", "Random seed", 0, 4294967295, 1],
] as const;

function MathExpression({ latex }: { latex: string }) {
  return <div className="p0-equation" dangerouslySetInnerHTML={{
    __html: katex.renderToString(`\\mu/\\mu_0 = ${latex}`, { throwOnError: false, output: "htmlAndMathml" }),
  }} />;
}

function Matrix({ values, title }: { values: (number | null)[][]; title: string }) {
  const max = Math.max(1e-12, ...values.flatMap(row => row.map(v => Math.abs(v ?? 0))));
  return <table className="p0-matrix"><caption>{title}</caption><thead><tr><th />{labels.map(label => <th key={label}>{label}</th>)}</tr></thead>
    <tbody>{values.map((row, i) => <tr key={i}><th>{labels[i]}</th>{row.map((value, j) =>
      <td key={j} style={{ backgroundColor: value == null ? undefined : `rgba(${value < 0 ? "236,116,110" : "55,185,199"},${Math.abs(value)/max*.38})` }}>{format(value)}</td>)}</tr>)}</tbody></table>;
}

function Points({ data, x, y, label, diagonal = false }: { data: Point[]; x: keyof Point; y: keyof Point;
  label: string; diagonal?: boolean }) {
  const points = data.filter(row => row[y] != null);
  const values = points.flatMap(row => [Number(row[x]), Number(row[y])]);
  const bounds = values.length ? [Math.min(...values), Math.max(...values)] : [0, 1];
  const guide = bounds.map(v => ({ [x]: v, [y]: v }));
  return <div role="img" aria-label={label} className="p0-chart">
    <ResponsiveContainer width="100%" height={240}><ScatterChart margin={{ bottom: 16, left: 4, right: 10 }}>
      <CartesianGrid stroke="#2a4051" />
      <XAxis type="number" dataKey={x} name={x} stroke="#a9bdcb" domain={diagonal ? bounds : ["auto", "auto"]} tickFormatter={v => Number(v).toFixed(2)} label={{ value: x, position: "bottom", fill: "#a9bdcb" }} />
      <YAxis type="number" dataKey={y} name={y} stroke="#a9bdcb" domain={diagonal ? bounds : ["auto", "auto"]} tickFormatter={v => Number(v).toFixed(2)} label={{ value: y, angle: -90, position: "insideLeft", fill: "#a9bdcb" }} />
      <Tooltip formatter={v => format(Number(v))} />
      {diagonal && <Scatter name="Identity" data={guide} line shape={() => <g />} fill="#91a4b6" isAnimationActive={false} />}
      <Scatter name={label} data={points} fill="#39c6cb" isAnimationActive={false} />
    </ScatterChart></ResponsiveContainer>
  </div>;
}

function Spectrum({ fisher }: { fisher: Fisher }) {
  const data = fisher.singular_values.map((value, i) => ({ key: `σ${i+1}`, value,
    log10: Math.log10(Math.max(value / fisher.singular_values[0], 1e-12)) }));
  return <><div role="img" aria-label="Normalized singular-value spectrum"><ResponsiveContainer width="100%" height={140}>
    <BarChart data={data}><XAxis dataKey="key" /><YAxis domain={[-12, 0]} /><Tooltip formatter={(_, __, item) => format(item.payload.value)} />
      <Bar dataKey="log10" fill="#39c6cb" isAnimationActive={false} /></BarChart>
  </ResponsiveContainer></div><p className="p0-muted">log₁₀ relative singular values. Display floor 10⁻¹².</p></>;
}

export default function DiscoveryLab() {
  const catalogue = useQuery({ queryKey: ["p0-catalogue"], queryFn: () =>
    request<{ scenarios: Record<string, string>; defaults: Config }>(endpoint + "/scenarios") });
  const [draft, setDraft] = useState<Partial<Config>>({});
  const [run, setRun] = useState<Run>();
  const [comparison, setComparison] = useState<Intervention>();
  const [variants, setVariants] = useState<Run[]>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [presentation, setPresentation] = useState(false);
  const [revealed, setRevealed] = useState(false);
  const [viewBefore, setViewBefore] = useState(false);
  const config = catalogue.data && { ...catalogue.data.defaults, ...draft };
  const current = (viewBefore ? comparison?.before : comparison?.after) ?? run;
  const details = current?.diagnostics;
  const fisher = details?.fisher;
  const selected = details?.selected;
  const coefficientTable = current && details!.coefficient_intervals.length > 0 &&
    <table><thead><tr><th>Term</th><th>Estimate</th><th>95% profile interval</th>{revealed && <th>Relative error</th>}</tr></thead>
      <tbody>{details!.coefficient_intervals.map(row => <tr key={row.term}>
        <td>{termLabel[row.term]}</td><td>{format(row.estimate)}</td><td>{row.profile_ci95.map(format).join(" to ")}</td>
        {revealed && <td>{format(current.evaluation.coefficients.find(c => c.term === row.term)?.relative_error)}</td>}
      </tr>)}</tbody></table>;

  async function execute(intervene: boolean) {
    if (!config || (intervene && !run)) return;
    setError(""); setBusy(intervene ? "Selecting and evaluating additional conditions…" : "Running discovery…");
    try {
      if (intervene && run) {
        setComparison(await request<Intervention>(endpoint + "/intervention", undefined, run.configuration));
        setViewBefore(false);
      }
      else {
        const result = await request<Run>(endpoint + "/run", undefined, config);
        setRun(result); setComparison(undefined); setRevealed(false); setVariants(undefined);
      }
    } catch (e) { setError(String(e)); } finally { setBusy(""); }
  }

  async function compareScenarios() {
    if (!config) return;
    setBusy("Comparing observation geometries…"); setError("");
    try {
      const cases = await Promise.all(["identifiable", "confounded", "near"].map(scenario =>
        request<Run>(endpoint + "/run", undefined, { ...config, scenario, algorithm: "stlsq", library: "quadratic" })));
      setVariants(cases);
    } catch (e) { setError(String(e)); } finally { setBusy(""); }
  }

  return <section className={`panel inset p0-lab ${presentation ? "p0-present" : ""}`}>
    <div className="p0-header">
      <div><small>SYNTHETIC MOBILITY BENCHMARK</small><h2>Equation Discovery &amp; Identifiability Lab</h2></div>
      <button type="button" onClick={() => setPresentation(!presentation)}>{presentation ? "Exit presentation" : "Presentation mode"}</button>
    </div>
    <p role="status">{error || String(catalogue.error ?? "") || busy || (current ? current.validation_status : "Choose an observation design to begin.")}</p>
    <div className="p0-layout">
      {!presentation && config && <section className="p0-block p0-config">
        <h3>Observation design</h3>
        <form onSubmit={event => { event.preventDefault(); void execute(false); }}>
          <label>Scenario<select value={config.scenario} onChange={e => setDraft({ ...draft, scenario: e.target.value })}>
            {Object.entries(catalogue.data!.scenarios).map(([key, name]) => <option value={key} key={key}>{name}</option>)}
          </select></label>
          {numberFields.map(([key, name, min, max, step]) => <label key={key}>{name}
            <input type="number" min={min} max={max} step={step} required value={config[key]}
              onChange={e => setDraft({ ...draft, [key]: e.target.valueAsNumber })} /></label>)}
          <label>Candidate library<select value={config.library} onChange={e => setDraft({ ...draft, library: e.target.value })}>
            <option value="quadratic">Quadratic with interaction</option><option value="interaction">Linear with interaction</option>
            <option value="additive">Additive linear only</option></select></label>
          <label>Discovery algorithm<select value={config.algorithm} onChange={e => setDraft({ ...draft, algorithm: e.target.value })}>
            <option value="stlsq">STLSQ with candidate ranking</option><option value="library">Structured library ranking</option>
            <option value="pysindy">PySINDy STLSQ</option><option value="pysr">PySR polynomial candidate</option></select></label>
          <button className="p0-primary" disabled={!!busy}>Run discovery</button>
        </form>
        <button disabled={!!busy} onClick={() => void compareScenarios()}>Compare observation designs</button>
        <a href="#/discovery">Saved PDE discovery benchmarks</a>
      </section>}
      <section className="p0-block">
        <h3>Selected candidate</h3>
        {current && <p className="p0-muted">{current.configuration.scenario}{comparison && !viewBefore ? " + intervention" : ""} · {current.configuration.library} library · {current.counts.train} train / {current.counts.validation} selection / {current.counts.heldout} held out · σnoise {current.configuration.noise} · run {current.run_id}</p>}
        {selected?.expression ? <MathExpression latex={selected.expression} /> : <p>Selection needs an admissible fit to observations.</p>}
        {current && <>
          {details!.design_alias && <p>{details!.design_alias}</p>}
          {details!.alias_witness && !presentation && <details>
            <summary>Two indistinguishable coefficient pairs</summary>
            <p>The fitted combined slope a₁ + 2a₂ is {format(details!.alias_witness.combined_linear_slope)}. These are representatives of the same family.</p>
            <table><thead><tr><th>Representative</th>{labels.map(label => <th key={label}>{label}</th>)}</tr></thead><tbody>
              {details!.alias_witness.representatives.map((row, i) => <tr key={i}><th>{i + 1}</th>
                {row.map((value, j) => <td key={j}>{format(value)}</td>)}</tr>)}
            </tbody></table>
            <p>Maximum prediction gap on training observations {format(details!.alias_witness.maximum_training_prediction_gap)}.</p>
          </details>}
          <p>Independent held-out RMSE <strong>{format(selected?.test_rmse)}</strong></p>
          <button onClick={() => setRevealed(!revealed)}>{revealed ? "Hide synthetic reference" : "Reveal synthetic reference"}</button>{" "}
          {!presentation && <button disabled={!!busy || !!comparison} onClick={() => void execute(true)}>Design additional experiment</button>}
          {revealed && <><h4>Planted synthetic reference</h4><MathExpression latex={current.evaluation.reference_equation} />
            <p>Relative equation error on independent conditions {format(current.evaluation.relative_equation_error)}</p></>}
          <Points data={current.evaluation.heldout} x="observed" y="predicted" label="Held-out observed versus predicted output" diagonal />
          {!presentation && coefficientTable}
          {revealed && current.evaluation.coefficients.length > 0 && !presentation && <div role="img" aria-label="Coefficient recovery chart">
            <ResponsiveContainer width="100%" height={180}><BarChart data={current.evaluation.coefficients}><XAxis dataKey="term" />
              <YAxis /><Tooltip /><Legend /><Bar dataKey="reference" fill="#a5a1fa" /><Bar dataKey="estimate" fill="#39c6cb" /></BarChart></ResponsiveContainer>
          </div>}
          {comparison && <section className="p0-comparison">
            <h4>Before and after additional observations</h4>
            <p>{comparison.recommendations.length} synthetic observations selected by {comparison.policy}.</p>
            {!presentation && <button onClick={() => setViewBefore(!viewBefore)}>{viewBefore ? "Inspect after intervention" : "Inspect before intervention"}</button>}
            <table><thead><tr><th>Dataset</th><th>FIM rank</th><th>Condition</th><th>Held-out RMSE</th></tr></thead>
              <tbody>{[comparison.before, comparison.after].map((item, i) => <tr key={item.run_id}><th>{i ? "After" : "Before"}</th>
                <td>{item.diagnostics.fisher.rank}/4</td><td>{format(item.diagnostics.fisher.condition)}</td><td>{format(item.diagnostics.selected?.test_rmse)}</td></tr>)}</tbody></table>
            {!presentation && <details><summary>Recommended conditions</summary><table><thead><tr><th>Step</th><th>θ</th><th>s</th><th>Information gain</th></tr></thead>
              <tbody>{comparison.recommendations.map(row => <tr key={row.step}><td>{row.step}</td><td>{format(row.theta)}</td><td>{format(row.stress)}</td><td>{format(row.information_gain)}</td></tr>)}</tbody></table></details>}
          </section>}
          {!presentation && <><details open><summary>Why this candidate?</summary>
            <p>{details!.selection_rule} The independent test set scores candidates after selection.</p>
            <p>{selected ? `Included ${selected.terms.map(t => termLabel[t]).join(", ")}. Excluded ${Object.keys(termLabel).filter(t => !selected.terms.includes(t)).map(t => termLabel[t]).join(", ") || "none"}.` : "No candidate passed the fit checks."}</p>
            <p>{details!.algorithm_note}</p>
            <div className="p0-scroll"><table><thead><tr><th>Candidate</th><th>Train RMSE</th><th>Selection RMSE</th><th>Test RMSE</th><th>Rank</th><th>Positive</th></tr></thead>
              <tbody>{details!.candidates.map(row => <tr key={row.name}><th>{row.name}{row.name === selected?.name && " · selected"}</th>
                <td>{format(row.train_rmse)}</td><td>{format(row.validation_rmse)}</td><td>{format(row.test_rmse)}</td>
                <td>{row.rank}/{row.complexity}</td><td>{row.admissible == null ? "—" : row.admissible ? "Yes" : "No"}</td></tr>)}</tbody></table></div>
          </details>
          <details><summary>Observed inputs and held-out residuals</summary>
            <Points data={current.observations} x="theta" y="stress" label="Training temperature versus stress" />
            <Points data={current.observations} x="theta" y="observed" label="Training temperature versus observed mobility" />
            <Points data={current.evaluation.heldout} x="theta" y="residual" label="Held-out residual versus temperature" />
            {revealed && <Points data={current.evaluation.heldout} x="reference" y="predicted" label="Synthetic reference versus recovered equation" diagonal />}
          </details><button onClick={() => download(current.run_id, comparison ?? current)}>Export computed run</button></>}
        </>}
      </section>
      {fisher && <section className="p0-block p0-diagnostics">
        <h3>Identifiability</h3>
        <div className="p0-metrics"><div><small>FIM rank</small><strong>{fisher.rank}/{fisher.size}</strong></div>
          <div><small>Condition number</small><strong>{fisher.condition == null ? "Singular" : format(fisher.condition)}</strong></div></div>
        <p>{details!.structural}</p><p>{details!.practical}</p>
        {presentation && coefficientTable}
        {!presentation && <>
          <p className="p0-muted">Unregularized four-term diagnostic. Ridge condition {format(fisher.regularized_condition)}. Selected library rank {details!.library_fisher.rank}/{details!.library_fisher.size}.</p>
          <Matrix values={fisher.matrix} title="Fisher information" />
          <Spectrum fisher={fisher} />
          <Matrix values={fisher.correlation} title="Parameter correlation" />
          <div role="img" aria-label="Weighted sensitivity norms"><ResponsiveContainer width="100%" height={130}>
            <BarChart data={labels.map((key, i) => ({ key, sensitivity: fisher.sensitivity_norms[i] }))}>
              <XAxis dataKey="key" /><YAxis /><Tooltip /><Bar dataKey="sensitivity" fill="#39c6cb" isAnimationActive={false} /></BarChart>
          </ResponsiveContainer></div>
          <table><caption>Information eigenvalues and local uncertainty</caption><tbody>
            {labels.map((label, i) => <tr key={label}><th>{label}</th><td>SE {format(fisher.standard_errors[i])}</td><td>λ{i+1} {format(fisher.eigenvalues[i])}</td></tr>)}
          </tbody></table>
          <p className="p0-muted">Repeating samples along the same input relation leaves its null direction unresolved.</p>
        </>}
      </section>}
    </div>
    {variants && !presentation && <section className="p0-block"><h3>Observation geometry comparison</h3>
      <table><thead><tr><th>Scenario</th><th>Rank</th><th>Condition</th><th>Interaction SE</th><th>Practical status</th></tr></thead>
        <tbody>{variants.map(item => <tr key={item.run_id}><th>{item.configuration.scenario}</th><td>{item.diagnostics.fisher.rank}/4</td>
          <td>{format(item.diagnostics.fisher.condition)}</td><td>{format(item.diagnostics.fisher.standard_errors[3])}</td><td>{item.diagnostics.practical}</td></tr>)}</tbody></table>
    </section>}
  </section>;
}
