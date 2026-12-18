import unittest,csv,tempfile,json
from pathlib import Path
import numpy as np,yaml
from phase2.model import *
from phase2.identifiability import structural,fim,stats
from phase2.constraints import ablation,dimensions
from phase2.design import choose_order
from phase2.regime import detect
from phase2.protocol import read_measurements,pack,fit_masked
from discovery.physics import Device
ROOT=Path(__file__).resolve().parents[1]
CFG=yaml.safe_load((ROOT/'configs/phase2.yaml').read_text())
class Phase2Tests(unittest.TestCase):
    def setUp(self):self.dev=Device2(CFG)
    def test_structural_exact_symmetry(self):
        a=structural();self.assertEqual(a['invariant'],'0');self.assertEqual(a['passive_rank'],2);self.assertEqual(a['active_rank'],3)
    def test_phase1_reduction(self):
        cfg=dict(CFG,case='stress_mobility',sensor_count=4);d=Device(cfg)
        co=conditions()[13];o,_,_=self.dev.simulate(co)
        expected,_=d.simulate(co[:4]);np.testing.assert_allclose(o[:,np.r_[0,1+d.sensors,self.dev.iU]],expected,atol=1e-12)
    def test_contact_robin_energy_and_entropy(self):
        d=self.dev;co=np.array([1.,.05,1.,1.,.8,.08,.2]);p=NOM.copy();p[2]=.4
        _,_,a=d.simulate(co,p,audit=True)
        self.assertLess(np.max(abs(a[:,:2])),1e-11);self.assertGreaterEqual(a[:,2].min(),0)
    def test_sensitivity(self):
        d=self.dev;co=conditions()[:2];J=sensitivity(d,co,NOM)
        for i in [0,1]:
            a=NOM.copy();b=NOM.copy();a[i]+=1e-5;b[i]-=1e-5
            fd=(d.batch(co,a)-d.batch(co,b))/2e-5
            np.testing.assert_allclose(J[...,i],fd,rtol=3e-6,atol=2e-8)
    def test_fim_sensor_psd(self):
        d=self.dev;co=conditions()[::6];y=d.batch(co);J=sensitivity(d,co,NOM);sd=.01*scale(y)
        F,_=fim(J,sd,d.channels('I'));G,_=fim(J,sd,d.channels('ITU',d.placement(3,'spread')))
        self.assertGreater(np.linalg.eigvalsh(G-F).min(),-1e-9);self.assertEqual(stats(G)['rank'],2)
    def test_carrier_mobility_symmetry(self):
        d=self.dev;co=conditions()[:2];p=NOM.copy();p[3:5]=[1.2,1/1.2]
        y=d.batch(co);z=d.batch(co,p);cols=d.channels('ITU',d.placement(3,'spread'))
        np.testing.assert_allclose(y[...,cols],z[...,cols],atol=1e-12)
        self.assertGreater(np.max(abs(y[...,d.iN]-z[...,d.iN])),.1)
    def test_intervention_separates_contact_and_stress(self):
        d=self.dev;co=np.array([[.4,t,1.,1.,0.,.04,.18] for t in [.02,.08,.14,.2]])
        active=np.r_[co,np.array([[.4,.1,1.,1.,z,.04,.18] for z in [-1.3,1.3]])]
        a=sensitivity(d,co,NOM,(1,2))[...,0,:].reshape(-1,2);b=sensitivity(d,active,NOM,(1,2))[...,0,:].reshape(-1,2)
        self.assertLess(np.linalg.cond(b),np.linalg.cond(a))
    def test_constraint_decoys(self):
        rows,rec=ablation(self.dev,CFG);self.assertTrue(rows[0]['accepted_full'])
        for r in rows[1:]:self.assertFalse(r['accepted_full']);self.assertLess(r['nrmse'],.01)
        self.assertTrue(rec['asymmetric_rejected'])
    def test_bayesian_matrix(self):
        d=self.dev;co=conditions()[::6];J=sensitivity(d,co,NOM,(0,1,5,6));A=J[...,0,:].reshape(-1,4)
        C=np.linalg.inv(A.T@A+np.eye(4));self.assertGreater(np.min(np.linalg.eigvalsh(C)),0)
        naive=np.linalg.inv(A[:,:2].T@A[:,:2]+np.eye(2))
        self.assertGreaterEqual(np.min(np.linalg.eigvalsh(C[:2,:2]-naive)),-1e-10)
    def test_oed_greedy(self):
        B=np.array([[[100,0],[0,1]],[[1,0],[0,100]],[[2,0],[0,2]]])
        order=choose_order(B,'D-optimal',57);self.assertEqual(set(order[:2]),{0,1})
    def test_change_detector(self):
        a,s=detect(np.r_[np.zeros(10),np.full(5,4.)],h=5);self.assertEqual(a,11)
        self.assertIsNone(detect(np.zeros(20),h=5)[0])
    def test_protocol_ingest(self):
        rows=read_measurements(ROOT/'protocol/measurements_template.csv')
        p=pack(rows,json.loads((ROOT/'protocol/sensor_registry.json').read_text()),self.dev)
        self.assertEqual(p['train'][3].sum(),3);self.assertEqual(p['test'][3].sum(),1)
        self.assertEqual(p['train'][0].shape,(1,7))
        broken=[dict(r) for r in rows];broken[0]['sd']=-1
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bad.csv'
            with path.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=broken[0].keys());w.writeheader();w.writerows(broken)
            with self.assertRaises(ValueError):read_measurements(path)
    def test_masked_fit(self):
        d=self.dev;co=conditions()[::6];y=d.batch(co);mask=np.zeros_like(y,dtype=bool)
        mask[...,d.channels('ITU',d.placement(3,'spread'))]=True
        p,info=fit_masked(d,(co,y,np.broadcast_to(.01*scale(y),y.shape),mask),(0,1),np.r_[-.3,.2,NOM[2:]])
        np.testing.assert_allclose(p[:2],NOM[:2],atol=1e-7)
if __name__=='__main__':unittest.main()
