import { useId, useState } from "react";

type P = [number, number, number];

const project = ([x, y, z]: P): [number, number] => [
  260 + x * 0.95 - y * 0.83,
  122 + x * 0.33 + y * 0.49 - z,
];

export const layers = [
  "Drain contact",
  "N+ substrate",
  "N− drift",
  "P-body",
  "N+ source",
  "Gate oxide",
  "Gate electrode",
  "Source contact",
];

export type IsoBlock = {
  name: string;
  detail?: string;
  x: number;
  y: number;
  w: number;
  d: number;
  z: number;
  h: number;
  colors: [string, string, string];
  layerIdx: number;
  accent?: "grid" | "glow" | "stripes" | "tsv" | "core";
};

export type BlueprintShape = {
  shape_id?: string;
  region_id?: string;
  block_id?: string;
  kind?: string;
  x: number;
  y: number;
  width: number;
  height: number;
  role?: string;
};

export type BlueprintData = {
  coordinate_space?: { width?: number; height?: number };
  shapes?: BlueprintShape[];
};

const PALETTES: Record<string, [string, string, string]> = {
  metal: ["#cadce5", "#6a8191", "#425363"],
  gold: ["#ffca75", "#c48138", "#98602d"],
  copper: ["#e69d73", "#b86b43", "#84482a"],
  substrate: ["#477c9c", "#355b77", "#264760"],
  siSubstrate: ["#61768c", "#44576b", "#2e3d4d"],
  drift: ["#5cbed0", "#398398", "#28677e"],
  pBody: ["#ac94d4", "#796499", "#605182"],
  nSource: ["#8cd2b8", "#528d7d", "#377b6c"],
  nDrain: ["#6cd9a8", "#3e9973", "#276b50"],
  oxide: ["#d1e3e8", "#a4bbc7", "#7f95a5"],
  highK: ["#87e8e3", "#4ba8a4", "#2f7472"],
  gan: ["#7ce0f5", "#3d9eb8", "#276d82"],
  algan: ["#c6b5f5", "#8a74c9", "#614e99"],
  sige: ["#f296b4", "#b55a79", "#853b56"],
  magnetic: ["#f28b79", "#b85546", "#82372c"],
  ferro: ["#f0b4f2", "#b36cb8", "#7d4582"],
  compute: ["#6bd8cf", "#39948f", "#246663"],
  tensor: ["#f2b36b", "#b87a35", "#85521d"],
  memory: ["#9e8fe8", "#6b5db3", "#4a3e85"],
  fabric: ["#79b2e8", "#487ab0", "#2f5682"],
  io: ["#78d19e", "#469469", "#2c6646"],
  interposer: ["#5a7c94", "#3d596e", "#283f52"],
  packageSub: ["#426b5c", "#2d4d42", "#1d362d"],
  thermal: ["#a5c7d9", "#6b8c9e", "#486373"],
  passivation: ["#95b2c2", "#658191", "#475f6e"],
};

function b(
  name: string,
  detail: string,
  x: number,
  y: number,
  w: number,
  d: number,
  z: number,
  h: number,
  colors: [string, string, string],
  layerIdx: number,
  accent?: IsoBlock["accent"],
): IsoBlock {
  return { name, detail, x, y, w, d, z, h, colors, layerIdx, accent };
}

