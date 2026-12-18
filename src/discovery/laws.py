import numpy as np

def true_multiplier(case, theta, stress, m):
    if case == 'temperature_mobility':
        return (1+theta)**(-m['gamma'])
    if case == 'stress_mobility':
        return 1 + m['beta']*theta + m['eta']*stress
    if case == 'thermal_conductivity':
        return 1/(1+m['c']*theta)
    if case == 'switching':
        return np.where(theta.real < 0.15, 1+m['beta']*theta,
                        1+0.15*m['beta']-1.2*(theta-0.15)) 
    raise ValueError(case)

def features(case, theta, stress):
    return np.stack([theta, stress],axis=-1) if case=='stress_mobility' else theta[...,None]

class CouplingNet:
    """One hidden tanh layer with fixed random input weights and trainable output
    weights and affine skip. Variable-projection-style small neural surrogate."""
    def __init__(self, case, hidden, seed):
        self.case=case
        self.d=2 if case=='stress_mobility' else 1
        rng=np.random.default_rng(seed)
        self.W=rng.normal(0, 2, (self.d, hidden))
        self.b=rng.uniform(-0.8,0.8,hidden)
        self.n=1+self.d+hidden
    def design(self, x):
        return np.concatenate([np.ones(x.shape[:-1]+(1,)), x,
                               np.tanh(x@self.W+self.b)-np.tanh(self.b)],axis=-1)
    def predict(self,x,p):
        return 1+self.design(x)@p
    def law(self,p):
        return lambda theta,stress: self.predict(features(self.case,theta,stress),p)
    def torch_module(self):
        """Equivalent PyTorch module for extensions; core inverse uses exact
        complex-step derivatives of the sparse solver, not a Torch approximation."""
        import torch
        from torch import nn
        net=self
        class Module(nn.Module):
            def __init__(self):
                super().__init__()
                self.register_buffer('W',torch.tensor(net.W,dtype=torch.float64))
                self.register_buffer('b',torch.tensor(net.b,dtype=torch.float64))
                self.p=nn.Parameter(torch.zeros(net.n,dtype=torch.float64))
            def forward(self,x):
                z=torch.cat((torch.ones_like(x[...,:1]),x,torch.tanh(x@self.W+self.b)-torch.tanh(self.b)),dim=-1)
                return 1+z@self.p
        return Module()
