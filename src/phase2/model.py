"""Phase 2 extension of the verified cell-centred FD/Q1 model.
Quaternion-free, scalar constitutive model; all values nondimensional.
"""
from itertools import product
import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve
from scipy.optimize import least_squares
from discovery.physics import Grid, Elasticity
from discovery.laws import CouplingNet
# Parameters: beta, eta, contact-temperature slope, mobility amplitude,
# carrier-density amplitude, ambient offset, thickness, sink-resistance offset.
NOM=np.array([-.45,.35,0.,1.,1.,0.,1.,0.])
NAMES=['beta','eta','contact_slope','mobility_amplitude','carrier_amplitude','ambient_offset','thickness','sink_offset']
BOUNDS=np.array([[-1.2,-1.,-0.8,.5,.5,-.15,.75,-.09],[.6,1.,2.,1.5,1.5,.15,1.25,.25]])

class Device2:
    def __init__(self,cfg):
        self.cfg=cfg; self.g=Grid(cfg['grid']); self.el=Elasticity(self.g,cfg['material'])
        self.N=self.g.N; self.steps=cfg['steps']; self.dt=cfg['end_time']/self.steps
        self.capacity=cfg['material']['heat_capacity']
        # Unit lateral bending-like traction: opposite horizontal side tractions
        # proportional to y-0.5, integrated with nodal trapezoid quadrature.
        n=self.g.n; nodes=np.arange((n+1)**2).reshape(n+1,n+1)
        y=np.linspace(0,1,n+1); weights=np.ones(n+1)/n; weights[[0,-1]]*=.5
        force=np.zeros(self.el.nd); force[2*nodes[:,0]]=-(y-.5)*weights
        force[2*nodes[:,-1]]=(y-.5)*weights
        self.bend_u=np.zeros(self.el.nd)
        self.bend_u[self.el.free]=self.el.factor.solve(force[self.el.free])
        self.bend_stress=self.bend_u[self.el.ed]@self.el.B.T@self.el.D.T
        self.iT=slice(1,1+self.N); self.iU=1+self.N
        self.iS=slice(self.iU+1,self.iU+1+self.N); self.iN=self.iU+1+self.N
    def mech(self,t,bend):
        u,s=self.el.solve(t)
        return u+bend*self.bend_u,s+bend*self.bend_stress
    def simulate(self,co,p=NOM,law=None,hide_stress=False,heat_factor=1.,audit=False):
        # condition: voltage, ambient, nominal carrier power, pulse fraction,
        # known bending traction amplitude, known thermal sink resistance, Rc0.
        V,amb,power,pulse,bend,Rth,Rc0=co
        beta,eta,rt,amp,density,offset,thick,sink=p
        amb=amb+offset; theta=np.full(self.N,amb,dtype=np.result_type(p,float))
        if np.min(1+theta.real)<=0: raise ValueError("nonpositive absolute temperature")
        u,s=self.mech(theta,bend); obs=[]; states=[]; budgets=[]
        k=self.cfg['material']['k0']; mass=self.capacity*self.g.h**2/self.dt
        bottom=self.g.faces['bottom']; R=Rth+sink
        face=self.g.h/(self.g.h/(2*k)+R)
        if face.real<=0 or R.real<0: raise ValueError('invalid thermal boundary')
        A,b,_=self.g.operator(k,{})
        diag=np.zeros(self.N,dtype=np.result_type(p,float)); diag[bottom]=face
        A=A+diags(diag+mass); b=diag*amb
        for j in range(self.steps):
            sig=s[:,0]; used=np.zeros_like(sig) if hide_stress else sig
            f=amp*(1+beta*theta+eta*used) if law is None else amp*law(theta,used)
            if np.any(f.real<=0) or density.real<=0 or thick.real<=0: raise ValueError('nonpassive material')
            rc=Rc0*(1+rt*theta.mean())
            if rc.real<0: raise ValueError('negative contact resistance')
            # Unit intrinsic drive: series resistance solved algebraically.
            _,G,q=self.g.electrical(f,1.,power*density)
            G=G*thick
            v=V if j*self.dt<pulse*self.cfg['end_time'] else 0.
            vi=v/(1+rc*G); I=G*vi; Q=q*vi**2*heat_factor
            old=theta
            theta=spsolve(A,b+self.g.h**2*Q+mass*old)
            if np.min(1+theta.real)<=0: raise ValueError("nonpositive absolute temperature")
            un,sn=self.mech(theta,bend)
            obs.append(np.r_[I,theta,un[self.el.top].mean(),sig,power*density])
            states.append(np.stack([old,sig,f,np.full(self.N,power*density)]))
            if audit:
                terminal=v*I; device=Q.sum()*self.g.h**2*thick; contact=I**2*rc
                heat_storage=mass*np.sum(theta-old)*thick
                sink_flux=face*np.sum(theta[bottom]-amb)*thick
                # Discrete Fourier and contact entropy; each is nonnegative for
                # positive temperatures and positive conductance.
                Ti,Tj=1+theta[self.g.i],1+theta[self.g.j]
                conduction=k*np.sum((Ti-Tj)**2/(Ti*Tj))*thick
                Tb=1+theta[bottom]; Ta=1+amb
                boundary=face*np.sum((Tb-Ta)**2/(Tb*Ta))*thick
                entropy=(Q/(1+theta)).sum()*self.g.h**2*thick+contact/(1+amb)+conduction+boundary
                budgets.append([terminal-device-contact,heat_storage+sink_flux-device,entropy])
            u,s=un,sn
        return np.array(obs),np.array(states),np.array(budgets)
    def batch(self,conditions,p=NOM,law=None,hide_stress=False):
        return np.array([self.simulate(c,p,law,hide_stress)[0] for c in conditions])
    def channels(self,kind='ITU',sensors=None):
        sensors=np.array([] if sensors is None else sensors,dtype=int)
        cols=[0]
        if 'T' in kind: cols.extend((1+sensors).tolist())
        if 'U' in kind: cols.append(self.iU)
        if 'S' in kind: cols.extend((self.iS.start+sensors).tolist())
        if 'N' in kind: cols.append(self.iN)
        return np.array(cols)
    def placement(self,count,mode):
        x,y=self.g.x.ravel(),self.g.y.ravel()
        if count==0:return np.array([],dtype=int)
        if mode=='hot': return np.argsort(-y+0.01*abs(x-.5))[:count]
        if mode=='sink': return np.argsort(y+0.01*abs(x-.5))[:count]
        chosen=[int(np.argmin((x-.5)**2+(y-.5)**2))]
        for _ in range(count-1):
            dist=np.min([(x-x[i])**2+(y-y[i])**2 for i in chosen],axis=0); dist[chosen]=-1
            chosen.append(int(np.argmax(dist)))
        return np.array(chosen)

