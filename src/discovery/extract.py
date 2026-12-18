"""Algebraic rather than dynamical SINDy: regress learned scalar multiplier."""
import itertools
import numpy as np
import sympy as sp

T,S=sp.symbols('theta sigma')
def basis(case):
    # Candidate dictionary selected before seeing learned values; no ground truth coefficients.
    if case=='stress_mobility':
        return [sp.Integer(1),T,S,T*T,T*S,S*S,T**3,S**3,1/(1+T),T/(1+T)]
    return [sp.Integer(1),T,T*T,T**3,*[(1+T)**sp.Rational(p,2) for p in (-6,-5,-4,-3,-2,-1,1,3,4)]]

def evaluate(expr,x):
    fn=sp.lambdify((T,S),expr,'numpy')
    y=fn(x[:,0],x[:,1] if x.shape[1]>1 else np.zeros(len(x)))
    return np.broadcast_to(y,(len(x),)).astype(float)

def stlsq_fallback(A,y,threshold):
    p=np.linalg.lstsq(A,y,rcond=1e-10)[0]
    for _ in range(30):
        keep=np.abs(p)>=threshold
        if not keep.any(): keep[np.argmax(np.abs(p))]=True
        q=np.zeros_like(p); q[keep]=np.linalg.lstsq(A[:,keep],y,rcond=1e-10)[0]
        if np.array_equal(q,p): break
        p=q
    return p

def sparse_extract(cfg,x,y):
    terms=basis(cfg['case'])
    # Drop algebraically redundant dictionary columns (e.g. theta/(1+theta)).
    keep=[]; cols=[]
    for e in terms:
        v=evaluate(e,x)
        B=np.column_stack(cols+[v])
        if np.linalg.matrix_rank(B,tol=1e-9)>len(cols):
            keep.append(e); cols.append(v)
    A=np.column_stack(cols)
    threshold=cfg['extraction']['threshold']
    try:
        import pysindy as ps
    except ImportError:
        ps=None
    if ps is not None:
        # STLSQ is PySINDy's sparse optimizer; we supply explicit library matrix
        # because target is static constitutive law, not a time derivative.
        model=ps.STLSQ(threshold=threshold,alpha=1e-8,max_iter=30,normalize_columns=False)
        model.fit(A,y[:,None]); p=model.coef_.ravel(); engine='PySINDy.STLSQ'
    else:
        p=stlsq_fallback(A,y,threshold); engine='NumPy STLSQ fallback'
    # A sparse model selection pass guards against correlated-column STLSQ instability.
    # Deterministic held-out sampled inputs (not independent operating conditions).
    rng=np.random.default_rng(cfg['seed']+42); idx=rng.permutation(len(y))
    tr,va=idx[:int(.75*len(idx))],idx[int(.75*len(idx)):]
    candidates=[]
    sup=tuple(np.flatnonzero(p))
    if sup: candidates.append(sup)
    for k in range(1,min(3,len(keep))+1): candidates.extend(itertools.combinations(range(len(keep)),k))
    best=None
    for ids in candidates:
        ids=list(ids)
        q=np.linalg.lstsq(A[tr][:,ids],y[tr],rcond=1e-9)[0]
        # Fixed complexity cost; target multiplier is O(1). Not tuned on test.
        score=np.mean((A[va][:,ids]@q-y[va])**2)+2e-7*len(ids)
        if best is None or score<best[0]: best=(score,ids)
    ids=best[1]; q=np.linalg.lstsq(A[:,ids],y,rcond=1e-9)[0]
    expr=sp.simplify(sum(sp.Float(float(v),10)*keep[i] for i,v in zip(ids,q)))
    if cfg['case']=='thermal_conductivity':
        # Implicit/rational library: y*(1+c*theta) = a. Sparse rational
        # alternative inferred from data; compare on the same held-out samples.
        M=np.column_stack([np.ones(len(y)),-x[:,0]*y])
        z=np.linalg.lstsq(M[tr],y[tr],rcond=None)[0]
        rat=sp.Float(float(z[0]),10)/(1+sp.Float(float(z[1]),10)*T)
        score=np.mean((evaluate(rat,x[va])-y[va])**2)+4e-7
        if score<best[0]:
            z=np.linalg.lstsq(M,y,rcond=None)[0]; expr=sp.Float(float(z[0]),10)/(1+sp.Float(float(z[1]),10)*T)
    raw=sp.simplify(sum(sp.Float(float(v),10)*e for v,e in zip(p,keep)))
    return expr,{'engine':engine,'raw_stlsq':str(raw),'selected_expression':str(expr),
                 'surrogate_rmse':float(np.sqrt(np.mean((evaluate(expr,x)-y)**2)))}

def pysr_extract(cfg,x,y):
    from pysr import PySRRegressor
    sr=PySRRegressor(niterations=cfg['extraction']['pysr_iterations'],
                     binary_operators=['+','-','*','/','^'],unary_operators=[],
                     constraints={'^':(-1,1),'/':(-1,5)},maxsize=13,
                     random_state=cfg['seed'],deterministic=True,parallelism='serial',
                     model_selection='best',verbosity=0)
    sr.fit(x,y,variable_names=['theta','sigma'][:x.shape[1]])
    expr=sp.simplify(sr.sympy())
    # PySR may introduce different assumptions on symbols.
    expr=expr.xreplace({s: T if str(s)=='theta' else S for s in expr.free_symbols})
    return expr,{'expression':str(expr),'surrogate_rmse':float(np.sqrt(np.mean((evaluate(expr,x)-y)**2)))}


def isolated_pysr(cfg,x,y):
    """Allow Julia setup/search to fail without blocking the verified pipeline."""
    import subprocess, tempfile, sys, json, os
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        np.savez(path/'input.npz',x=x,y=y)
        # Resolve PYTHONPATH because caller may run from source checkout.
        env=os.environ.copy()
        env['PYTHONPATH']=os.pathsep.join([str(Path(__file__).resolve().parents[1]),env.get('PYTHONPATH','')])
        try:
            r=subprocess.run([sys.executable,'-m','discovery.pysr_worker',json.dumps(cfg),
                              str(path/'input.npz'),str(path/'output.json')],
                              cwd=tmp,env=env,capture_output=True,text=True,
                              timeout=cfg['extraction'].get('pysr_timeout_seconds',180))
        except subprocess.TimeoutExpired as e:
            raise RuntimeError('PySR/Julia initialization or search timed out') from e
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout)[-2500:])
        info=json.loads((path/'output.json').read_text())
        return sp.sympify(info['expression'],locals={'theta':T,'sigma':S}),info
