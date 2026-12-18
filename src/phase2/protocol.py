"""CSV ingestion & synthetic dry-run of a condition-level validation protocol.
Real files require prior unit conversion / device-specific calibration.
"""
import csv
from pathlib import Path
import numpy as np
from .model import *
from discovery.extract import stlsq_fallback
REQUIRED=['device_id','condition_id','split','time_s','bias_V','ambient_K','pulse_fraction','carrier_scale',
          'bend_nd','sink_resistance_nd','contact_resistance_nd','channel','sensor_id','value','unit','sd']
UNITS={'I':'A','T':'K','U':'m','S':'Pa','N':'relative'}
def read_measurements(path):
    with open(path,newline='') as f:
        reader=csv.DictReader(f)
        if not set(REQUIRED)<=set(reader.fieldnames or []):raise ValueError('missing columns')
        rows=list(reader)
    if not rows:raise ValueError('empty measurement file')
    groups={};keys=set()
    for r in rows:
        g=(r['device_id'],r['condition_id'])
        split=r['split']
        if split not in ('calibration','train','validation','test'):raise ValueError('invalid split')
        if g in groups and groups[g]!=split:raise ValueError('trajectory leakage')
        groups[g]=split
        if r['channel'] not in UNITS or UNITS[r['channel']]!=r['unit']:raise ValueError('invalid units')
        for k in ['time_s','bias_V','ambient_K','pulse_fraction','carrier_scale','bend_nd','sink_resistance_nd','contact_resistance_nd','value','sd']:
            r[k]=float(r[k])
            if not np.isfinite(r[k]):raise ValueError('nonfinite measurement')
        if r['sd']<=0 or r['time_s']<0 or r['ambient_K']<=0:raise ValueError('invalid uncertainty/time/temperature')
        key=(g,r['time_s'],r['channel'],r['sensor_id'])
        if key in keys:raise ValueError('duplicate observation')
        keys.add(key)
    return rows

def convert_units(r):
    # Scales inherited from Phase 1 illustrative device, to be replaced by calibrated physical scales.
    val=r['value']; sd=r['sd']; channel=r['channel']
    ref={'I':.001,'T':300.,'U':1e-9,'S':1e8,'N':1.}[channel]
    return (val/ref-(1 if channel=='T' else 0),sd/ref,r['time_s']/4.8e-7)

def dryrun(dev,cfg):
    rng=np.random.default_rng(cfg['seed']+9)
    co=conditions(sink=.06);cal=co[[0,3,8,12,18,24]]; train=co[[1,4,6,10,14,16,20,22]];test=co[[27,29,31,33,35]]
    p=NOM.copy();p[5:8]=[.012,1.025,.03]
    sc=scale(dev.batch(train,p));sd=.01*sc;cols=dev.channels('ITU',dev.placement(3,'spread'))
    # calibration coupon with constant known mobility, independent trajectories
    ref=p.copy();ref[:2]=0.; ycal=dev.batch(cal,ref)+sd*rng.normal(size=dev.batch(cal,ref).shape)
    b=NOM.copy();b[:2]=0.
    calibrated,_,_=fit_params(dev,cal,ycal,cols,sd,indices=(5,6,7),base=b)
    obs=dev.batch(train,p)+sd*rng.normal(size=dev.batch(train,p).shape)
    truth=dev.batch(test,p)
    fitted,_,_=fit_params(dev,train,obs,cols,sd,indices=(3,),base=calibrated)
    disc,_,_=fit_params(dev,train,obs,cols,sd,indices=(0,1),base=calibrated)
    # Plain discrete SINDy baseline: learn one-step observable evolution
    # with known control inputs, then free-rollout from the first reading.
    # This gets a favorable initial clean test measurement (stated below).
    def library(x,c,step):
        vv=c[:,0]*(step*dev.dt<c[:,3]*dev.cfg['end_time'])
        z=np.c_[x,c[:,1:4],vv,np.full(len(c),step*dev.dt)]
        return np.c_[np.ones(len(z)),z,z*z]
    train_z=obs[...,cols]/sc[cols]
    As=[];Ys=[]
    for t in range(1,dev.steps):
        As.append(library(train_z[:,t-1],train,t));Ys.append(train_z[:,t])
    A=np.concatenate(As);Y=np.concatenate(Ys)
    try:
        import pysindy as ps
        reg=ps.STLSQ(threshold=.03,alpha=.05,max_iter=30);reg.fit(A,Y);w=reg.coef_.T;engine='PySINDy.STLSQ discrete with controls'
    except ImportError:
        w=np.column_stack([stlsq_fallback(A,Y[:,j],.03) for j in range(Y.shape[1])]);engine='NumPy fallback'
    pred_plain=np.empty((len(test),dev.steps,len(cols)));pred_plain[:,0]=truth[:,0,:][:,cols]/sc[cols]
    for t in range(1,dev.steps):
        pred_plain[:,t]=library(pred_plain[:,t-1],test,t)@w
    def error(z):return float(np.sqrt(np.mean(((z[...,cols]-truth[...,cols])/sc[cols])**2)))
    rows={'unmodified':error(dev.batch(test,b)),'calibrated_constant':error(dev.batch(test,calibrated)),
          'fitted_constant':error(dev.batch(test,fitted)),'discovered_affine':error(dev.batch(test,disc)),
          'plain_discrete_sindy':float(np.sqrt(np.mean((pred_plain-truth[...,cols]/sc[cols])**2)))}
    return dict(test_nrmse=rows,estimated_nuisance=calibrated[5:],true_nuisance=p[5:],estimated_coefficients=disc[:2],
                plain_engine=engine,plain_initialization='given first clean held-out observation; subsequent rollout free, first sample included in scoring (favorable to baseline)',synthetic_only=True,pass_demo=rows['discovered_affine']<min(rows['unmodified'],rows['fitted_constant'],rows['plain_discrete_sindy']))

