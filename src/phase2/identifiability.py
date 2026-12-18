import numpy as np
import sympy as sp
from scipy.stats import chi2
from scipy.optimize import least_squares
from .model import *

def structural():
    # Lumped ODE: theta'=a V I-b(theta-ambient); initial theta known.
    # I/V = g(1+beta theta+eta(-k theta+z)); theta reconstructible from I.
    g,b,e,k,t,z=sp.symbols('g beta eta k theta z', nonzero=True)
    expr=g*(1+b*t+e*(-k*t+z))
    passive=sp.Matrix([g,g*(b-k*e)]).jacobian([g,b,e])
    active=sp.Matrix([g,g*(b-k*e),g*e]).jacobian([g,b,e])
    delta=sp.symbols('delta')
    invariant=sp.simplify(expr.subs(z,0).subs({b:b+k*delta,e:e+delta},simultaneous=True)-expr.subs(z,0))
    assert invariant==0 and passive.rank()==2 and active.rank()==3
    return {'ode':"theta_dot=a*V*I-b_cool*(theta-ambient); sigma=-k*theta+z; I/V=g*(1+beta*theta+eta*sigma)",
            'passive_coefficient_jacobian':str(passive),'active_coefficient_jacobian':str(active),
            'passive_rank':passive.rank(),'active_rank':active.rank(),'active_determinant':str(sp.factor(active.det())),
            'passive_symmetry':'beta -> beta+k*delta, eta -> eta+delta',
            'invariant':str(invariant),'global_reconstruction':'g=c0; eta=cz/c0; beta=ct/c0+k*eta, g!=0',
            'carrier_mobility_symmetry':'g=n0*mu0; n0 -> a*n0, mu0 -> mu0/a',
            'scope':'Exact input-output coefficient elimination for this lumped rational ODE, known thermal parameters/initial state, independently exciting theta and z; not a structural global proof for distributed PDE.'}

def fim(j,sd,cols,idx=None):
    if idx is not None:j=j[idx]
    A=(j[...,cols,:]/sd[cols,None]).reshape(-1,j.shape[-1])
    return A.T@A,A

def stats(F):
    eig=np.linalg.eigvalsh(F); rank=int(np.sum(eig>max(eig[-1],1e-20)*1e-10))
    if rank<len(eig): return {'rank':rank,'lambda_min':float(max(eig[0],0)),'condition':None,'max_relative_se':None}
    cov=np.linalg.inv(F)
    return {'rank':rank,'lambda_min':float(eig[0]),'condition':float(eig[-1]/eig[0]),
            'max_relative_se':float(np.max(np.sqrt(np.diag(cov))/np.abs(NOM[:len(eig)])))}

def map_and_recovery(dev,cfg,co,y,J,sc):
    rng=np.random.default_rng(cfg['seed']+1); rows=[]
    for noise in cfg['noise']:
      for kind in ['I','IT','ITU']:
       for n in ([0] if kind=='I' else [1,3,5]):
        for place in (['none'] if n==0 else ['hot','sink','spread']):
            cols=dev.channels(kind,dev.placement(n,place) if n else [])
            F,A=fim(J,noise*sc,cols)
            # Local predicted repeated recovery: independent standard Gaussian residuals.
            d=np.linalg.pinv(A)@rng.normal(size=(A.shape[0],cfg['replicates']))
            err=np.max(np.abs(d/NOM[:2,None]),axis=0)
            rows.append(dict(noise=noise,kind=kind,sensors=n,placement=place,**stats(F),
                             predicted_success=float(np.mean(err<cfg['target_relative_error']))))
    # Nonlinear actual recovery on contrasting designs, independent datasets.
    actual=[]
    for noise in cfg['noise']:
      for kind,n,place in [('I',0,'none'),('ITU',3,'hot'),('ITU',3,'sink')]:
        cols=dev.channels(kind,dev.placement(n,place) if n else [])
        F,A=fim(J,noise*sc,cols); local=[]; real=[]
        for rep in range(4):
            eps=rng.normal(size=y.shape); obs=y+noise*sc*eps
            p,_,ok=fit_params(dev,co,obs,cols,noise*sc,base=np.r_[-.2,.15,NOM[2:]])
            real.append(float(np.max(np.abs((p[:2]-NOM[:2])/NOM[:2]))))
            loc=np.linalg.pinv(A)@eps[...,cols].ravel()
            local.append(float(np.max(np.abs(loc/NOM[:2]))))
        actual.append(dict(noise=noise,kind=kind,placement=place,actual_errors=real,
                           predicted_errors=local,actual_success=float(np.mean(np.array(real)<cfg['target_relative_error'])),
                           predicted_success=float(np.mean(np.array(local)<cfg['target_relative_error'])),**stats(F)))
    return rows,actual

