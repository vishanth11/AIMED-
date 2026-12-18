"""Admissibility screens, independent from measurement fit."""
import numpy as np
import sympy as sp
from .model import *
from discovery.extract import T,S,evaluate

DOMAIN=(-.15,.65,-.35,.35)
# dimensional exponents (M,L,t,temperature); reference scales explicit
DIM={'theta':(0,0,0,0),'sigma':(0,0,0,0),'T_kelvin':(0,0,0,1),'stress_pa':(1,-1,-2,0)}
def dimensions(expr):
    if expr.is_Number:return (0,0,0,0)
    if expr.is_Symbol:return DIM[str(expr)]
    if expr.is_Add:
        dims=[dimensions(a) for a in expr.args]
        if any(d!=dims[0] for d in dims):raise ValueError('incompatible addition')
        return dims[0]
    if expr.is_Mul:return tuple(sum(d) for d in zip(*(dimensions(a) for a in expr.args)))
    if expr.is_Pow and expr.exp.is_number:return tuple(float(expr.exp)*a for a in dimensions(expr.base))
    raise ValueError('unsupported dimensional function')

def screens(expr,declared_expr,heat_factor,dev,co):
    a,b,c,d=DOMAIN
    x=np.array([[t,s] for t in np.linspace(a,b,121) for s in np.linspace(c,d,81)])
    f=evaluate(expr,x); dt=evaluate(sp.diff(expr,T),x)
    unit=True
    try:unit=dimensions(declared_expr)==(0,0,0,0)
    except (ValueError,KeyError):unit=False
    # Screen on declared finite operating box (not global symbolic proof).
    positive=bool(np.all(np.isfinite(f)) and np.min(f)>0)
    monotonic=bool(np.max(dt)<=1e-6)
    limit=bool(abs(float(expr.subs({T:0,S:0}))-1)<.005)
    # Energy check at observation conditions, even for decoy with changed heat law.
    energy=[];thermal=[]
    fn=sp.lambdify((T,S),expr,'numpy')
    for condition in co:
        try:
            _,_,audit=dev.simulate(condition,NOM,lambda t,s:np.broadcast_to(fn(t,s),t.shape),heat_factor=heat_factor,audit=True)
            energy.extend(abs(audit[:,0]));thermal.extend(abs(audit[:,1]))
        except ValueError:energy.append(np.inf);thermal.append(np.inf)
    # Positivity ensures local Joule dissipation and Fourier entropy production
    # are nonnegative for positive absolute T, k. No cross-flux Onsager pair.
    return {'units':bool(unit),'energy':bool(max(energy+thermal)<1e-9),'entropy':positive and heat_factor>=0,
            'monotonic_temperature':monotonic,'reference_limit':limit,
            'min_multiplier':float(np.min(f)),'max_temp_derivative':float(np.max(dt)),
            'energy_balance_max':float(max(energy+thermal)),'onsager':'not applicable: no independent cross fluxes'}

def ablation(dev,cfg):
    co=np.array([[.35,t,1.,1.,0.,0.,0.] for t in [.02,.05,.08,.11]])
    truth=1-.45*T+.35*S
    # All decoys nearly coincide on a deliberately narrow observed domain.
    candidates=[('truth',truth,truth,1.),
                ('units_decoy',truth,1-.45*sp.Symbol('T_kelvin')+.35*S,1.),
                ('energy_decoy',truth,truth,1.003),
                ('entropy_decoy',truth-2*(T/.65)**10,truth-2*(T/.65)**10,1.),
                ('monotonic_decoy',truth+.5*(T/.65)**8,truth+.5*(T/.65)**8,1.),
                ('limit_decoy',truth+.007,truth+.007,1.)]
    y=dev.batch(co);sc=scale(y);cols=dev.channels('ITU',dev.placement(3,'spread'))
    rows=[]
    for name,expr,decl,hf in candidates:
        fn=sp.lambdify((T,S),expr,'numpy')
        pred=np.array([dev.simulate(c,NOM,lambda t,s:np.broadcast_to(fn(t,s),t.shape),heat_factor=hf)[0] for c in co])
        fit=float(np.sqrt(np.mean(((pred[...,cols]-y[...,cols])/sc[cols])**2)))
        check=screens(expr,decl,hf,dev,co)
        flags=['units','energy','entropy','monotonic_temperature','reference_limit']
        rows.append(dict(name=name,expression=str(expr),nrmse=fit,checks=check,
                         accepted_full=all(check[k] for k in flags),
                         accepted_without={k:all(check[j] for j in flags if j!=k) for k in flags}))
    # Separate linear irreversible transport demonstration; not part of PDE.
    L=np.array([[2.,.3],[.3,1.]])
    bad=np.array([[2.,.4],[.1,1.]])
    reciprocity={'symmetric_pass':bool(np.allclose(L,L.T)),'asymmetric_rejected':not np.allclose(bad,bad.T),
                 'positive_semidefinite':bool(np.linalg.eigvalsh(L).min()>=0),'applicable_to_device':False}
    return rows,reciprocity

def neural_penalty_demo(dev,cfg):
    rng=np.random.default_rng(cfg['seed']+11)
    co=np.array([[.4,t,1.,1.,0.,0.,0.] for t in [.02,.05,.08,.11]])
    y=dev.batch(co);sc=scale(y);obs=y+.01*sc*rng.normal(size=y.shape)
    cols=dev.channels('I');check=np.array([[t,s] for t in np.linspace(-.15,.65,101) for s in [-.35,0,.35]])
    result=[]
    for constrained in [False,True]:
        net,p,info=fit_neural(dev,co,obs,cols,sc,cfg['seed'],physical_penalty=constrained)
        derivative=p[1]+((1-np.tanh(check@net.W+net.b)**2)*net.W[0])@p[3:]
        pred=dev.batch(co,NOM,net.law(p))
        result.append(dict(constrained=constrained,training=info,reference_value=float(net.predict(np.zeros((1,2)),p)[0]),
                           min_multiplier=float(net.predict(check,p).min()),max_temperature_derivative=float(derivative.max()),
                           observation_nrmse=float(np.sqrt(np.mean(((pred[...,cols]-obs[...,cols])/sc[cols])**2)))))
    return result