def pack(rows,registry,dev):
    """Pack irregular channel availability; exact solver sampling grid required.
    Return condition array, observed values, standard deviations, and masks.
    No interpolation across measurements or split boundary."""
    groups={}
    for r in rows: groups.setdefault((r['device_id'],r['condition_id']),[]).append(r)
    output={}
    signatures={}
    for (device,cid),rs in groups.items():
        r0=rs[0]; split=r0['split']
        design_keys=['bias_V','ambient_K','carrier_scale','pulse_fraction','bend_nd','sink_resistance_nd','contact_resistance_nd']
        sig=tuple(r0[k] for k in design_keys)
        key=(device,sig)
        if key in signatures and signatures[key]!=split:raise ValueError('identical operating conditions across splits')
        signatures[key]=split
        co=np.array([sig[0],sig[1]/300-1,*sig[2:]])
        shape=(dev.steps,dev.iN+1)
        y=np.zeros(shape);sd=np.ones(shape);mask=np.zeros(shape,dtype=bool)
        for r in rs:
            if tuple(r[k] for k in design_keys)!=sig:raise ValueError('condition changes within trajectory')
            val,unc,time=convert_units(r)
            channel=r['channel'];spec=registry[r['sensor_id']]
            if spec['channel']!=channel:raise ValueError('sensor registry mismatch')
            step=time/dev.dt-(1 if channel in ('T','U') else 0)
            i=int(round(step))
            if abs(step-i)>1e-5 or not 0<=i<dev.steps:raise ValueError('time not on simulator observation grid')
            if channel in ('T','S'):
                x,z=spec['x_nd'],spec['y_nd']
                cell=int(np.argmin((dev.g.x.ravel()-x)**2+(dev.g.y.ravel()-z)**2))
                j=(1 if channel=='T' else dev.iS.start)+cell
            else:j={'I':0,'U':dev.iU,'N':dev.iN}[channel]
            if mask[i,j]:raise ValueError('multiple observations map to same grid/time/channel')
            y[i,j]=val;sd[i,j]=unc;mask[i,j]=True
        output.setdefault(split,[]).append((co,y,sd,mask))
    return {s:tuple(np.stack(z) for z in zip(*v)) for s,v in output.items()}

def fit_masked(dev,packed,ids,base=NOM):
    """Weighted nonlinear calibration for genuinely partial measured channels."""
    co,y,sd,mask=packed; ids=np.array(ids)
    def r(x):
        p=np.asarray(base,dtype=np.result_type(x,float)).copy();p[ids]=x
        return ((dev.batch(co,p)-y)/sd)[mask]
    lower=BOUNDS[0,ids].copy()
    if 7 in ids:
        index=np.flatnonzero(ids==7)[0]; lower[index]=max(lower[index],-float(np.min(co[:,5])))
    opt=least_squares(r,np.asarray(base)[ids],jac='cs',bounds=(lower,BOUNDS[1,ids]),max_nfev=50)
    p=np.array(base);p[ids]=opt.x
    return p,dict(success=bool(opt.success),chi2=float(np.sum(opt.fun**2)),observations=int(mask.sum()))

if __name__=='__main__':
    import argparse,json,yaml
    ap=argparse.ArgumentParser();ap.add_argument('csv');ap.add_argument('--registry',default='protocol/sensor_registry.json')
    ap.add_argument('--config',default='configs/phase2.yaml');ap.add_argument('--output',default='data/ingested.npz')
    a=ap.parse_args(); cfg=yaml.safe_load(Path(a.config).read_text())
    dev=Device2(cfg);rows=read_measurements(a.csv);packed=pack(rows,json.loads(Path(a.registry).read_text()),dev)
    out={}
    for split,parts in packed.items():
        for name,value in zip(['conditions','observed','sd','mask'],parts):out[split+'_'+name]=value
    Path(a.output).parent.mkdir(parents=True,exist_ok=True);np.savez_compressed(a.output,**out)
    print({k:int(v[3].sum()) for k,v in packed.items()})