const ARCH_SPECS: Record<string, { label: string; blocks: IsoBlock[] }> = {
  sic_planar_mosfet: {
    label: "4H-SiC Planar MOSFET",
    blocks: [
      b("Drain contact", "Bottom backside ohmic drain metallization", 0, 0, 225, 155, 0, 6, PALETTES.metal, 0),
      b("N+ substrate", "Heavily doped 4H-SiC N+ wafer base", 0, 0, 225, 155, 6, 25, PALETTES.substrate, 1),
      b("N− drift", "Lightly doped blocking drift epilayer", 0, 0, 225, 155, 31, 38, PALETTES.drift, 2),
      b("P-body", "Implanted P-well forming inversion channel", 0, 0, 75, 155, 69, 10, PALETTES.pBody, 3),
      b("P-body", "Symmetric right P-well", 150, 0, 75, 155, 69, 10, PALETTES.pBody, 3),
      b("N+ source", "Left heavily doped N+ source implantation", 8, 0, 44, 155, 79, 5, PALETTES.nSource, 4),
      b("N+ source", "Right heavily doped N+ source implantation", 170, 0, 44, 155, 79, 5, PALETTES.nSource, 4),
      b("Gate oxide", "Thermally grown SiO2 gate dielectric", 54, 0, 115, 155, 80, 3, PALETTES.oxide, 5),
      b("Gate electrode", "Polysilicon gate control electrode", 61, 0, 101, 155, 83, 12, PALETTES.gold, 6),
      b("Source contact", "Top left source metallization", 5, 0, 44, 155, 84, 10, PALETTES.metal, 7),
      b("Source contact", "Top right source metallization", 173, 0, 44, 155, 84, 10, PALETTES.metal, 7),
    ],
  },

  mos_capacitor: {
    label: "MOS Capacitor (MOSCAP)",
    blocks: [
      b("Body contact", "Backside ohmic substrate contact", 20, 15, 185, 125, 0, 7, PALETTES.metal, 0),
      b("Semiconductor body", "Uniform doped silicon/SiC capacitor body", 20, 15, 185, 125, 7, 46, PALETTES.substrate, 1),
      b("Gate dielectric", "Uniform SiO2 / high-k insulator film", 20, 15, 185, 125, 53, 11, PALETTES.highK, 2),
      b("Gate electrode", "Top metal field plate electrode", 36, 28, 153, 99, 64, 18, PALETTES.gold, 3),
    ],
  },

  pn_diode: {
    label: "PN Junction Diode",
    blocks: [
      b("Cathode contact", "Bottom N-side cathode metallization", 15, 15, 195, 125, 0, 7, PALETTES.metal, 0),
      b("N-region", "Donor-doped N-type semiconductor region", 15, 15, 195, 125, 7, 36, PALETTES.drift, 1),
      b("Depletion interface", "Metallurgical PN space-charge zone", 15, 15, 195, 125, 43, 6, PALETTES.oxide, 2, "glow"),
      b("P-region", "Acceptor-doped P-type anode region", 15, 15, 195, 125, 49, 28, PALETTES.pBody, 3),
      b("Anode contact", "Top P-side anode contact pad", 45, 35, 135, 85, 77, 12, PALETTES.gold, 4),
    ],
  },

  schottky_diode: {
    label: "Schottky Barrier Diode",
    blocks: [
      b("Cathode contact", "Ohmic backside cathode metal", 10, 10, 205, 135, 0, 6, PALETTES.metal, 0),
      b("N+ substrate", "Low-resistance N+ semiconductor base", 10, 10, 205, 135, 6, 26, PALETTES.substrate, 1),
      b("N− drift epilayer", "Lightly doped drift layer setting breakdown", 10, 10, 205, 135, 32, 34, PALETTES.drift, 2),
      b("Passivation guard", "Edge-termination oxide ring", 10, 10, 28, 135, 66, 8, PALETTES.oxide, 3),
      b("Passivation guard", "Right edge-termination oxide ring", 187, 10, 28, 135, 66, 8, PALETTES.oxide, 3),
      b("Schottky metal", "High-work-function rectifying barrier metal", 38, 10, 149, 135, 66, 16, PALETTES.gold, 4, "glow"),
    ],
  },

  pin_diode: {
    label: "PiN Power Diode",
    blocks: [
      b("Cathode", "Backside cathode metallization", 15, 12, 195, 131, 0, 6, PALETTES.metal, 0),
      b("N+ emitter", "Heavily doped N+ cathode layer", 15, 12, 195, 131, 6, 16, PALETTES.nSource, 1),
      b("Intrinsic I-region", "Wide undoped drift region for conductivity modulation", 15, 12, 195, 131, 22, 46, PALETTES.highK, 2),
      b("P+ anode", "Heavily doped P+ hole-injection emitter", 15, 12, 195, 131, 68, 16, PALETTES.pBody, 3),
      b("Anode", "Top anode contact electrode", 35, 25, 155, 105, 84, 10, PALETTES.gold, 4),
    ],
  },

  planar_mosfet: {
    label: "Planar Logic MOSFET",
    blocks: [
      b("Body substrate", "P-type silicon wafer bulk", 0, 10, 225, 135, 0, 34, PALETTES.siSubstrate, 0),
      b("Channel", "Lateral surface inversion channel under gate", 72, 10, 81, 135, 34, 10, PALETTES.drift, 1, "glow"),
      b("N+ source", "Self-aligned shallow N+ source extension", 10, 10, 62, 135, 34, 14, PALETTES.nSource, 2),
      b("N+ drain", "Self-aligned shallow N+ drain extension", 153, 10, 62, 135, 34, 14, PALETTES.nDrain, 2),
      b("Gate oxide", "Thin gate dielectric film", 72, 10, 81, 135, 44, 5, PALETTES.highK, 3),
      b("Nitride spacers", "Sidewall dielectric spacers", 58, 10, 14, 135, 48, 22, PALETTES.oxide, 4),
      b("Nitride spacers", "Right sidewall dielectric spacer", 153, 10, 14, 135, 48, 22, PALETTES.oxide, 4),
      b("Gate electrode", "Salicided polysilicon/metal gate stack", 72, 10, 81, 135, 49, 22, PALETTES.gold, 5),
      b("Source/Drain contacts", "Top tungsten source contact", 16, 25, 34, 105, 48, 18, PALETTES.metal, 6),
      b("Source/Drain contacts", "Top tungsten drain contact", 175, 25, 34, 105, 48, 18, PALETTES.metal, 6),
    ],
  },

  sic_vertical_mosfet: {
    label: "SiC Vertical VDMOS",
    blocks: [
      b("Back drain", "Full-area backside drain metallization", 0, 0, 225, 155, 0, 7, PALETTES.copper, 0),
      b("N+ substrate", "Thick low-resistivity 4H-SiC N+ substrate", 0, 0, 225, 155, 7, 18, PALETTES.substrate, 1),
      b("N− drift", "Deep vertical blocking drift layer with JFET neck", 0, 0, 225, 155, 25, 44, PALETTES.drift, 2),
      b("P-body", "Left implanted P-body well", 0, 0, 82, 155, 58, 14, PALETTES.pBody, 3),
      b("P-body", "Right implanted P-body well", 143, 0, 82, 155, 58, 14, PALETTES.pBody, 3),
      b("N+ source", "Left N+ source ring", 14, 0, 42, 155, 72, 6, PALETTES.nSource, 4),
      b("N+ source", "Right N+ source ring", 169, 0, 42, 155, 72, 6, PALETTES.nSource, 4),
      b("Gate oxide", "Planar gate oxide spanning JFET region", 56, 0, 113, 155, 72, 5, PALETTES.oxide, 5),
      b("Gate", "Encapsulated gate electrode", 66, 0, 93, 155, 77, 13, PALETTES.gold, 6),
      b("Source metal", "Overlapping top source busbar", 6, 0, 48, 155, 78, 14, PALETTES.metal, 7),
      b("Source metal", "Right source busbar", 171, 0, 48, 155, 78, 14, PALETTES.metal, 7),
    ],
  },

  trench_mosfet: {
    label: "Trench Power MOSFET (UMOS)",
    blocks: [
      b("Drain", "Backside power drain terminal", 0, 0, 225, 155, 0, 6, PALETTES.metal, 0),
      b("Substrate", "Heavily doped N+ drain substrate", 0, 0, 225, 155, 6, 18, PALETTES.substrate, 1),
      b("N− drift", "Vertical N- drift epitaxial region", 0, 0, 225, 155, 24, 38, PALETTES.drift, 2),
      b("P-body", "Vertical channel P-body flanking trench", 0, 0, 80, 155, 62, 18, PALETTES.pBody, 3),
      b("P-body", "Right P-body mesa", 145, 0, 80, 155, 62, 18, PALETTES.pBody, 3),
      b("N+ source", "Left mesa N+ source cap", 12, 0, 56, 155, 80, 7, PALETTES.nSource, 4),
      b("N+ source", "Right mesa N+ source cap", 157, 0, 56, 155, 80, 7, PALETTES.nSource, 4),
      b("Trench oxide", "Conformal U-trench dielectric liner", 80, 0, 65, 155, 42, 43, PALETTES.oxide, 5),
      b("Trench gate", "Deep vertical recessed poly gate inside trench", 88, 0, 49, 155, 48, 46, PALETTES.gold, 6, "glow"),
      b("Source", "Top source contact pads", 8, 0, 54, 155, 87, 10, PALETTES.metal, 7),
      b("Source", "Right top source contact pad", 163, 0, 54, 155, 87, 10, PALETTES.metal, 7),
    ],
  },

  vertical_power_mosfet: {
    label: "Vertical Power MOSFET",
    blocks: [
      b("Drain", "Bottom heat-spreader drain plate", 0, 0, 225, 155, 0, 8, PALETTES.copper, 0),
      b("Substrate", "High-conductivity N+ drain wafer", 0, 0, 225, 155, 8, 16, PALETTES.substrate, 1),
      b("Drift", "Superjunction / vertical drift column", 0, 0, 225, 155, 24, 42, PALETTES.drift, 2, "stripes"),
      b("P-pillar", "Charge-balanced P-body column", 40, 0, 28, 155, 32, 42, PALETTES.pBody, 3),
      b("P-pillar", "Right charge-balanced P-body column", 157, 0, 28, 155, 32, 42, PALETTES.pBody, 3),
      b("Source diffusion", "Top N+ source stripes", 12, 0, 44, 155, 74, 6, PALETTES.nSource, 4),
      b("Source diffusion", "Right N+ source stripe", 169, 0, 44, 155, 74, 6, PALETTES.nSource, 4),
      b("Oxide", "Interlayer dielectric & gate oxide", 68, 0, 89, 155, 66, 8, PALETTES.oxide, 5),
      b("Gate", "Polysilicon gate strip", 78, 0, 69, 155, 74, 13, PALETTES.gold, 6),
      b("Source", "Top source metallization", 6, 0, 52, 155, 80, 12, PALETTES.metal, 7),
      b("Source", "Right source metallization", 167, 0, 52, 155, 80, 12, PALETTES.metal, 7),
    ],
  },

  jfet: {
    label: "Junction FET (JFET)",
    blocks: [
      b("Substrate", "Insulating/back-gate substrate", 0, 10, 225, 135, 0, 20, PALETTES.siSubstrate, 0),
      b("Channel", "Bulk conduction N-type JFET channel", 10, 10, 205, 135, 20, 34, PALETTES.drift, 1),
      b("P-gate", "Top diffused PN junction gate pinching channel", 68, 10, 89, 135, 42, 22, PALETTES.pBody, 2, "glow"),
      b("Source", "Left ohmic source region", 10, 20, 44, 115, 54, 14, PALETTES.metal, 3),
      b("Drain", "Right ohmic drain region", 171, 20, 44, 115, 54, 14, PALETTES.copper, 3),
      b("Gate metal", "Top gate contact finger", 82, 20, 61, 115, 64, 12, PALETTES.gold, 4),
    ],
  },

  bjt: {
    label: "Bipolar Junction Transistor (NPN)",
    blocks: [
      b("Collector contact", "Bottom collector metallization", 10, 10, 205, 135, 0, 6, PALETTES.metal, 0),
      b("Collector", "Lightly doped N-collector region", 10, 10, 205, 135, 6, 36, PALETTES.drift, 1),
      b("Base", "Thin active P-base minority-carrier region", 20, 10, 185, 135, 42, 16, PALETTES.pBody, 2, "glow"),
      b("Emitter", "Heavily doped N+ emitter mesa", 58, 22, 109, 111, 58, 16, PALETTES.nSource, 3),
      b("Base contact", "Left lateral base contact", 24, 22, 26, 111, 58, 12, PALETTES.copper, 4),
      b("Emitter contact", "Top emitter metal cap", 68, 28, 89, 99, 74, 12, PALETTES.gold, 5),
    ],
  },

  igbt: {
    label: "Insulated-Gate Bipolar Transistor",
    blocks: [
      b("Collector", "Backside collector electrode", 0, 0, 225, 155, 0, 6, PALETTES.copper, 0),
      b("P+ collector", "Hole-injecting P+ backside collector layer", 0, 0, 225, 155, 6, 14, PALETTES.pBody, 1),
      b("N− drift", "Wide lightly doped drift base with conductivity modulation", 0, 0, 225, 155, 20, 44, PALETTES.drift, 2),
      b("P-body", "Left MOS P-body well", 0, 0, 75, 155, 64, 12, PALETTES.pBody, 3),
      b("P-body", "Right MOS P-body well", 150, 0, 75, 155, 64, 12, PALETTES.pBody, 3),
      b("N+ emitter", "Left N+ emitter diffusion", 10, 0, 42, 155, 76, 6, PALETTES.nSource, 4),
      b("N+ emitter", "Right N+ emitter diffusion", 173, 0, 42, 155, 76, 6, PALETTES.nSource, 4),
      b("Gate oxide", "MOS control gate dielectric", 56, 0, 113, 155, 76, 4, PALETTES.oxide, 5),
      b("Gate", "MOS gate electrode", 66, 0, 93, 155, 80, 12, PALETTES.gold, 6),
      b("Emitter", "Top emitter contact", 6, 0, 44, 155, 82, 12, PALETTES.metal, 7),
      b("Emitter", "Right emitter contact", 175, 0, 44, 155, 82, 12, PALETTES.metal, 7),
    ],
  },

  finfet: {
    label: "3D Tri-Gate FinFET",
    blocks: [
      b("Substrate", "Bulk silicon wafer base", 0, 0, 225, 155, 0, 22, PALETTES.siSubstrate, 0),
      b("STI oxide", "Shallow trench isolation dielectric floor", 0, 0, 225, 155, 22, 12, PALETTES.oxide, 1),
      b("Source", "Raised epitaxial SiGe/Si source fin pad", 14, 48, 52, 60, 34, 34, PALETTES.nSource, 2),
      b("Drain", "Raised epitaxial drain fin pad", 159, 48, 52, 60, 34, 34, PALETTES.nDrain, 2),
      b("Fin channel", "Tall vertical 3D silicon fin protruding through STI", 40, 62, 145, 32, 34, 38, PALETTES.drift, 3, "glow"),
      b("Gate oxide", "Conformal high-k HfO2 wrapping 3 sides of fin", 84, 22, 57, 112, 34, 46, PALETTES.highK, 4),
      b("Gate", "3D wrap-around metal gate saddle over fin", 92, 14, 41, 128, 40, 52, PALETTES.gold, 5),
      b("Spacer", "Left low-k sidewall spacer", 72, 24, 12, 108, 34, 44, PALETTES.passivation, 6),
      b("Spacer", "Right low-k sidewall spacer", 141, 24, 12, 108, 34, 44, PALETTES.passivation, 6),
    ],
  },

  gaa_nanosheet: {
    label: "GAA Nanosheet FET (MBCFET)",
    blocks: [
      b("Substrate", "Bottom silicon substrate & isolation", 0, 0, 225, 155, 0, 22, PALETTES.siSubstrate, 0),
      b("Source", "Epitaxial source contact block", 12, 35, 48, 85, 22, 66, PALETTES.nSource, 1),
      b("Drain", "Epitaxial drain contact block", 165, 35, 48, 85, 22, 66, PALETTES.nDrain, 1),
      b("Nanosheet 1", "Bottom suspended silicon nanosheet channel", 52, 46, 121, 64, 28, 9, PALETTES.drift, 2, "glow"),
      b("Nanosheet 2", "Middle suspended silicon nanosheet channel", 52, 46, 121, 64, 46, 9, PALETTES.drift, 3, "glow"),
      b("Nanosheet 3", "Top suspended silicon nanosheet channel", 52, 46, 121, 64, 64, 9, PALETTES.drift, 4, "glow"),
      b("Inner spacers", "SiN inner spacers isolating S/D from gate", 60, 42, 14, 72, 24, 54, PALETTES.oxide, 5),
      b("Inner spacers", "Right SiN inner spacers", 151, 42, 14, 72, 24, 54, PALETTES.oxide, 5),
      b("Gate dielectric", "All-around HfO2 interfacial shell", 76, 30, 73, 96, 23, 58, PALETTES.highK, 6),
      b("Gate", "All-around work-function metal gate", 85, 20, 55, 116, 23, 72, PALETTES.gold, 7),
    ],
  },

  nanowire_fet: {
    label: "Gate-All-Around Nanowire FET",
    blocks: [
      b("Substrate", "BOX / substrate support base", 0, 10, 225, 135, 0, 20, PALETTES.siSubstrate, 0),
      b("Source", "Left source pad anchoring nanowires", 12, 32, 44, 90, 20, 56, PALETTES.nSource, 1),
      b("Drain", "Right drain pad anchoring nanowires", 169, 32, 44, 90, 20, 56, PALETTES.nDrain, 1),
      b("Nanowire", "Suspended cylindrical/square nanowire A", 52, 44, 121, 16, 40, 16, PALETTES.drift, 2, "glow"),
      b("Nanowire", "Suspended nanowire B", 52, 92, 121, 16, 40, 16, PALETTES.drift, 2, "glow"),
      b("Gate dielectric", "Coaxial high-k oxide sleeve", 82, 32, 61, 88, 30, 36, PALETTES.highK, 3),
      b("Gate", "Coaxial wrap-around gate block", 90, 24, 45, 104, 24, 54, PALETTES.gold, 4),
    ],
  },

  gan_hemt: {
    label: "AlGaN/GaN Power HEMT",
    blocks: [
      b("Substrate", "Si / SiC / Sapphire host substrate", 0, 0, 225, 155, 0, 16, PALETTES.siSubstrate, 0),
      b("Nucleation", "AlN strain-relief nucleation layer", 0, 0, 225, 155, 16, 8, PALETTES.oxide, 1),
      b("GaN buffer", "Semi-insulating GaN buffer epilayer", 0, 0, 225, 155, 24, 26, PALETTES.substrate, 2),
      b("2DEG channel", "High-mobility 2D electron gas polarization sheet", 0, 0, 225, 155, 50, 5, PALETTES.gan, 3, "glow"),
      b("AlGaN barrier", "Wide-bandgap AlGaN piezoelectric barrier", 0, 0, 225, 155, 55, 12, PALETTES.algan, 4),
      b("Passivation", "Si3N4 surface passivation layer", 46, 0, 133, 155, 67, 8, PALETTES.passivation, 5),
      b("Source", "Alloyed ohmic source contact", 8, 12, 36, 131, 67, 16, PALETTES.metal, 6),
      b("Gate", "T-shaped Schottky gate with field plate", 74, 12, 42, 131, 75, 16, PALETTES.gold, 7),
      b("Drain", "Offset high-voltage drain contact", 181, 12, 36, 131, 67, 16, PALETTES.copper, 8),
    ],
  },

  sige_hbt: {
    label: "SiGe Heterojunction Bipolar (HBT)",
    blocks: [
      b("Isolation", "Deep trench oxide isolation tub", 0, 0, 225, 155, 0, 16, PALETTES.oxide, 0),
      b("Collector", "N-type silicon sub-collector & pedestal", 14, 14, 197, 127, 16, 26, PALETTES.drift, 1),
      b("SiGe base", "Strained graded-Ge SiGe base layer", 22, 14, 181, 127, 42, 12, PALETTES.sige, 2, "glow"),
      b("Emitter", "Poly-Si narrow emitter finger", 68, 26, 89, 103, 54, 18, PALETTES.nSource, 3),
      b("Base contact", "Extrinsic P+ base contacts", 26, 26, 28, 103, 54, 14, PALETTES.metal, 4),
      b("Emitter contact", "RF emitter metallization", 76, 32, 73, 91, 72, 14, PALETTES.gold, 5),
    ],
  },

  soi_mosfet: {
    label: "FD-SOI MOSFET",
    blocks: [
      b("Handle wafer", "Mechanical silicon handle wafer", 0, 0, 225, 155, 0, 22, PALETTES.siSubstrate, 0),
      b("Buried oxide (BOX)", "Continuous insulating SiO2 buried oxide layer", 0, 0, 225, 155, 22, 18, PALETTES.oxide, 1),
      b("Top silicon", "Ultra-thin undoped SOI channel film", 16, 12, 193, 131, 40, 12, PALETTES.drift, 2, "glow"),
      b("Source", "Raised epitaxial source mesa", 16, 12, 56, 131, 52, 16, PALETTES.nSource, 3),
      b("Drain", "Raised epitaxial drain mesa", 153, 12, 56, 131, 52, 16, PALETTES.nDrain, 3),
      b("Gate oxide", "Thin high-k gate dielectric", 76, 12, 73, 131, 52, 5, PALETTES.highK, 4),
      b("Gate", "Metal gate electrode", 84, 12, 57, 131, 57, 20, PALETTES.gold, 5),
    ],
  },

  tfet: {
    label: "Tunnel FET (TFET)",
    blocks: [
      b("Substrate", "Insulating substrate base", 0, 10, 225, 135, 0, 20, PALETTES.siSubstrate, 0),
      b("P+ source", "Degenerate P+ tunneling source (asymmetric)", 10, 15, 68, 125, 20, 28, PALETTES.pBody, 1),
      b("Channel", "Intrinsic band-to-band tunneling channel", 78, 15, 69, 125, 20, 28, PALETTES.drift, 2, "glow"),
      b("N+ drain", "N+ drain region", 147, 15, 68, 125, 20, 28, PALETTES.nDrain, 3),
      b("Gate oxide", "Ultra-thin EOT dielectric aligned to source junction", 74, 15, 75, 125, 48, 5, PALETTES.highK, 4),
      b("Gate", "Work-function tuned tunnel gate", 80, 15, 63, 125, 53, 20, PALETTES.gold, 5),
    ],
  },

  sram_6t: {
    label: "6T SRAM Bitcell",
    blocks: [
      b("Well / Substrate", "Twin-well P/N CMOS substrate", 0, 0, 225, 155, 0, 12, PALETTES.siSubstrate, 0),
      b("Pull-up pair", "Left & right PMOS load transistors (VDD)", 22, 16, 80, 44, 12, 16, PALETTES.pBody, 1),
      b("Pull-up pair", "Cross-coupled PMOS pair", 123, 16, 80, 44, 12, 16, PALETTES.pBody, 1),
      b("Pull-down pair", "Left high-drive NMOS pull-down", 22, 72, 80, 44, 12, 16, PALETTES.drift, 2),
      b("Pull-down pair", "Right high-drive NMOS pull-down", 123, 72, 80, 44, 12, 16, PALETTES.drift, 2),
      b("Access pair", "Left pass-gate NMOS (BL)", 22, 124, 58, 24, 12, 14, PALETTES.nSource, 3),
      b("Access pair", "Right pass-gate NMOS (BLB)", 145, 124, 58, 24, 12, 14, PALETTES.nSource, 3),
      b("Local interconnect", "Cross-coupled M1 storage nodes Q / QB", 54, 42, 117, 42, 28, 10, PALETTES.gold, 4, "core"),
      b("Wordline M2", "Horizontal polysilicon/metal wordline bus", 10, 128, 205, 16, 38, 9, PALETTES.copper, 5),
    ],
  },

  dram_1t1c: {
    label: "1T1C DRAM Cell",
    blocks: [
      b("Substrate", "P-type silicon DRAM array substrate", 0, 0, 225, 155, 0, 16, PALETTES.siSubstrate, 0),
      b("Access FET", "Buried-wordline planar/saddle access transistor", 14, 24, 96, 106, 16, 20, PALETTES.drift, 1),
      b("Wordline", "Buried tungsten wordline control gate", 34, 14, 46, 126, 36, 10, PALETTES.gold, 2),
      b("Bitline", "Top copper bitline rail", 12, 46, 98, 26, 52, 10, PALETTES.copper, 3),
      b("Storage capacitor", "Tall 3D MIM/cylinder high-k storage capacitor", 134, 28, 72, 98, 16, 68, PALETTES.memory, 4, "stripes"),
      b("Plate electrode", "Top common capacitor plate", 128, 22, 84, 110, 84, 10, PALETTES.metal, 5),
    ],
  },

  nand_flash_string: {
    label: "3D NAND Flash String",
    blocks: [
      b("Common source", "Bottom N+ common source line (SL)", 10, 10, 205, 135, 0, 10, PALETTES.metal, 0),
      b("Select gate source", "Bottom SGS control tier", 20, 20, 185, 115, 10, 10, PALETTES.nSource, 1),
      b("Wordlines", "Wordline tier WL0 + dielectric", 20, 20, 185, 115, 22, 9, PALETTES.gold, 2),
      b("Wordlines", "Wordline tier WL1 + dielectric", 20, 20, 185, 115, 34, 9, PALETTES.gold, 2),
      b("Wordlines", "Wordline tier WL2 + dielectric", 20, 20, 185, 115, 46, 9, PALETTES.gold, 2),
      b("Wordlines", "Wordline tier WL3 + dielectric", 20, 20, 185, 115, 58, 9, PALETTES.gold, 2),
      b("Select gate drain", "Top SGD selection gate tier", 20, 20, 185, 115, 70, 10, PALETTES.nDrain, 3),
      b("Memory channel", "Vertical poly-Si/ONO charge-trap pillar piercing stack", 88, 54, 48, 48, 8, 78, PALETTES.gan, 4, "glow"),
      b("Bitline", "Top copper bitline interconnect", 40, 60, 145, 36, 86, 10, PALETTES.copper, 5),
    ],
  },

  nor_flash_cell: {
    label: "NOR Flash Floating-Gate Cell",
    blocks: [
      b("Channel", "P-type silicon channel body", 15, 15, 195, 125, 0, 24, PALETTES.siSubstrate, 0),
      b("Source", "Hot-electron injection N+ source", 15, 15, 50, 125, 24, 12, PALETTES.nSource, 1),
      b("Drain", "High-bias N+ drain", 160, 15, 50, 125, 24, 12, PALETTES.nDrain, 1),
      b("Tunnel oxide", "Ultra-thin FN-tunneling SiO2 barrier", 65, 15, 95, 125, 24, 7, PALETTES.oxide, 2),
      b("Floating gate", "Isolated charge-storage poly floating gate", 70, 15, 85, 125, 34, 18, PALETTES.memory, 3, "glow"),
      b("ONO interpoly", "Oxide-Nitride-Oxide blocking dielectric", 70, 15, 85, 125, 52, 7, PALETTES.highK, 4),
      b("Control gate", "Top wordline control gate", 65, 15, 95, 125, 59, 18, PALETTES.gold, 5),
    ],
  },

  stt_mram_mtj: {
    label: "STT-MRAM MTJ Pillar",
    blocks: [
      b("Bottom electrode", "Ta/Ru bottom via landing pad", 25, 20, 175, 115, 0, 12, PALETTES.metal, 0),
      b("Reference layer", "Synthetic antiferromagnet pinned CoFeB layer", 64, 42, 96, 72, 12, 18, PALETTES.magnetic, 1),
      b("MgO barrier", "Crystalline MgO spin-tunneling barrier", 64, 42, 96, 72, 30, 8, PALETTES.highK, 2, "glow"),
      b("Free layer", "Switchable perpendicular CoFeB magnetic layer", 64, 42, 96, 72, 38, 18, PALETTES.tensor, 3),
      b("Top electrode", "Bitline cap & hard-mask electrode", 44, 30, 136, 95, 56, 16, PALETTES.gold, 4),
    ],
  },

  reram_cell: {
    label: "Resistive RAM (ReRAM) Cell",
    blocks: [
      b("Bottom electrode", "Inert Pt/TiN bottom wordline rail", 18, 45, 189, 65, 0, 14, PALETTES.metal, 0),
      b("Switching oxide", "HfOx/TaOx oxygen-vacancy filament layer", 58, 45, 109, 65, 14, 34, PALETTES.gan, 1, "glow"),
      b("Top electrode", "Active Ti/TaN oxygen-reservoir crossbar", 78, 10, 69, 135, 48, 16, PALETTES.copper, 2),
    ],
  },

  feram_mfm: {
    label: "Ferroelectric RAM (FeRAM MFM)",
    blocks: [
      b("Bottom electrode", "TiN bottom capacitor electrode", 20, 20, 185, 115, 0, 14, PALETTES.metal, 0),
      b("Ferroelectric", "HZO/PZT switchable polarization layer", 32, 28, 161, 99, 14, 36, PALETTES.ferro, 1, "glow"),
      b("Top electrode", "TiN top capacitor plate", 20, 20, 185, 115, 50, 16, PALETTES.gold, 2),
    ],
  },

  cpu_complex: {
    label: "Multi-Core CPU Complex",
    blocks: [
      b("Silicon die base", "Monolithic logic die substrate", 0, 0, 225, 155, 0, 10, PALETTES.siSubstrate, 0),
      b("CPU cores", "Quad symmetric out-of-order compute cluster", 10, 12, 50, 56, 10, 26, PALETTES.compute, 1, "core"),
      b("CPU cores", "Core tile B", 64, 12, 50, 56, 10, 26, PALETTES.compute, 1, "core"),
      b("L1/L2 caches", "Private low-latency SRAM cache banks", 10, 74, 104, 34, 10, 20, PALETTES.memory, 2, "stripes"),
      b("Uncore fabric", "Coherent mesh interconnect spine", 118, 12, 28, 96, 10, 16, PALETTES.fabric, 3, "glow"),
      b("Last-level cache", "Shared sliced L3 SRAM bank", 150, 12, 65, 62, 10, 24, PALETTES.memory, 4, "stripes"),
      b("Memory controller", "Dual-channel DDR5 controller", 150, 80, 65, 28, 10, 20, PALETTES.tensor, 5),
      b("I/O & PHY", "PCIe / CXL coherent I/O ring", 10, 116, 205, 28, 10, 18, PALETTES.io, 6),
    ],
  },

  gpu_compute_tile: {
    label: "GPU Compute Tile",
    blocks: [
      b("Die substrate", "High-power GPU logic die", 0, 0, 225, 155, 0, 10, PALETTES.siSubstrate, 0),
      b("Compute clusters", "SM / CU parallel SIMD vector lanes", 10, 10, 124, 72, 10, 28, PALETTES.compute, 1, "grid"),
      b("Tensor units", "Dedicated systolic matrix-multiply tensor engines", 140, 10, 75, 72, 10, 32, PALETTES.tensor, 2, "core"),
      b("NoC fabric", "High-bisection crossbar interconnect", 10, 86, 205, 18, 10, 14, PALETTES.fabric, 3, "glow"),
      b("L2 cache", "Partitioned high-bandwidth L2 SRAM", 10, 110, 126, 35, 10, 22, PALETTES.memory, 4, "stripes"),
      b("Memory PHY", "Wide HBM3/GDDR memory PHY edge", 142, 110, 73, 35, 10, 20, PALETTES.io, 5),
    ],
  },

  ai_accelerator: {
    label: "AI Systolic Accelerator",
    blocks: [
      b("Die base", "NPU accelerator die substrate", 0, 0, 225, 155, 0, 10, PALETTES.siSubstrate, 0),
      b("Tensor array", "2D systolic MAC compute array", 10, 10, 112, 98, 10, 30, PALETTES.tensor, 1, "grid"),
      b("SRAM banks", "On-die weight & activation scratchpad", 128, 10, 87, 58, 10, 26, PALETTES.memory, 2, "stripes"),
      b("DMA", "Tensor DMA streaming engines", 128, 74, 42, 34, 10, 20, PALETTES.fabric, 3),
      b("Host interface", "PCIe Gen5 / CXL host link", 174, 74, 41, 34, 10, 20, PALETTES.io, 4),
      b("NoC", "Broadcast weight/activation ring NoC", 10, 114, 205, 31, 10, 16, PALETTES.compute, 5, "glow"),
    ],
  },

  fpga: {
    label: "Reconfigurable FPGA Fabric",
    blocks: [
      b("Die base", "Programmable logic silicon die", 0, 0, 225, 155, 0, 10, PALETTES.siSubstrate, 0),
      b("I/O banks", "Top high-speed SerDes transceiver bank", 8, 8, 209, 22, 10, 22, PALETTES.io, 1),
      b("Logic tiles", "CLB / LUT programmable logic columns", 10, 36, 78, 108, 10, 24, PALETTES.compute, 2, "grid"),
      b("Routing fabric", "Switch-box programmable interconnect", 94, 36, 30, 108, 10, 16, PALETTES.fabric, 3, "glow"),
      b("BRAM", "Dual-port embedded Block RAM column", 130, 36, 38, 108, 10, 26, PALETTES.memory, 4, "stripes"),
      b("DSP slices", "Hardened multiply-accumulate DSP column", 174, 36, 41, 108, 10, 28, PALETTES.tensor, 5, "core"),
    ],
  },

  asic: {
    label: "Custom Mixed-Signal ASIC",
    blocks: [
      b("Die substrate", "Standard-cell ASIC substrate", 0, 0, 225, 155, 0, 10, PALETTES.siSubstrate, 0),
      b("Digital logic", "Synthesized sea-of-gates standard cells", 12, 12, 114, 82, 10, 24, PALETTES.compute, 1, "grid"),
      b("SRAM", "Compiled single/dual-port SRAM macros", 132, 12, 81, 52, 10, 26, PALETTES.memory, 2, "stripes"),
      b("Analog IP", "ADC/DAC & bandgap analog macro", 132, 70, 81, 36, 10, 20, PALETTES.ferro, 3),
      b("PLL", "Low-jitter clock synthesis PLL", 12, 102, 54, 42, 10, 22, PALETTES.tensor, 4, "core"),
      b("I/O ring", "ESD-protected pad ring & drivers", 72, 112, 141, 32, 10, 18, PALETTES.io, 5),
    ],
  },

  soc: {
    label: "System-on-Chip (SoC)",
    blocks: [
      b("SoC substrate", "Full heterogeneous monolithic SoC die", 0, 0, 225, 155, 0, 10, PALETTES.siSubstrate, 0),
      b("CPU cluster", "Application processor cluster", 10, 10, 64, 54, 10, 28, PALETTES.compute, 1, "core"),
      b("GPU / NPU", "Graphics & neural accelerator subsystem", 80, 10, 74, 54, 10, 30, PALETTES.tensor, 2, "grid"),
      b("Shared memory", "System cache & LPDDR controller", 160, 10, 55, 92, 10, 24, PALETTES.memory, 3, "stripes"),
      b("Coherent fabric", "AXI / CHI interconnect backbone", 10, 70, 144, 24, 10, 15, PALETTES.fabric, 4, "glow"),
      b("Peripherals", "DMA, timers, crypto & security enclave", 10, 100, 96, 44, 10, 20, PALETTES.algan, 5),
      b("I/O PHY", "USB, PCIe, display & RF PHY", 112, 108, 103, 36, 10, 18, PALETTES.io, 6),
    ],
  },

  monolithic_ic: {
    label: "Monolithic IC BEOL/FEOL Stack",
    blocks: [
      b("Active devices", "FEOL transistor array & wells", 12, 14, 128, 127, 0, 26, PALETTES.compute, 0, "grid"),
      b("On-chip passives", "Integrated spiral inductors & MIM capacitors", 146, 14, 67, 127, 0, 26, PALETTES.ferro, 1),
      b("Interconnect stack", "Multi-tier Cu/low-k BEOL metal routing", 12, 14, 201, 127, 28, 28, PALETTES.copper, 2, "stripes"),
      b("Pad & I/O layer", "Top redistribution & C4 bump pads", 28, 28, 169, 99, 58, 14, PALETTES.gold, 3),
    ],
  },

  chiplet_2p5d: {
    label: "2.5D Silicon-Interposer Chiplet",
    blocks: [
      b("Package substrate", "Organic multi-layer BGA package substrate", 0, 0, 225, 155, 0, 16, PALETTES.packageSub, 0),
      b("C4 bumps", "Package-to-interposer solder bump array", 14, 12, 197, 131, 16, 8, PALETTES.metal, 1, "stripes"),
      b("Silicon interposer", "Passive Si interposer with dense RDL & TSVs", 10, 8, 205, 139, 24, 16, PALETTES.interposer, 2, "tsv"),
      b("Micro-bumps", "Fine-pitch micro-bump array", 20, 18, 185, 119, 40, 6, PALETTES.gold, 3),
      b("Compute chiplet", "Leading-edge logic compute die", 20, 20, 92, 115, 46, 26, PALETTES.compute, 4, "core"),
      b("HBM / companion chiplet", "Stacked memory or I/O companion die", 122, 24, 83, 107, 46, 36, PALETTES.memory, 5, "stripes"),
    ],
  },

  stacked_3dic: {
    label: "3D-IC Vertical Die Stack",
    blocks: [
      b("Base die", "Bottom active I/O & power-delivery die", 12, 12, 201, 131, 0, 20, PALETTES.io, 0),
      b("Middle die", "Mid-tier SRAM / compute cache die", 24, 22, 177, 111, 26, 20, PALETTES.memory, 1, "stripes"),
      b("Top die", "Top high-density logic compute die", 34, 30, 157, 95, 52, 20, PALETTES.compute, 2, "core"),
      b("TSV pillars", "Vertical through-silicon vias bridging all tiers", 98, 60, 28, 34, 4, 72, PALETTES.copper, 3, "tsv"),
      b("Thermal path", "Top TIM & copper heat-spreader lid", 18, 16, 189, 123, 76, 14, PALETTES.thermal, 4),
    ],
  },

  heterogeneous_module: {
    label: "Heterogeneous System Module",
    blocks: [
      b("Package substrate", "High-density laminate module substrate", 0, 0, 225, 155, 0, 18, PALETTES.packageSub, 0),
      b("Logic die", "Digital SoC / processor die", 14, 22, 66, 110, 18, 28, PALETTES.compute, 1, "core"),
      b("Memory die", "Stacked HBM / LPDDR memory cube", 88, 26, 56, 102, 18, 36, PALETTES.memory, 2, "stripes"),
      b("RF / Photonics die", "III-V RF or silicon-photonics optical engine", 152, 32, 60, 90, 18, 22, PALETTES.gan, 3, "glow"),
      b("Thermal solution", "Stepped vapor-chamber lid & TIM interface", 10, 14, 205, 127, 60, 14, PALETTES.thermal, 4),
    ],
  },
};

