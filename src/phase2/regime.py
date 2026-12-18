import numpy as np
from .model import *

def detect(z,h,k=.5):
    s=0.;out=[];alarm=None
    for i,v in enumerate(z):
        s=max(0.,s+v-k);out.append(s)
        if alarm is None and s>h: alarm=i
    return alarm,np.array(out)

def regime(dev,cfg):
    rng=np.random.default_rng(cfg['seed']+8)
    co=conditions()[[2,9,17,25]]; cols=dev.channels('ITU',dev.placement(3,'spread'))
    before=NOM.copy();after=NOM.copy();after[:2]=[-.72,.12]
    y0=dev.batch(co,before);y1=dev.batch(co,after);sc=scale(y0);sd=.01*sc
    # Signed score along a pre-specified beta-sensitivity direction, independent
    # of post-change truth; two-sided CUSUM via max of signed channels.
    J=sensitivity(dev,co,before,(0,))[...,0]
    directions=-(J[...,cols]/sd[cols]).reshape(len(co),-1)
    directions/=np.linalg.norm(directions,axis=1,keepdims=True)
    L=50;change=25
    def stream(post,alternate=None):
        scores=[];obs=[]
        for i in range(L):
            j=i%len(co); baseline=y0[j]
            actual=(y1 if alternate is None else alternate)[j] if post and i>=change else baseline
            yy=actual+sd*rng.normal(size=actual.shape);obs.append(yy)
            scores.append(float(np.dot(((yy-baseline)[...,cols]/sd[cols]).ravel(),directions[j])))
        return np.array(scores),np.array(obs)
    def two(z,h):
        a,s=detect(z,h);b,t=detect(-z,h)
        alarms=[v for v in [a,b] if v is not None]
        return min(alarms) if alarms else None,np.maximum(s,t)
    # calibrate sequence-level false alarm at nominal 5% on null streams.
    threshold=float(np.quantile([two(stream(False)[0],np.inf)[1].max() for _ in range(200)],.95))
    nulls=[two(stream(False)[0],threshold)[0] is not None for _ in range(100)]
    delays=[];false=0;miss=0;updates=[];first=None
    # Upon alarm the acquisition policy requests independent stress excitation.
    # The benchmark supplies post-aging data; a real instrument would acquire it.
    plan=np.array([[v,t,1.,1.,b,.04,0.] for v in [.8,1.2] for t in [-.08,.2] for b in [-1.3,1.3]])
    postobs=dev.batch(plan,after);plan_scale=scale(dev.batch(plan,before))
    hold=np.array([[1.,t,1.,1.,b,.07,0.] for t in [0.,.15] for b in [-.8,.8]])
    holdtrue=dev.batch(hold,after);holdscale=scale(holdtrue)
    for rep in range(cfg['replicates']):
        z,obs=stream(True);alarm,tr=two(z,threshold)
        if alarm is None:miss+=1;continue
        if alarm<change:false+=1;continue
        delays.append(alarm-change)
        # Refitting window only observed after alarm; need >=4 subsequent runs.
        end=min(alarm+5,L);ix=np.arange(alarm,end)
        if len(ix)>=4 and len(updates)<6:
            p,_,ok=fit_params(dev,co[ix%len(co)],obs[ix],cols,sd,base=before)
            acquired=postobs+.01*plan_scale*rng.normal(size=postobs.shape)
            updated,_,converged=fit_params(dev,plan,acquired,cols,.01*plan_scale,base=before)
            def err(q):return float(np.sqrt(np.mean(((dev.batch(hold,q)[...,cols]-holdtrue[...,cols])/holdscale[cols])**2)))
            updates.append(dict(passive_estimate=p[:2],passive_relative_error=float(np.max(abs((p[:2]-after[:2])/after[:2]))),
                                intervention_estimate=updated[:2],intervention_relative_error=float(np.max(abs((updated[:2]-after[:2])/after[:2]))),
                                old_model_test_nrmse=err(before),updated_model_test_nrmse=err(updated),
                                intervention_acquisitions=len(plan),converged=converged))
        if first is None:first=dict(scores=z,cusum=tr,alarm=alarm,change=change)
    severity=[]
    for fraction in [.15,.35,.65,1.]:
        p=before+fraction*(after-before); alternate=dev.batch(co,p)
        dly=[];fa=mi=0
        for _ in range(cfg['replicates']):
            alarm,_=two(stream(True,alternate)[0],threshold)
            if alarm is None:mi+=1
            elif alarm<change:fa+=1
            else:dly.append(alarm-change)
        severity.append(dict(fraction=fraction,delays=dly,median_delay=None if not dly else float(np.median(dly)),
                             missed=mi,prechange_false=fa,detected=len(dly),replicates=cfg['replicates']))
    return dict(severity_sweep=severity,threshold=threshold,null_false_alarm_rate=float(np.mean(nulls)),null_test_sequences=100,
                change_index=change,delays=delays,prechange_false_alarms=false,misses=miss,
                replicates=cfg['replicates'],updates=updates,example=first,post_true=after[:2],
                method='two-sided matched sensitivity CUSUM, calibrated on independent null sequences; aging shift only.')
