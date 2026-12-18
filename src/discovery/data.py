from itertools import product
from pathlib import Path
import numpy as np
from .physics import Device

FIELD_NAMES=['theta_previous','theta','phi','joule_heat','sigma_xx_previous','multiplier',
             'sigma_xx','sigma_yy','sigma_xy','ux_cell','uy_cell','poisson_potential']

def generate(cfg, folder):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    c=cfg['conditions']
    conditions=np.array(list(product(c['bias'],c['ambient'],c['power'],c['pulse'])))
    # Deliberately exclude upper-bias/warm combinations from training.
    test=np.flatnonzero((conditions[:,0]==max(c['bias']))&(conditions[:,1]>min(c['ambient'])))
    remaining=np.setdiff1d(np.arange(len(conditions)),test)
    rng=np.random.default_rng(cfg['seed'])
    rng.shuffle(remaining)
    nval=max(1,round(len(remaining)*.21))
    val=remaining[:nval]; train=remaining[nval:]
    assert len(train)>0 and len(test)>0
    dev=Device(cfg)
    obs,fields=zip(*(dev.simulate(co) for co in conditions))
    obs=np.array(obs); fields=np.array(fields)
    scale=np.maximum(np.sqrt(np.mean(obs[train]**2,axis=(0,1))),1e-6)
    # Noise is additive; per-channel SD = fraction * clean TRAIN RMS.
    eps=rng.standard_normal(obs.shape)
    np.savez_compressed(folder/'evaluation_only.npz',clean=obs,fields=fields,field_names=FIELD_NAMES)
    for noise in cfg['noise_levels']:
        np.savez_compressed(folder/f'obs_{noise:g}.npz',conditions=conditions,
                            observed=obs+noise*eps*scale,scale=scale,train=train,val=val,test=test,
                            sensors=dev.sensors,noise=noise)
    return len(train),len(val),len(test)
