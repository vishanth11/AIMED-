import numpy as np
from scipy.stats import norm
from scipy.linalg import cho_factor,cho_solve
from .model import *
from discovery.extract import sparse_extract,isolated_pysr,evaluate,T,S
import sympy as sp
from scipy.stats import spearmanr

def bayes_linearized(dev,cfg,co,y,J,sc):
    """Bayesian symbolic coefficient regression in local PDE tangent model.
    Joint Gaussian prior on beta/eta and experimental nuisance variables.
    Center at preregistered Phase1 fit (not unknown Phase2 real-device truth).
    Coverage uses independently generated nonlinear simulator draws, not
    linearized synthetic observations. Hyperparameters are fixed."""
    rng=np.random.default_rng(cfg['seed']+5);cols=dev.channels('ITU',dev.placement(3,'spread'))
    noise=.01; sd=noise*sc; ids=(0,1,5,6,7)
    center=NOM.copy();center[:2]=[-.4,.3];center[7]=.045
    mu=dev.batch(co,center); jac=sensitivity(dev,co,center,ids)
    A=(jac[...,cols,:]/sd[cols,None]).reshape(-1,len(ids))
    prior=np.array([.35,.35,*cfg['nuisance_sd']])
    C=np.linalg.inv(A.T@A+np.diag(1/prior**2)); K=C@A.T
    # Comparison ignores geometry/BC uncertainty.
    A0=A[:,:2];C0=np.linalg.inv(A0.T@A0+np.diag(1/prior[:2]**2));K0=C0@A0.T
    probs=[.5,.8,.9,.95]; truth=NOM.copy();truth[7]=center[7]
    truths=[];means=[];means0=[]; curve_means=[]; curve_truths=[]
    x=np.array([[t,s] for t in np.linspace(-.1,.45,12) for s in [-.15,0,.15]])
    for _ in range(cfg['replicates']):
        z=truth.copy();z[:2]+=rng.normal(size=2)*.025
        z[5:8]+=rng.normal(size=3)*prior[2:]
        while np.min(co[:,5])+z[7]<0: z[7]=truth[7]+rng.normal()*prior[-1]
        obs=dev.batch(co,z)+sd*rng.normal(size=mu.shape)
        r=((obs-mu)[...,cols]/sd[cols]).ravel()
        m=center[list(ids)]+K@r; m0=center[:2]+K0@r
        truths.append(z[:2]);means.append(m[:2]);means0.append(m0)
        curve_means.append(1+x@m[:2]);curve_truths.append(1+x@z[:2])
    truths=np.array(truths);means=np.array(means);means0=np.array(means0)
    err=abs(means-truths);err0=abs(means0-truths)
    sd_p=np.sqrt(np.diag(C)[:2]); sd0=np.sqrt(np.diag(C0))
    sd_curve=np.sqrt(np.einsum('ij,jk,ik->i',x,C[:2,:2],x))
    ce=abs(np.array(curve_means)-np.array(curve_truths))
    coverage=[]
    for p in probs:
        z=norm.ppf((1+p)/2)
        phat=np.mean(err<=z*sd_p,axis=0);n=len(truths);q=1.959963984540054
        center_w=(phat+q*q/(2*n))/(1+q*q/n)
        half=q*np.sqrt(phat*(1-phat)/n+q*q/(4*n*n))/(1+q*q/n)
        coverage.append(dict(nominal=p,coefficients=phat,wilson95=np.stack([center_w-half,center_w+half],axis=-1),
                             naive_coefficients=np.mean(err0<=z*sd0,axis=0),
                             curve_pointwise=float(np.mean(ce<=z*sd_curve)),
                             n_independent_datasets=len(truths)))
    return dict(prior_center=center[list(ids)],prior_sd=prior,posterior_cov=C,coefficient_sd=sd_p,
                naive_coefficient_sd=sd0,coverage=coverage,empirical_rmse=np.sqrt(np.mean(err**2,axis=0)),
                sample_curve_x=x,sample_curve_mean=curve_means[0],sample_curve_true=curve_truths[0],
                sample_curve_sd=sd_curve,conditional_approximation='Gaussian posterior of linearized likelihood, known affine support; not exact nonlinear BNN posterior')