def profiles(dev,cfg,co,y,J,sc):
    rng=np.random.default_rng(cfg['seed']+2);noise=.01; sd=noise*sc
    obs=y+sd*rng.normal(size=y.shape); rows=[]
    for kind in ['I','ITU']:
        cols=dev.channels(kind,dev.placement(3,'spread'))
        opt,minimum,_=fit_params(dev,co,obs,cols,sd)
        F,A=fim(J,sd,cols); se=np.sqrt(np.diag(np.linalg.inv(F)))
        for k in range(2):
            other=1-k
            xs=np.unique(np.r_[np.clip(opt[k]+np.linspace(-4,4,cfg['profile_points'])*se[k],BOUNDS[0,k],BOUNDS[1,k]),opt[k]])
            vals=[]
            for val in xs:
                base=opt.copy();base[k]=val
                _,sse,_=fit_params(dev,co,obs,cols,sd,indices=(other,),base=base,max_nfev=15)
                vals.append(max(0.,sse-minimum))
            cut=float(chi2.ppf(.95,1))
            # interpolate threshold crossings; censor if grid does not cross.
            center=int(np.argmin(abs(xs-opt[k]))); lo=hi=None
            for i in range(center-1,-1,-1):
                if vals[i]>=cut>vals[i+1]:
                    lo=float(np.interp(cut,[vals[i+1],vals[i]],[xs[i+1],xs[i]]));break
            for i in range(center,len(xs)-1):
                if vals[i]<=cut<vals[i+1]:
                    hi=float(np.interp(cut,[vals[i],vals[i+1]],[xs[i],xs[i+1]]));break
            rows.append(dict(kind=kind,parameter=['beta','eta'][k],estimate=opt[k],x=xs,delta_chi2=vals,
                             threshold=cut,interval=[lo,hi],width=None if lo is None or hi is None else hi-lo,
                             local_se=se[k],noise=noise))
    return rows

def phase1_comparison(cfg,reference_path='data/phase1_reference_report.json'):
    """Exact grid/sensor/split recreation of Phase 1 and its saved recovery results."""
    import json
    from pathlib import Path
    if not Path(reference_path).exists(): return {'status':'reference not available'}
    ref=json.loads(Path(reference_path).read_text())
    c=dict(cfg,grid=7,steps=8);dev=Device2(c);co=conditions()
    test=np.flatnonzero((co[:,0]==max(co[:,0]))&(co[:,1]>min(co[:,1])))
    rest=np.setdiff1d(np.arange(len(co)),test);rng=np.random.default_rng(cfg['seed']);rng.shuffle(rest)
    nv=round(len(rest)*.21);train=rest[nv:]
    rng=np.random.default_rng(cfg['seed']+9);sensors=np.sort(rng.choice(dev.N,4,replace=False))
    cols=dev.channels('ITU',sensors)
    y=dev.batch(co[train]);sc=scale(y);J=sensitivity(dev,co[train],NOM)
    rows=[]
    for r in ref['noise']+ref['efficiency']:
        n=r['train_count'];noise=r['noise'];F,A=fim(J[:n],noise*sc,cols)
        # Compare actual support, coefficients and FIM forecast, not a claim
        # that affine FIM predicts selection of a nonlinear symbolic model.
        rows.append(dict(noise=noise,train_count=n,**stats(F),
                         phase1_exact_support=r['equation'].get('exact_support',False),
                         phase1_coefficient_errors=r['equation']['coefficient_relative_errors'],
                         phase1_curve_rmse=r['equation']['curve_relative_rmse']))
    return {'sensors':sensors,'rows':rows,'scope':'FIM assumes known affine support. Predicts parameter precision, not symbolic support selection; 5% Phase1 structural failure can occur despite finite FIM.'}
