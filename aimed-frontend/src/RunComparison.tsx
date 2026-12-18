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
  const comparisons: { name: string; reference: string; selected: string; delta?: number; units: string }[] = [];
  if ("vds_V" in ref.config && "vds_V" in active.config) {
    comparisons.push(
      { name: "Drain bias", reference: ref.config.vds_V.toPrecision(4), selected: active.config.vds_V.toPrecision(4), delta: active.config.vds_V - ref.config.vds_V, units: "V" },
      { name: "Gate bias", reference: ref.config.vgs_V.toPrecision(4), selected: active.config.vgs_V.toPrecision(4), delta: active.config.vgs_V - ref.config.vgs_V, units: "V" },
      { name: "Ambient temperature", reference: ref.config.tamb_K.toPrecision(4), selected: active.config.tamb_K.toPrecision(4), delta: active.config.tamb_K - ref.config.tamb_K, units: "K" },
      { name: "Top traction", reference: ref.config.top_traction_MPa.toPrecision(4), selected: active.config.top_traction_MPa.toPrecision(4), delta: active.config.top_traction_MPa - ref.config.top_traction_MPa, units: "MPa" },
      { name: "Mechanical boundary", reference: ref.config.side_mode, selected: active.config.side_mode, units: "—" },
    );
  } else if ("bias" in ref.config && "bias" in active.config) {
    comparisons.push(
      { name: "Legacy bias", reference: ref.config.bias.toPrecision(4), selected: active.config.bias.toPrecision(4), delta: active.config.bias - ref.config.bias, units: "nondimensional" },
      { name: "Legacy ambient offset", reference: ref.config.ambient.toPrecision(4), selected: active.config.ambient.toPrecision(4), delta: active.config.ambient - ref.config.ambient, units: "nondimensional" },
      { name: "Legacy bend", reference: ref.config.bend.toPrecision(4), selected: active.config.bend.toPrecision(4), delta: active.config.bend - ref.config.bend, units: "nondimensional" },
    );
  } else {
    comparisons.push({ name: "Operating conditions", reference: "Legacy benchmark inputs", selected: "AIMED solver inputs", units: "Not comparable" });
  }
  comparisons.push(
    { name: "Peak current density", reference: peak(ref, 0).toPrecision(4), selected: peak(active, 0).toPrecision(4), delta: peak(active, 0) - peak(ref, 0), units: "nondimensional" },
    { name: "Peak temperature rise", reference: peak(ref, 1).toPrecision(4), selected: peak(active, 1).toPrecision(4), delta: peak(active, 1) - peak(ref, 1), units: "nondimensional" },
    { name: "Peak hydrostatic stress", reference: peak(ref, 2).toPrecision(4), selected: peak(active, 2).toPrecision(4), delta: peak(active, 2) - peak(ref, 2), units: "nondimensional" },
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
            <th>Quantity</th>
            <th>Reference</th>
            <th>Selected</th>
            <th>Units</th>
            <th>Difference</th>
          </tr>
        </thead>
        <tbody>
          {comparisons.map(({ name, reference, selected, delta, units }) => (
            <tr key={name}>
              <th>{name}</th>
              <td>{reference}</td>
              <td>{selected}</td>
              <td>{units}</td>
              <td>{delta === undefined ? "—" : delta.toPrecision(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
