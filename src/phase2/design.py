import numpy as np
from .model import *
from .identifiability import fim

def choose_order(blocks,kind,seed):
    rng=np.random.default_rng(seed);n=len(blocks)
    if kind=='random': return rng.permutation(n)
    if kind=='grid':
        # deterministic systematic traversal across sorted candidate grid
        return np.array([int(i) for i in np.argsort(np.mod(np.arange(n)*0.61803398875,1))])
    F=np.eye(blocks.shape[-1])*1e-6; rest=list(range(n)); order=[]
    while rest:
        scores=[np.linalg.slogdet(F+blocks[i])[1] for i in rest]
        i=rest.pop(int(np.argmax(scores)));order.append(i);F+=blocks[i]
    return np.array(order)

def oed(dev,cfg,co,y,J,sc):
    noise=cfg.get('oed_noise',.005);sd=noise*sc; cols=dev.channels('ITU',dev.placement(3,'spread'))
    B=(J[...,cols,:]/sd[cols,None]).reshape(len(co),-1,2)
    design_p=NOM.copy();design_p[:2]=[-.4,.3]
    Jdesign=sensitivity(dev,co,design_p)
    D=(Jdesign[...,cols,:]/sd[cols,None]).reshape(len(co),-1,2)
    blocks=np.einsum('nki,nkj->nij',D,D); rng=np.random.default_rng(cfg['seed']+7)
    # Each replicate has the same noise realization across design policies.
    noise_draws=rng.normal(size=(cfg['replicates'],*y.shape))
    rows=[]; sizes=[2,4,6,8,12,min(18,len(co))]
    for method in ['D-optimal','random','grid']:
        errors=np.zeros((cfg['replicates'],len(sizes)));linear=np.zeros_like(errors)
        actual_indices=range(min(4,cfg['replicates']))
        for r in range(cfg['replicates']):
            order=choose_order(blocks,method,cfg['seed']+r)
            for k,n in enumerate(sizes):
                ids=order[:n]; A=B[ids].reshape(-1,2)
                eps=noise_draws[r,ids][...,cols].ravel()
                d=np.linalg.pinv(A)@eps
                linear[r,k]=np.max(abs(d/NOM[:2]))
                if r in actual_indices:
                    obs=y[ids]+sd*noise_draws[r,ids]
                    p,_,_=fit_params(dev,co[ids],obs,cols,sd,base=np.r_[-.3,.2,NOM[2:]])
                    errors[r,k]=np.max(abs((p[:2]-NOM[:2])/NOM[:2]))
        errors=errors[:len(actual_indices)]
        prob=np.mean(errors<cfg['target_relative_error'],axis=0)
        hits=[sizes[i] for i in range(len(sizes)) if prob[i]>=.75]
        sustained=[sizes[i] for i in range(len(sizes)) if np.all(prob[i:]>=.75)]
        locprob=np.mean(linear<cfg['target_relative_error'],axis=0)
        localhits=[sizes[i] for i in range(len(sizes)) if locprob[i]>=.75]
        rows.append(dict(method=method,noise=noise,design_nominal=design_p[:2],sizes=sizes,actual_median=np.median(errors,axis=0),
                         actual_success=prob,actual_replicates=len(actual_indices),local_median=np.median(linear,axis=0),
                         local_success=np.mean(linear<cfg['target_relative_error'],axis=0),
                         conditions_to_target_75pct=hits[0] if hits else None,
                         sustained_target_75pct=sustained[0] if sustained else None,
                         local_conditions_to_target_75pct=localhits[0] if localhits else None,
                         first_choices=choose_order(blocks,method,cfg['seed'])[:6]))
    return rows
