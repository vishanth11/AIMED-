import numpy as np
from scipy.optimize import least_squares
from .physics import Device
from .laws import CouplingNet,features

def predictions(dev,conditions,law=None,mode='learned'):
    return np.stack([dev.simulate(c,mode,law)[0] for c in conditions])

def fit(cfg, dataset, count=None, backend="scipy"):
    dev=Device(cfg)
    net=CouplingNet(cfg['case'],cfg['training']['hidden'],cfg['seed'])
    if not np.array_equal(dev.sensors,dataset['sensors']): raise ValueError('Sensor mismatch')
    if count is not None and count < 1: raise ValueError('count must be positive')
    train=dataset['train'][:count]
    val=dataset['val']; conditions=dataset['conditions']
    observed=dataset['observed']; scale=dataset['scale']
    w=cfg['training']['weights']
    # channel group weights divided by channel count, then RMS normalized.
    weights=np.sqrt(np.r_[w[0],np.full(cfg['sensor_count'],w[1]/cfg['sensor_count']),w[2]])
    def residual(p):
        pred=predictions(dev,conditions[train],net.law(p))
        r=((pred-observed[train])/scale*weights).ravel()/np.sqrt(len(train)*cfg['steps'])
        # Stabilize hidden high-curvature residual while preserving affine skip.
        reg=np.sqrt(cfg['training']['ridge'])*p[1+net.d:]
        return np.r_[r,reg]
    # Complex-step Jacobian differentiates each implicit sparse solve and recurrence.
    # Discrete residuals enforced by construction, so no competing soft PDE penalty.
    if backend == "torch":
        # Custom autograd operator bridges the sparse implicit solver, avoiding
        # dense Torch matrices. The VJP uses the same complex-step derivatives.
        import torch
        torch.manual_seed(cfg['seed'])
        class SolverResidual(torch.autograd.Function):
            @staticmethod
            def forward(ctx, p):
                a=p.detach().cpu().numpy().copy()
                ctx.a=a
                return torch.tensor(residual(a),dtype=p.dtype,device=p.device)
            @staticmethod
            def backward(ctx, grad):
                a=ctx.a; v=grad.detach().cpu().numpy()
                Jv=[]
                for j in range(len(a)):
                    z=a.astype(complex); z[j]+=1j*1e-25
                    Jv.append(np.dot(v,residual(z).imag/1e-25))
                return torch.tensor(Jv,dtype=grad.dtype,device=grad.device)
        latent=torch.nn.Parameter(torch.zeros(net.n,dtype=torch.float64))
        opt_t=torch.optim.LBFGS([latent],max_iter=cfg['training']['max_nfev'],
                                tolerance_grad=1e-9,tolerance_change=1e-12,line_search_fn='strong_wolfe')
        calls=0
        def closure():
            nonlocal calls
            calls+=1; opt_t.zero_grad()
            parameters=1.5*torch.tanh(latent)
            rr=SolverResidual.apply(parameters)
            loss=.5*rr.square().sum()
            loss.backward()
            return loss
        opt_t.step(closure)
        p=(1.5*torch.tanh(latent)).detach().numpy()
        info={'nfev':calls,'success':None,'cost':float(.5*np.sum(residual(p)**2)), 'backend':'torch LBFGS'}
    elif backend == "scipy":
        opt=least_squares(residual,np.zeros(net.n),jac='cs',bounds=(-1.5,1.5),
                          max_nfev=cfg['training']['max_nfev'],ftol=1e-9,xtol=1e-9,gtol=1e-9)
        p=opt.x
        info={'nfev':opt.nfev,'success':bool(opt.success),'cost':float(opt.cost),'backend':'scipy least_squares'}
    else: raise ValueError(backend)
    valpred=predictions(dev,conditions[val],net.law(p))
    # Extraction inputs are sampled ONLY from the learned forward trajectories on train.
    sampled=[]
    for c in conditions[train]:
        _,f=dev.simulate(c,'learned',net.law(p))
        sampled.append(features(cfg['case'],f[:,0,:],f[:,4,:]).reshape(-1,net.d))
    sample=np.concatenate(sampled)
    rng=np.random.default_rng(cfg['seed']+1)
    sample=sample[rng.choice(len(sample),min(len(sample),cfg['extraction']['samples']),replace=False)]
    return net,p,sample,{**info,'validation_normalized_rmse':float(np.sqrt(np.mean(((valpred-observed[val])/scale)**2)))}
