"""Conservative cell-centred finite differences and Q1 elasticity on [0,1]^2."""
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve, splu
from .laws import true_multiplier

class Grid:
    def __init__(self,n):
        self.n=n; self.h=1/n; self.N=n*n
        q=(np.arange(n)+.5)*self.h
        self.x,self.y=np.meshgrid(q,q)
        ids=np.arange(self.N).reshape(n,n)
        self.i=np.r_[ids[:,:-1].ravel(),ids[:-1,:].ravel()]
        self.j=np.r_[ids[:,1:].ravel(),ids[1:,:].ravel()]
        self.faces={'left':ids[:,0],'right':ids[:,-1],'bottom':ids[0,:],'top':ids[-1,:]}
        self.xy={'left':(np.zeros(n),q),'right':(np.ones(n),q),
                 'bottom':(q,np.zeros(n)),'top':(q,np.ones(n))}
    def operator(self,a,bc):
        """Integrated -div(a grad) and Dirichlet RHS; omitted faces are no flux."""
        a=np.broadcast_to(a,(self.N,))
        i,j=self.i,self.j
        g=2*a[i]*a[j]/(a[i]+a[j])
        d=np.zeros(self.N,dtype=g.dtype); rhs=d.copy()
        np.add.at(d,i,g); np.add.at(d,j,g)
        for name,val in bc.items():
            ids=self.faces[name]; z=2*a[ids]
            d[ids]+=z; rhs[ids]+=z*val
        A=coo_matrix((np.r_[d,-g,-g],(np.r_[np.arange(self.N),i,j],np.r_[np.arange(self.N),j,i])),shape=(self.N,self.N)).tocsc()
        return A,rhs,g
    def poisson(self,charge,bc):
        A,b,_=self.operator(1.,bc)
        return spsolve(A,b+self.h**2*np.asarray(charge).reshape(-1))
    def electrical(self,mu,V,power):
        # n=1; power represents known conductivity/density scale, not extra heating.
        a=power*mu
        A,b,g=self.operator(a,{'left':V,'right':0.})
        phi=spsolve(A,b)
        heat=np.zeros(self.N,dtype=phi.dtype)
        e=g*(phi[self.i]-phi[self.j])**2/2
        np.add.at(heat,self.i,e); np.add.at(heat,self.j,e)
        l,r=self.faces['left'],self.faces['right']
        heat[l]+=2*a[l]*(V-phi[l])**2
        heat[r]+=2*a[r]*phi[r]**2
        I=np.sum(2*a[l]*(V-phi[l]))
        return phi,I,heat/self.h**2
    def thermal(self,theta,k,Q,ambient,dt,capacity=1.):
        A,b,_=self.operator(k,{'bottom':ambient})
        mass=capacity*self.h**2/dt
        return spsolve(A+diags(np.full(self.N,mass)),b+self.h**2*Q+mass*theta)