def conditions(intervention=False,contact=0.,sink=0.):
    base=np.array(list(product([.65,1.,1.35],[-.12,.05,.22],[.7,1.25],[.55,1.])))
    return np.column_stack([base,np.zeros(len(base)),np.full(len(base),sink),np.full(len(base),contact)])

def scale(y):
    return np.maximum(np.sqrt(np.mean(y*y,axis=(0,1))),.025)

def subset(y,cols): return y[...,cols]
def sensitivity(dev,co,p,indices=(0,1),law=None):
    """Complex-step tangent of the entire recurrent sparse solve."""
    jac=[]
    for i in indices:
        z=np.asarray(p,dtype=complex); z[i]+=1j*1e-25
        jac.append(dev.batch(co,z,law).imag/1e-25)
    return np.stack(jac,axis=-1)

def fit_params(dev,co,y,cols,sd,indices=(0,1),base=NOM,start=None,max_nfev=25,hide_stress=False):
    base=np.array(base)
    indices=np.array(indices,dtype=int)
    def fun(x):
        p=base.astype(np.result_type(x,float));p[indices]=x
        return ((dev.batch(co,p,hide_stress=hide_stress)[...,cols]-y[...,cols])/sd[cols]).ravel()
    lower=BOUNDS[0,indices].copy()
    if 7 in indices: lower[np.flatnonzero(indices==7)[0]]=max(lower[np.flatnonzero(indices==7)[0]],-float(np.min(co[:,5])))
    opt=least_squares(fun,base[indices] if start is None else start,jac='cs',
                      bounds=(lower,BOUNDS[1,indices]),max_nfev=max_nfev,
                      ftol=1e-8,xtol=1e-8,gtol=1e-8)
    p=base.copy();p[indices]=opt.x
    return p, float(np.sum(opt.fun**2)), bool(opt.success)

def fit_neural(dev,co,y,cols,sd,seed,base=NOM,hide_stress=False,hidden=4,physical_penalty=False,start=None):
    net=CouplingNet('stress_mobility',hidden,seed)
    # fixed feature NN trained only against observed outputs and weak curvature prior.
    # Smooth penalties remain complex-step differentiable. Bounds checked
    # independently after training; these are sampled-domain priors, not proof.
    check=np.array([[t,s] for t in np.linspace(-.15,.65,15) for s in [-.35,0,.35]])
    if hide_stress: check[:,1]=0.
    def smooth_relu(q):return .5*(q+np.sqrt(q*q+1e-8))
    def fun(x):
        r=(dev.batch(co,base,net.law(x),hide_stress)[...,cols]-y[...,cols])/sd[cols]
        res=np.r_[r.ravel()/np.sqrt(r.size),.06*x[3:]]
        if physical_penalty:
            z=check@net.W+net.b
            dt=x[1]+((1-np.tanh(z)**2)*net.W[0])@x[3:]
            res=np.r_[res,2*smooth_relu(.02-net.predict(check,x))/np.sqrt(len(check)),
                      2*smooth_relu(dt)/np.sqrt(len(check)),2*(net.predict(np.zeros((1,2)),x)-1)]
        return res
    opt=least_squares(fun,np.zeros(net.n) if start is None else start,jac='cs',bounds=(-1.1,1.1),
                      max_nfev=30,ftol=1e-8,xtol=1e-8,gtol=1e-8)
    return net,opt.x,dict(success=bool(opt.success),cost=float(opt.cost))

def learned_samples(dev,co,net,p,base=NOM,hide_stress=False,seed=57,n=240):
    x=np.concatenate([dev.simulate(c,base,net.law(p),hide_stress)[1][:,:2,:].transpose(0,2,1).reshape(-1,2) for c in co])
    if hide_stress:x[:,1]=0.
    rng=np.random.default_rng(seed);x=x[rng.choice(len(x),min(n,len(x)),replace=False)]
    return x,net.predict(x,p)
