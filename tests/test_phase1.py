import unittest
import tempfile
from pathlib import Path
import numpy as np
from discovery.config import load_config
from discovery.physics import Grid,Device,Elasticity
from discovery.verify import verify
from discovery.data import generate
from discovery.laws import true_multiplier,CouplingNet
from discovery.extract import sparse_extract,evaluate
from discovery.metrics import equation_metrics,truth_expression

CFG=load_config(Path(__file__).resolve().parents[1]/'configs/phase1.yaml')
class Phase1Tests(unittest.TestCase):
    def test_manufactured_and_refinement(self):
        self.assertTrue(verify(CFG)['passed'])
    def test_energy_balance_variable_coefficient(self):
        g=Grid(7); a=1+g.x.ravel()+.1*g.y.ravel()
        phi,I,Q=g.electrical(a,1.2,.8)
        self.assertAlmostEqual(1.2*I,np.sum(Q)*g.h**2,places=11)
        self.assertGreater(I,0)
        self.assertGreaterEqual(Q.min(),0)
    def test_heat_step_residual(self):
        g=Grid(6); theta=np.linspace(0,.2,g.N); k=1+theta; Q=np.ones(g.N)
        z=g.thermal(theta,k,Q,.1,.03)
        A,b,_=g.operator(k,{'bottom':.1})
        r=(z-theta)*g.h**2/.03+A@z-b-Q*g.h**2
        self.assertLess(np.linalg.norm(r),1e-12)
    def test_elastic_equilibrium(self):
        g=Grid(5); el=Elasticity(g,CFG['material']); t=.2+g.y.ravel()
        u,s=el.solve(t); f=np.zeros(el.nd)
        np.add.at(f,el.ed.ravel(),(t[:,None]*el.fe).ravel())
        self.assertLess(np.linalg.norm(el.K@u[el.free]-f[el.free]),1e-11)
        self.assertNotEqual(np.mean(u[el.top]),0)
    def test_full_vs_baseline_and_all_laws(self):
        for case in ('stress_mobility','temperature_mobility','thermal_conductivity','switching'):
            cfg=dict(CFG,case=case); dev=Device(cfg)
            cond=[1.,.1,1.,1.]
            base,_=dev.simulate(cond,'baseline')
            const,_=dev.simulate(cond,'learned',lambda t,s: np.ones_like(t))
            full,_=dev.simulate(cond,'full')
            np.testing.assert_allclose(base,const)
            self.assertGreater(np.linalg.norm(base-full),1e-6)
    def test_complex_step_gradient(self):
        dev=Device(CFG); net=CouplingNet(CFG['case'],4,57)
        p=np.zeros(net.n); direction=np.arange(1,net.n+1)/net.n
        condition=[1.,.1,1.,.55]
        def f(p): return dev.simulate(condition,'learned',net.law(p))[0]
        cs=f(p+1j*1e-25*direction).imag/1e-25
        fd=(f(p+1e-5*direction)-f(p-1e-5*direction))/2e-5
        np.testing.assert_allclose(cs,fd,rtol=2e-6,atol=2e-7)
    def test_split_and_noise(self):
        with tempfile.TemporaryDirectory() as td:
            generate(CFG,td)
            with np.load(Path(td)/'obs_0.001.npz') as d, np.load(Path(td)/'evaluation_only.npz') as q:
                self.assertNotIn('fields',d.files); self.assertNotIn('clean',d.files)
                all_ids=np.concatenate([d[k] for k in ('train','val','test')])
                self.assertEqual(len(set(all_ids)),len(d['conditions']))
                self.assertEqual(len(all_ids),len(d['conditions']))
                standardized=(d['observed']-q['clean'])/d['scale']
                self.assertTrue(.00085<stddev(standardized)<.00115)
                self.assertTrue(np.all(d['conditions'][d['test'],0]==max(CFG['conditions']['bias'])))
    def test_sparse_exact_affine(self):
        rng=np.random.default_rng(4); x=rng.uniform(-.3,.3,(300,2))
        y=evaluate(truth_expression(CFG),x)
        expr,_=sparse_extract(CFG,x,y)
        metrics=equation_metrics(CFG,expr,x)
        self.assertEqual(metrics['precision'],1)
        self.assertEqual(metrics['recall'],1)
        self.assertLess(metrics['curve_relative_rmse'],1e-8)
    def test_torch_equivalence_if_installed(self):
        try: import torch
        except ImportError: self.skipTest('Optional PyTorch is not installed')
        net=CouplingNet(CFG['case'],4,57); model=net.torch_module()
        x=np.array([[.1,.05],[.2,-.1]]); p=np.arange(net.n)*.01
        with torch.no_grad(): model.p.copy_(torch.tensor(p))
        np.testing.assert_allclose(model(torch.tensor(x)).detach().numpy(),net.predict(x,p))
def stddev(x): return np.std(x)
if __name__=='__main__': unittest.main()