class Elasticity:
    """Plane strain, bilinear elements on the FD cell grid; bottom clamped,
    remaining sides traction free. Thermal eigenstrain is 3D isotropic."""
    def __init__(self,g,m,all_fixed=False):
        self.g=g; n=g.n; h=g.h; self.m=m
        lam,mu=m['lambda'],m['shear']
        self.D=np.array([[lam+2*mu,lam,0],[lam,lam+2*mu,0],[0,0,mu]])
        self.thermal_vec=(3*lam+2*mu)*m['alpha']*np.array([1,1,0])
        nodes=np.arange((n+1)**2).reshape(n+1,n+1)
        el=np.stack([nodes[:-1,:-1],nodes[:-1,1:],nodes[1:,1:],nodes[1:,:-1]],-1).reshape(-1,4)
        self.ed=np.stack([2*el,2*el+1],-1).reshape(-1,8)
        self.nd=2*(n+1)**2
        def shape(r,s):
            signs=np.array([[-1,-1],[1,-1],[1,1],[-1,1]])
            N=(1+signs[:,0]*r)*(1+signs[:,1]*s)/4
            dx=signs[:,0]*(1+signs[:,1]*s)/(2*h)
            dy=signs[:,1]*(1+signs[:,0]*r)/(2*h)
            B=np.zeros((3,8)); B[0,::2]=dx; B[1,1::2]=dy; B[2,::2]=dy; B[2,1::2]=dx
            return N,B
        self.quad=[shape(r,s) for r in (-1/np.sqrt(3),1/np.sqrt(3)) for s in (-1/np.sqrt(3),1/np.sqrt(3))]
        self.B=shape(0,0)[1]
        Ke=sum(B.T@self.D@B*h*h/4 for _,B in self.quad)
        self.fe=sum(B.T@self.thermal_vec*h*h/4 for _,B in self.quad)
        row=np.repeat(self.ed,8,axis=1).ravel(); col=np.tile(self.ed,(1,8)).ravel()
        K=coo_matrix((np.tile(Ke.ravel(),g.N),(row,col)),shape=(self.nd,self.nd)).tocsc()
        fixed=nodes[0,:]
        if all_fixed: fixed=np.unique(np.r_[fixed,nodes[-1,:],nodes[:,0],nodes[:,-1]])
        self.free=np.setdiff1d(np.arange(self.nd),np.r_[2*fixed,2*fixed+1])
        self.K=K[self.free,:][:,self.free].tocsc()
        self.factor=splu(self.K)
        self.top=2*nodes[-1,:]+1
    def solve(self,theta,body=None):
        f=np.zeros(self.nd,dtype=np.result_type(theta,float))
        local=theta[:,None]*self.fe
        if body is not None:
            # Body force evaluated at quadrature coordinates.
            for N,B in self.quad:
                xy=np.stack([self.g.x.ravel(),self.g.y.ravel()],-1)
                off=N@np.array([[-.5,-.5],[.5,-.5],[.5,.5],[-.5,.5]])*self.g.h
                vals=body(xy[:,0]+off[0],xy[:,1]+off[1])
                local+= (N[None,:,None]*vals[:,None,:]).reshape(-1,8)*self.g.h**2/4
        np.add.at(f,self.ed.ravel(),local.ravel())
        u=np.zeros(self.nd,dtype=f.dtype)
        if np.iscomplexobj(f):
            u[self.free]=self.factor.solve(f[self.free].real)+1j*self.factor.solve(f[self.free].imag)
        else: u[self.free]=self.factor.solve(f[self.free])
        stress=u[self.ed]@self.B.T@self.D.T-theta[:,None]*self.thermal_vec
        return u,stress

class Device:
    def __init__(self,cfg):
        self.cfg=cfg; self.g=Grid(cfg['grid']); self.m=cfg['material']; self.el=Elasticity(self.g,self.m)
        self.dt=cfg['end_time']/cfg['steps']
        # Charge-neutral reference Poisson solve. Electrochemical driving potential
        # is independently computed via charge-conserving conduction.
        self.psi=self.g.poisson(np.zeros(self.g.N),{'left':0.,'right':0.})
        rng=np.random.default_rng(cfg['seed']+9)
        self.sensors=np.sort(rng.choice(self.g.N,cfg['sensor_count'],replace=False))
    def simulate(self,condition,mode='full',law=None):
        if mode not in ('full','learned','baseline'): raise ValueError(mode)
        if mode=='learned' and law is None: raise ValueError('learned mode requires a law')
        V,ambient,power,pulse=condition
        theta=np.full(self.g.N,ambient)
        u,stress=self.el.solve(theta)
        rows=[]; fields=[]
        for step in range(self.cfg['steps']):
            if mode=='full': f=true_multiplier(self.cfg['case'],theta,stress[:,0],self.m)
            elif mode=='learned': f=law(theta,stress[:,0])
            else: f=np.ones_like(theta)
            # Complex-step derivative path stays analytic.
            if np.any(f.real<=0): raise ValueError('Nonpositive coupling; restrict operating range')
            mu=self.m['mu0']*(f if self.cfg['case']!='thermal_conductivity' else np.ones_like(f))
            k=self.m['k0']*(f if self.cfg['case']=='thermal_conductivity' else np.ones_like(f))
            voltage=V if step*self.dt < pulse*self.cfg['end_time'] else 0.
            phi,I,Q=self.g.electrical(mu,voltage,power)
            old=theta; old_stress=stress.copy()
            theta=self.g.thermal(theta,k,Q,ambient,self.dt,self.m['heat_capacity'])
            u,stress=self.el.solve(theta)
            rows.append(np.r_[I,theta[self.sensors],np.mean(u[self.el.top])])
            fields.append(np.stack([old,theta,phi,Q,old_stress[:,0],f,stress[:,0],stress[:,1],stress[:,2],u[self.el.ed[:,::2]].mean(axis=1),u[self.el.ed[:,1::2]].mean(axis=1),self.psi]))
        return np.stack(rows),np.stack(fields)
