import numpy as np
import sympy as sp
from .extract import T,S,evaluate

def truth_expression(cfg):
    m=cfg['material']; case=cfg['case']
    if case=='stress_mobility': return 1+m['beta']*T+m['eta']*S
    if case=='temperature_mobility': return (1+T)**(-m['gamma'])
    if case=='thermal_conductivity': return 1/(1+m['c']*T)
    return sp.Piecewise((1+m['beta']*T,T<.15),(1+.15*m['beta']-1.2*(T-.15),True))

def equation_metrics(cfg,expr,x):
    true=truth_expression(cfg)
    case=cfg['case']
    result={'true_expression':str(true),'expression':str(expr),
            'curve_relative_rmse':float(np.linalg.norm(evaluate(expr,x)-evaluate(true,x))/np.linalg.norm(evaluate(true,x)))}
    # Polynomial support is canonical for affine stress law; precision and recall
    # use absolute coefficient cutoff fixed before running. Other families have
    # separate canonical parameterization, rather than comparing raw strings.
    if case=='stress_mobility':
        # Separate rational-in-theta contributions so an expression containing
        # both correct and spurious terms receives partial support credit.
        try: decomposed=sp.expand(sp.apart(expr,T))
        except (sp.PolynomialError,NotImplementedError): decomposed=sp.expand(expr)
        def support(z):
            out={}
            for term in sp.Add.make_args(z):
                coeff,monomial=term.as_coeff_Mul()
                out[monomial]=out.get(monomial,0.)+float(coeff)
            return {k:v for k,v in out.items() if abs(v)>1e-3}
        pred=support(decomposed); actual=support(true); hit=set(pred)&set(actual)
        result.update(precision=len(hit)/max(1,len(pred)),recall=len(hit)/len(actual),
                      exact_support=set(pred)==set(actual),
                      recovered_support=sorted(map(str,pred)),
                      coefficient_relative_errors={str(k):abs(pred.get(k,0)-v)/abs(v) for k,v in actual.items()})
    elif case=='temperature_mobility':
        # Match only A*(1+theta)^p; expand nothing.
        A,p=sp.Wild('A',exclude=[T,S]),sp.Wild('p',exclude=[T,S])
        match=expr.match(A*(1+T)**p)
        ok=bool(match and p in match and float(match[p])<0)
        result.update(precision=float(ok),recall=float(ok),coefficient_relative_errors=(
            {'amplitude':abs(float(match[A])-1),'gamma':abs(float(match[p])+cfg['material']['gamma'])/cfg['material']['gamma']} if ok else None))
    elif case=='thermal_conductivity':
        try:
            inv=sp.Poly(sp.cancel(1/expr),T)
            ok=inv.degree()==1
            intercept=float(inv.nth(0)); slope=float(inv.nth(1))
            result.update(precision=float(ok),recall=float(ok),coefficient_relative_errors=(
                {'amplitude':abs(1/intercept-1),'c':abs(slope/intercept-cfg['material']['c'])/cfg['material']['c']} if ok else None))
        except (sp.PolynomialError,ZeroDivisionError): result.update(precision=0.,recall=0.,coefficient_relative_errors=None)
    else: result.update(precision=None,recall=None,coefficient_relative_errors=None)
    return result

def prediction_metrics(pred,true,scale):
    e=(pred-true)/scale
    n=e.shape[-1]
    return {'normalized_rmse':float(np.sqrt(np.mean(e**2))),
            'current_nrmse':float(np.sqrt(np.mean(e[...,0]**2))),
            'temperature_nrmse':float(np.sqrt(np.mean(e[...,1:n-1]**2))),
            'displacement_nrmse':float(np.sqrt(np.mean(e[...,-1]**2)))}
