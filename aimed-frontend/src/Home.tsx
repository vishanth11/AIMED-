import {
  ArrowRight,
  ArrowUpRight,
  Box,
  Layers3,
  GitBranch,
  ShieldCheck,
  Play,
  ScanLine,
} from "lucide-react";
import { Device } from "./Device";
export function Home({ demo }: { demo: () => void }) {
  return (
    <>
      <div className="heading">
        <div>
          <small>RESEARCH WORKSPACE</small>
          <h1>
            Virtual Semiconductor Lab<span>.</span>
          </h1>
          <p>
            Explore device physics, discover missing equations, and evaluate the
            evidence.
          </p>
        </div>
        <button onClick={demo}>
          <Play size={14} /> Start demonstration
        </button>
      </div>
      <section className="hero">
        <div className="herotext">
          <small>
            <i /> FLAGSHIP LABORATORY
          </small>
          <h2>
            Discover the physics
            <br />
            we haven’t <em>written yet.</em>
          </h2>
          <p>
            An active, identifiability-aware AI framework for discovering
            missing physical coupling laws in semiconductor devices.
          </p>
          <div className="actions">
            <a className="primary" href="#/lab">
              Enter virtual lab <ArrowRight size={16} />
            </a>
            <a className="btn" href="#/library">
              Device library <ArrowUpRight size={14} />
            </a>
          </div>
        </div>
        <div className="heroart">
          <Device />
          <div className="artlabel">
            <Box size={13} /> 4H-SiC PLANAR MOSFET <span> / SCHEMATIC</span>
          </div>
        </div>
      </section>
      <div className="sectionhead">
        <div>
          <small>LABORATORY MODULES</small>
          <h2>Research workbench</h2>
        </div>
        <span className="mono">03 MODULES</span>
      </div>
      <div className="modules">
        {[
          [
            ScanLine,
            "cyan",
            "01",
            "Device physics",
            "Inspect device structure and explore physical operating conditions.",
            "lab",
            "Open laboratory",
          ],
          [
            GitBranch,
            "violet",
            "02",
            "Equation discovery",
            "Examine candidate coupling laws recovered from observations.",
            "discovery",
            "Explore discovery",
          ],
          [
            ShieldCheck,
            "amber",
            "03",
            "Reliability analysis",
            "Evaluate identifiability, uncertainty, and physical constraints.",
            "reliability",
            "Inspect evidence",
          ],
        ].map(([Icon, c, n, t, d, to, action]: any) => (
          <a key={n} className={"module " + c} href={"#/" + to}>
            <div className="modulehead">
              <b>
                <Icon size={22} />
              </b>
              <small>MODULE / {n}</small>
            </div>
            <h3>{t}</h3>
            <p>{d}</p>
            <strong>
              {action} <ArrowRight size={14} />
            </strong>
          </a>
        ))}
      </div>
      <div className="sectionhead">
        <div>
          <small>DEVICE WORKSPACE</small>
          <h2>Featured architecture</h2>
        </div>
        <a href="#/library">
          View library <ArrowRight size={14} />
        </a>
      </div>
      <a className="feature" href="#/device">
        <Layers3 />
        <div>
          <h3>4H-SiC Planar MOSFET</h3>
          <p>Power MOSFET · Silicon carbide</p>
        </div>
        <span className="tag">Schematic preview</span>
        <ArrowUpRight />
      </a>
    </>
  );
}
