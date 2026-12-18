import { useState } from "react";
import type { Entry } from "./Lab";
export function RunComparison({
  runs,
  active,
}: {
  runs: Entry[];
  active: Entry;
}) {
  const [id, S] = useState("");
  if (runs.length < 2) return null;
  const rest = runs.filter((r) => r.run.id !== active.run.id),
    ref = rest.find((r) => r.run.id === id) || rest[0];
  const peak = (e: Entry, i: number) =>
    e.run.fields.reduce(
      (a, frame) => Math.max(a, ...frame[i].flat()),
      -Infinity,
    );
  return (
    <>
      <h3>Reference versus selected experiment</h3>
      <label>
        Reference run
        <select value={ref.run.id} onChange={(e) => S(e.target.value)}>
          {rest.map((r) => (
            <option key={r.run.id}>{r.run.id}</option>
          ))}
        </select>
      </label>
      <table>
        <thead>
          <tr>
            <th>Quantity (1)</th>
            <th>Reference</th>
            <th>Selected</th>
            <th>Difference</th>
          </tr>
        </thead>
        <tbody>
          {[
            ...(["bias", "ambient", "bend"] as const).map(
              (k) => [k, ref.config[k], active.config[k]] as const,
            ),
            ...["Peak current density", "Peak temperature", "Peak stress"].map(
              (s, i) => [s, peak(ref, i), peak(active, i)] as const,
            ),
          ].map(([name, a, b]) => (
            <tr key={name}>
              <th>{name}</th>
              <td>{a.toPrecision(4)}</td>
              <td>{b.toPrecision(4)}</td>
              <td>{(b - a).toPrecision(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