def ensemble(dev,cfg,co,y,sc,profiles,run_pysr=False):
    rng=np.random.default_rng(cfg['seed']+6); sd=.01*sc;cols=dev.channels('ITU',dev.placement(3,'spread'))
    observed=y+sd*np.random.default_rng(cfg['seed']+2).normal(size=y.shape)
    c1=dict(cfg,case='stress_mobility',extraction={'threshold':.018,'samples':240,'pysr_iterations':cfg['pysr_iterations'],'pysr_timeout_seconds':cfg['pysr_timeout_seconds']})
    xx=np.array([[t,s] for t in np.linspace(-.1,.45,18) for s in [-.15,0,.15]])
    curves=[];coeffs=[];exprs=[]; eval_neural=[];primary=None
    for k in range(cfg['ensemble_members']):
        idx=np.arange(len(co)) if k==0 else rng.choice(len(co),len(co),replace=True)
        base=NOM.copy()
        # model-side nuisance uncertainty; physical parameters sampled
        # at declared prior, not fitted to held-out data.
        if k>0:
            base[5]=rng.normal(0,.006);base[6]=rng.normal(1,.01)
            # nominal Dirichlet boundary: nonnegative small unknown contact resistance
            base[7]=abs(rng.normal(0,.006))
        net,p,info=fit_neural(dev,co[idx],observed[idx],cols,sc,cfg['seed']+k,base)
        sample,labels=learned_samples(dev,co[idx],net,p,base,seed=cfg['seed']+k)
        expr,ex=sparse_extract(c1,sample,labels)
        curves.append(net.predict(xx,p));coeffs.append(np.linalg.lstsq(np.c_[np.ones(len(xx)),xx],curves[-1],rcond=None)[0])
        exprs.append(dict(expression=str(expr),training=info,engine=ex['engine']))
        if k==0:
            primary={'network_curve':curves[-1],'sparse_curve':evaluate(expr,xx),'sparse_expression':str(expr),
                     'sparse_surrogate_rmse':ex['surrogate_rmse']}
            hold=conditions()[[1,4,7,10,13,16]]
            clean=dev.batch(hold)
            def pred_rmse(law):
                return float(np.sqrt(np.mean(((dev.batch(hold,NOM,law)[...,cols]-clean[...,cols])/sc[cols])**2)))
            def symbolic_law(expr):
                fn=sp.lambdify((T,S),expr,'numpy')
                return lambda t,s:np.broadcast_to(fn(t,s),t.shape)
            primary['neural_test_nrmse']=pred_rmse(net.law(p))
            primary['sparse_test_nrmse']=pred_rmse(symbolic_law(expr))
            if run_pysr:
                try:
                    ps,pi=isolated_pysr(c1,sample,labels)
                    primary.update(pysr_expression=str(ps),pysr_curve=evaluate(ps,xx),pysr_status='success',pysr_test_nrmse=pred_rmse(symbolic_law(ps)))
                except Exception as e: primary.update(pysr_status='failed',pysr_error=repr(e))
            else:primary['pysr_status']='not requested'
    curves=np.array(curves);coeffs=np.array(coeffs)
    spread=float(np.mean(np.std(curves,axis=0,ddof=1)))
    widths=[r['width']/abs(NOM[['beta','eta'].index(r['parameter'])]) for r in profiles if r['kind']=='ITU' and r['width'] is not None]
    censored=any(r['width'] is None for r in profiles if r['kind']=='ITU')
    width=max(widths,default=0.)
    disagreement=float(np.sqrt(np.mean((primary['network_curve']-primary['sparse_curve'])**2)))
    if primary['pysr_status']=='success':
        disagreement=max(disagreement,float(np.sqrt(np.mean((primary['network_curve']-primary['pysr_curve'])**2))))
    # heuristic [0,1], larger means more warning. Censored interval -> maximum profile warning.
    score=1-np.exp(-(spread/.02+(5 if censored else width/.2)+disagreement/.02))
    return dict(x=xx,curve_mean=curves.mean(axis=0),curve_sd=curves.std(axis=0,ddof=1),
                coefficient_mean=coeffs.mean(axis=0),coefficient_sd=coeffs.std(axis=0,ddof=1),
                member_expressions=exprs,primary=primary,mean_spread=spread,relative_profile_width=width,
                profile_censored=censored,method_disagreement=disagreement,warning_score=float(score),
                warning_score_definition='1-exp[-(mean ensemble SD/.02 + max relative profile width/.2 + method RMSE/.02)]; censored profile substitutes 5; heuristic, not a probability.')
