import argparse,json
from pathlib import Path
import yaml,numpy as np
from discovery.config import save_json
from discovery.verify import verify
from .model import *
from .identifiability import structural,map_and_recovery,profiles,phase1_comparison
from .confounding import confounding,hidden_fields
from .constraints import ablation,neural_penalty_demo
from .uncertainty import bayes_linearized,ensemble
from .design import oed
from .regime import regime
from .protocol import dryrun

def run(cfg,root,pysr=False,task='all'):
    root=Path(root);root.mkdir(parents=True,exist_ok=True); dest=root/'report.json'
    report=json.loads(dest.read_text()) if dest.exists() and task!='all' else {}
    verify(cfg,root/'forward_verification.json')
    dev=Device2(cfg)
    # 12 trajectories selected across the same Phase 1 grid, unused conditions
    # remain for independent protocol/other designed experiments.
    co=conditions()[[0,3,6,9,12,15,18,21,24,27,30,33]]
    y=dev.batch(co); sc=scale(y);J=sensitivity(dev,co,NOM)
    np.savez_compressed(root/'benchmark_evaluation_only.npz',conditions=co,clean_all_channels=y,channel_scale=sc,sensitivity=J)
    (root/'config_snapshot.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    def stage(name,fn):
        if task not in ('all',name):return
        print('START',name,flush=True)
        report[name]=fn();save_json(dest,report)
        print('PASS execution',name,flush=True)
    stage('structural',structural)
    stage('identifiability',lambda:dict(zip(['map','actual'],map_and_recovery(dev,cfg,co,y,J,sc))))
    stage('phase1_comparison',lambda:phase1_comparison(cfg))
    stage('profiles',lambda:profiles(dev,cfg,co,y,J,sc))
    stage('hidden',lambda:dict(zip(['models','symmetry'],hidden_fields(dev,cfg,co,y,sc))))
    stage('confounding',lambda:confounding(dev,cfg))
    stage('constraints',lambda:{**dict(zip(['ablation','onsager'],ablation(dev,cfg))),'neural_penalty_demo':neural_penalty_demo(dev,cfg)})
    # UQ uses positive nominal sink resistance to allow uncertainty in both directions.
    cu=co.copy();cu[:,5]=.04
    yu=dev.batch(cu);Ju=sensitivity(dev,cu,NOM);su=scale(yu)
    stage('bayes',lambda:bayes_linearized(dev,cfg,cu,yu,Ju,su))
    stage('ensemble',lambda:ensemble(dev,cfg,co,y,sc,report.get('profiles') or profiles(dev,cfg,co,y,J,sc),pysr))
    stage('oed',lambda:oed(dev,cfg,conditions(),dev.batch(conditions()),sensitivity(dev,conditions(),NOM),scale(dev.batch(conditions()))))
    stage('regime',lambda:regime(dev,cfg))
    stage('protocol',lambda:dryrun(dev,cfg))
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--config',default='configs/phase2.yaml');p.add_argument('--output',default='results')
    p.add_argument('--task',default='all',choices=['all','structural','identifiability','phase1_comparison','profiles','hidden','confounding','constraints','bayes','ensemble','oed','regime','protocol'])
    p.add_argument('--pysr',action='store_true')
    a=p.parse_args();cfg=yaml.safe_load(Path(a.config).read_text())
    report=run(cfg,a.output,a.pysr,a.task)
    from .plots import plots
    plots(report,a.output)
    if all(k in report for k in ['structural','identifiability','profiles','phase1_comparison','hidden','confounding','constraints','bayes','ensemble','oed','regime','protocol']):
        from .summarize import summarize
        summarize(a.output,Path(a.output)/'RESULTS.md')
if __name__=='__main__':main()
