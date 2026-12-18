"""Verification independent of FULL/BASELINE fitting."""
import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve, expm_multiply
from .physics import Grid, Elasticity
from .config import save_json

def rms(a): return float(np.sqrt(np.mean(np.abs(a)**2)))
def rates(errors): return np.log2(np.array(errors[:-1])/errors[1:]).tolist()

def verify(cfg, path=None):
    errs={k:[] for k in ['poisson','conduction','thermal_space','elasticity']}
    for n in (8,16,32):
        g=Grid(n); x,y=g.x.ravel(),g.y.ravel()
        # Poisson: -laplacian sin(pi*x)sin(pi*y)=2*pi²*u.
        u=np.sin(np.pi*x)*np.sin(np.pi*y)
        bc={name:0. for name in g.faces}
        errs['poisson'].append(rms(g.poisson(2*np.pi**2*u,bc)-u))
        # Variable conductivity manufactured solution: a=1+x,
        # phi=x²+y², -div(a grad phi)=-4-6x.
        a=1+x; exact=x*x+y*y
        # Boundary values evaluated at face centres.
        bc2={name:xx*xx+yy*yy for name,(xx,yy) in g.xy.items()}
        A,b,_=g.operator(a,bc2)
        errs['conduction'].append(rms(spsolve(A,b+g.h**2*(-4-6*x))-exact))
        # Thermal steady state: bottom Dirichlet, other sides insulated.
        t=np.sin(np.pi*y/2)*np.cos(np.pi*x)
        A,b,_=g.operator(1.,{'bottom':0.})
        errs['thermal_space'].append(rms(spsolve(A,b+g.h**2*1.25*np.pi**2*t)-t))
        # Elasticity manufactured field (u_x,u_y)=(sin(pi*x)sin(pi*y),0).
        el=Elasticity(g,cfg['material'],all_fixed=True)
        lam,mu=cfg['material']['lambda'],cfg['material']['shear']
        def body(x,y):
            return np.stack([(lam+3*mu)*np.pi**2*np.sin(np.pi*x)*np.sin(np.pi*y),
                             -(lam+mu)*np.pi**2*np.cos(np.pi*x)*np.cos(np.pi*y)],axis=-1)
        disp,_=el.solve(np.zeros(g.N),body)
        xx,yy=np.meshgrid(np.linspace(0,1,n+1),np.linspace(0,1,n+1))
        errs['elasticity'].append(rms(disp[::2]-np.sin(np.pi*xx.ravel())*np.sin(np.pi*yy.ravel()))+rms(disp[1::2]))
    # Temporal convergence against exact semi-discrete evolution.
    g=Grid(8); A,_,_=g.operator(1.,{'bottom':0.})
    initial=np.sin(np.pi*g.y.ravel()/2)*np.cos(np.pi*g.x.ravel())
    exact=expm_multiply(-A*.07/g.h**2,initial)
    terr=[]
    for steps in (8,16,32):
        z=initial.copy()
        for _ in range(steps): z=g.thermal(z,np.ones(g.N),np.zeros(g.N),0.,.07/steps)
        terr.append(rms(z-exact))
    # Conservation, linear conduction, and zero-thermal-strain sanity.
    g=Grid(9); phi,I,Q=g.electrical(np.ones(g.N),1.2,1.4)
    energy=abs(np.sum(Q)*g.h**2-I*1.2)
    current=abs(I-1.2*1.4)
    profile=rms(phi-1.2*(1-g.x.ravel()))
    el=Elasticity(g,cfg['material']); u,s=el.solve(np.zeros(g.N))
    report={'mesh_sizes':[8,16,32],'spatial_errors':errs,'spatial_rates':{k:rates(v) for k,v in errs.items()},
            'temporal_errors':terr,'temporal_rates':rates(terr),'joule_energy_error':energy,
            'current_error':current,'potential_error':profile,'zero_thermal_displacement':rms(u)}
    report['passed']=bool(all(min(v)>1.65 for v in report['spatial_rates'].values()) and min(report['temporal_rates'])>.85 and max(energy,current,profile,rms(u))<1e-10)
    if path: save_json(path,report)
    if not report['passed']: raise RuntimeError(f'Forward verification failed: {report}')
    return report