function blueprintToIsoBlocks(blueprint?: BlueprintData): IsoBlock[] {
  const shapes = blueprint?.shapes || [];
  if (!shapes.length) return ARCH_SPECS.sic_planar_mosfet.blocks;
  const cw = blueprint?.coordinate_space?.width || 1000;
  const ch = blueprint?.coordinate_space?.height || 700;
  return shapes.map((s, i) => {
    const label = s.region_id || s.block_id || s.shape_id || `Region ${i + 1}`;
    const role = (s.role || "").toLowerCase();
    const palette =
      role.includes("gate") || role.includes("gold")
        ? PALETTES.gold
        : role.includes("dielectric") || role.includes("oxide")
          ? PALETTES.highK
          : role.includes("compute") || role.includes("logic")
            ? PALETTES.compute
            : role.includes("memory") || role.includes("magnetic")
              ? PALETTES.memory
              : role.includes("interconnect") || role.includes("conductor")
                ? PALETTES.copper
                : role.includes("io")
                  ? PALETTES.io
                  : role.includes("substrate") || role.includes("package")
                    ? PALETTES.substrate
                    : role.includes("thermal")
                      ? PALETTES.thermal
                      : PALETTES.drift;
    const nx = (s.x / cw) * 210 + 8;
    const ny = 15 + (i % 3) * 10;
    const nw = Math.max(18, (s.width / cw) * 210);
    const nd = Math.max(70, 120 - (i % 3) * 14);
    const nz = Math.max(0, 82 - ((s.y + s.height) / ch) * 82);
    const nh = Math.max(8, (s.height / ch) * 82);
    return b(label, s.role ? `Role: ${s.role}` : "Blueprint shape", nx, ny, nw, nd, nz, nh, palette, i);
  });
}

