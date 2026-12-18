import numpy as np
from .model import *
from discovery.extract import sparse_extract,evaluate,T,S,isolated_pysr
from discovery.metrics import truth_expression

def rmse(pred,y,sc,cols): return float(np.sqrt(np.mean(((pred[...,cols]-y[...,cols])/sc[cols])**2)))

def confounding(dev,cfg):
    # narrow passive conditions, stress caused primarily by ambient.
    passive=np.array([[v,t,1.,1.,0.,.04,.18] for v in (.35,.45) for t in (.02,.08,.14,.20)])
    interventions=np.array([[v,t,1.,1.,b,r,.18] for v in (.55,.8) for t in (-.05,.18)
                            for b,r in [(-1.3,.025),(1.3,.025),(0.,.16)]])
    hold=np.array([[.72,t,1.,1.,b,r,.18] for t in (0.,.15) for b,r in [(-1.,.06),(1.,.06),(0.,.12)]])
    truth=NOM.copy();truth[0]=-.45;truth[1]=.35;truth[2]=0.
    y0=dev.batch(passive,truth); yi=dev.batch(interventions,truth); yt=dev.batch(hold,truth)
    sc=scale(y0); sd=.01*sc; rng=np.random.default_rng(cfg['seed']+3)
    y0n=y0+sd*rng.normal(size=y0.shape); yin=yi+sd*rng.normal(size=yi.shape)
    # Competing mechanisms with same parameter count: beta and eta or beta and contact slope.
    # To isolate mechanisms in the primary comparison, known beta (from separate calibration)
    # and fit eta OR contact slope, not both. Joint model also examined.
    fixed=truth.copy();fixed[1:3]=0.
    rows=[]
    for design,co,y in [('passive',passive,y0n),('intervention',np.r_[passive,interventions],np.r_[y0n,yin])]:
        cols=dev.channels('I')
        for mechanism,ids in [('stress',(1,)),('contact',(2,)),('joint',(1,2))]:
            p,chisq,ok=fit_params(dev,co,y,cols,sd,indices=ids,base=fixed)
            J=sensitivity(dev,co,p,ids); A=(J[...,cols,:]/sd[cols,None]).reshape(-1,len(ids))
            singular=np.linalg.svd(A,compute_uv=False)
            rows.append(dict(design=design,model=mechanism,eta=p[1],contact_slope=p[2],chi2=chisq,
                             bic=chisq+len(ids)*np.log(A.shape[0]),train_nrmse=rmse(dev.batch(co,p),y,sc,cols),
                             heldout_nrmse=rmse(dev.batch(hold,p),yt,sc,cols),min_singular=float(singular[-1]),
                             condition=float(singular[0]/max(singular[-1],1e-20))))
    return rows

def hidden_fields(dev,cfg,co,y,sc):
    rng=np.random.default_rng(cfg['seed']+4); sd=.01*sc
    observed=y+sd*rng.normal(size=y.shape)
    cols_all=dev.channels('ITUSN',np.arange(dev.N))
    cols_partial=dev.channels('ITU',dev.placement(3,'spread'))
    # Mobility and carrier amplitude jointly unknown. Exact multiplicative
    # symmetry when carrier observation is absent.
    J=sensitivity(dev,co,NOM,(0,1,3,4))
    rows=[]
    c1=dict(cfg,case='stress_mobility',extraction={'threshold':.018,'samples':240,'pysr_iterations':cfg['pysr_iterations'],'pysr_timeout_seconds':cfg['pysr_timeout_seconds']})
    for name,cols,hide in [('direct_stress_carrier',cols_all,False),('latent_stress_known_carrier',cols_partial,False),('stress_omitted',cols_partial,True)]:
        net,p,info=fit_neural(dev,co,observed,cols,sc,seed=cfg['seed'],hide_stress=hide)
        x,nn=learned_samples(dev,co,net,p,hide_stress=hide)
        expr,ex=sparse_extract(c1,x,nn)
        sv=np.linalg.svd((J[...,cols,:]/sd[cols,None]).reshape(-1,4),compute_uv=False)
        pred=dev.batch(co,NOM,net.law(p),hide)
        rows.append(dict(mode=name,training=info,expression=str(expr),expression_ops=int(__import__('sympy').count_ops(expr)),
                         nrmse=rmse(pred,observed,sc,cols),four_parameter_singular_values=sv,
                         four_parameter_rank=int(np.sum(sv>sv[0]*1e-8))))
    # In the partial observations, alternate carrier scale must yield a
    # comparably good fit with a rescaled constitutive law.
    altbase=NOM.copy();altbase[4]=1.2
    net,p,info=fit_neural(dev,co,observed,cols_partial,sc,cfg['seed'],base=altbase)
    x,nn=learned_samples(dev,co,net,p,base=altbase)
    expr,ex=sparse_extract(c1,x,nn)
    rows.append(dict(mode='unobserved_carrier_alternate_scale',training=info,expression=str(expr),
                     expression_ops=int(__import__('sympy').count_ops(expr)),nrmse=rmse(dev.batch(co,altbase,net.law(p)),observed,sc,cols_partial),
                     assumed_carrier_scale=1.2,reference_multiplier=float(net.predict(np.zeros((1,2)),p)[0])))
    # High-noise stress omission is a separate complexity check.
    high=y+.05*sc*rng.normal(size=y.shape)
    net,p,info=fit_neural(dev,co,high,cols_partial,sc,cfg['seed'],hide_stress=True)
    x,nn=learned_samples(dev,co,net,p,hide_stress=True)
    expr,ex=sparse_extract(c1,x,nn)
    rows.append(dict(mode='stress_omitted_5pct_noise',training=info,expression=str(expr),
                     expression_ops=int(__import__('sympy').count_ops(expr)),
                     nrmse=rmse(dev.batch(co,NOM,net.law(p),True),high,sc,cols_partial),noise=.05))
    # explicit density/mobility symmetry and observed carrier breaking it.
    alt=NOM.copy();alt[3]=1.2;alt[4]=1/1.2
    partial_diff=float(np.max(abs(dev.batch(co,alt)[...,cols_partial]-y[...,cols_partial])))
    full_diff=float(np.max(abs(dev.batch(co,alt)[...,cols_all]-y[...,cols_all])))
    return rows,dict(partial_invariance_error=partial_diff,full_observation_difference=full_diff)