export function getDeviceSpec(designId?: string, blueprint?: BlueprintData) {
  if (designId && ARCH_SPECS[designId]) return ARCH_SPECS[designId];
  if (blueprint?.shapes?.length) {
    return { label: designId || "Custom architecture", blocks: blueprintToIsoBlocks(blueprint) };
  }
  return ARCH_SPECS.sic_planar_mosfet;
}

export function getDeviceLayers(designId?: string, blueprint?: BlueprintData): { name: string; detail: string }[] {
  const spec = getDeviceSpec(designId, blueprint);
  const seen = new Map<string, string>();
  for (const blk of spec.blocks) {
    if (!seen.has(blk.name)) seen.set(blk.name, blk.detail || "Device structural region");
  }
  return Array.from(seen.entries()).map(([name, detail]) => ({ name, detail }));
}

export function Device({
  select,
  selected = "",
  explode = false,
  zoom = 1,
  hidden = [],
  designId,
  blueprint,
}: {
  select?: (s: string) => void;
  selected?: string;
  explode?: boolean;
  zoom?: number;
  hidden?: string[];
  designId?: string;
  blueprint?: BlueprintData;
}) {
  const [hover, setHover] = useState("");
  const gridId = useId();
  const spec = getDeviceSpec(designId, blueprint);
  const sorted = [...spec.blocks].sort((a, b) => a.z - b.z || a.y - b.y || a.x - b.x);

  function renderBlock(blk: IsoBlock, idx: number) {
    if (hidden.includes(blk.name)) return null;
    const gap = explode ? blk.layerIdx * 6 : 0;
    const p = (a: number, b: number, c: number) => project([a, b, c + gap]).join(",");
    const active = selected === blk.name || hover === blk.name;
    const face = (pts: string[], color: string) => (
      <polygon
        points={pts.join(" ")}
        fill={color}
        stroke={active ? "#f2fbff" : "#d6f7ff"}
        strokeOpacity={active ? 1 : 0.29}
        strokeWidth={selected === blk.name ? 1.8 : 0.7}
      />
    );
    const { x, y, w, d, z, h, colors } = blk;
    const top = [p(x, y, z + h), p(x + w, y, z + h), p(x + w, y + d, z + h), p(x, y + d, z + h)];
    const stripeCount = blk.accent === "grid" ? 5 : blk.accent === "stripes" ? 4 : Math.max(0, Math.floor(d / 18));

    return (
      <g
        key={`${blk.name}-${idx}`}
        role={select ? "button" : undefined}
        tabIndex={select ? 0 : undefined}
        aria-label={blk.name}
        onKeyDown={(e) => {
          if (e.key === "Enter") select?.(blk.name);
        }}
        onClick={() => select?.(blk.name)}
        onMouseEnter={() => setHover(blk.name)}
        onMouseLeave={() => setHover("")}
        style={{ cursor: select ? "pointer" : "default" }}
      >
        <title>{blk.name}</title>
        {face([p(x + w, y, z), p(x + w, y + d, z), top[2], top[1]], colors[2])}
        {face([p(x, y + d, z), p(x + w, y + d, z), top[2], top[3]], colors[1])}
        {face(top, colors[0])}
        {Array.from({ length: stripeCount }, (_, j) => {
          const offset = ((j + 1) / (stripeCount + 1)) * d;
          const [x1, y1] = project([x, y + offset, z + h + gap]);
          const [x2, y2] = project([x + w, y + offset, z + h + gap]);
          return (
            <line
              key={j}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke="white"
              strokeOpacity={blk.accent === "stripes" ? 0.24 : 0.14}
              strokeWidth="0.7"
            />
          );
        })}
        {blk.accent === "grid" &&
          Array.from({ length: 4 }, (_, k) => {
            const offset = ((k + 1) / 5) * w;
            const [x1, y1] = project([x + offset, y, z + h + gap]);
            const [x2, y2] = project([x + offset, y + d, z + h + gap]);
            return <line key={`gx-${k}`} x1={x1} y1={y1} x2={x2} y2={y2} stroke="white" strokeOpacity="0.18" strokeWidth="0.7" />;
          })}
        {blk.accent === "glow" && (
          <line
            x1={project([x + 3, y + d / 2, z + h / 2 + gap])[0]}
            y1={project([x + 3, y + d / 2, z + h / 2 + gap])[1]}
            x2={project([x + w - 3, y + d / 2, z + h / 2 + gap])[0]}
            y2={project([x + w - 3, y + d / 2, z + h / 2 + gap])[1]}
            stroke="#e8ffff"
            strokeOpacity="0.7"
            strokeWidth="1.4"
            strokeDasharray="4 3"
          />
        )}
        {blk.accent === "tsv" &&
          [0.25, 0.5, 0.75].map((f, k) => {
            const [px, py] = project([x + w * f, y + d * 0.5, z + h + gap]);
            return <circle key={`tsv-${k}`} cx={px} cy={py} r="2.2" fill="#ffe1b0" fillOpacity="0.85" />;
          })}
        {blk.accent === "core" &&
          [0.3, 0.7].map((fx) =>
            [0.3, 0.7].map((fy) => {
              const [px, py] = project([x + w * fx, y + d * fy, z + h + gap]);
              return <circle key={`c-${fx}-${fy}`} cx={px} cy={py} r="2.5" fill="#ffffff" fillOpacity="0.35" />;
            }),
          )}
      </g>
    );
  }

  return (
    <svg viewBox="65 -10 510 360" className="device" aria-label={`Illustrative ${spec.label} schematic`}>
      <defs>
        <pattern
          id={gridId}
          width="28"
          height="28"
          patternUnits="userSpaceOnUse"
          patternTransform="matrix(1 .33 -.83 .49 0 0)"
        >
          <path d="M28 0H0V28" stroke="#62909f" opacity=".32" fill="none" />
        </pattern>
      </defs>
      <rect x="-50" y="-100" width="800" height="650" fill={`url(#${gridId})`} />
      <g transform={`translate(320 165) scale(${zoom}) translate(-320 -165)`}>
        {sorted.map(renderBlock)}
      </g>
    </svg>
  );
}
