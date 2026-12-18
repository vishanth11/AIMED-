import argparse, copy
from pathlib import Path
import numpy as np
import sympy as sp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .config import load_config,save_json
from .verify import verify
from .data import generate
from .train import fit,predictions
from .physics import Device
from .extract import sparse_extract,isolated_pysr,evaluate,T,S
from .metrics import equation_metrics,prediction_metrics,truth_expression

def expression_law(expr):
    fn=sp.lambdify((T,S),expr,'numpy')
    return lambda theta,stress: np.broadcast_to(fn(theta,stress),theta.shape)

def run(cfg, root, use_pysr=False, backend="scipy"):
    root=Path(root); data=root/'data'; results=root/'results'; results.mkdir(parents=True,exist_ok=True)
    verify(cfg,results/'verification.json') # hard gate before writing data or training
    print('Forward verification passed.',flush=True)
    sizes=generate(cfg,data)
    print('Generated train/validation/test:',sizes,flush=True)
    dev=Device(cfg)
    # Evaluation fields are never supplied to fit/extraction.
    report={'case':cfg['case'],'split_sizes':sizes,'noise':[],'efficiency':[]}
    true=truth_expression(cfg)
    saved=None
    def experiment(noise,count,additional=False):
        d=np.load(data/f'obs_{noise:g}.npz')
        net,p,x,info=fit(cfg,d,count,backend)
        y=net.predict(x,p); expr,ex=sparse_extract(cfg,x,y)
        # Open clean benchmark ONLY after training and extraction.
        clean=np.load(data/'evaluation_only.npz')['clean']
        test=d['test']; co=d['conditions'][test]; scale=d['scale']
        z=predictions(dev,co,net.law(p))
        try: symbolic=prediction_metrics(predictions(dev,co,expression_law(expr)),clean[test],scale)
        except (ValueError,RuntimeError): symbolic={'invalid':True}
        baseline=prediction_metrics(predictions(dev,co,mode='baseline'),clean[test],scale)
        fullfields=np.load(data/'evaluation_only.npz')['fields'][test]
        from .laws import features
        evalx=features(cfg['case'],fullfields[:, :,0,:],fullfields[:,:,4,:]).reshape(-1,net.d)
        row={'noise':noise,'train_count':int(count),'training':info,'network_parameters':p,
             'extraction':ex,'equation':equation_metrics(cfg,expr,evalx),
             'network_prediction':prediction_metrics(z,clean[test],scale),
             'symbolic_prediction':symbolic,'baseline_prediction':baseline,
             'network_curve_relative_rmse':float(np.linalg.norm(net.predict(evalx,p)-evaluate(true,evalx))/np.linalg.norm(evaluate(true,evalx)))}
        if additional:
            if use_pysr:
                try:
                    ps, pi=isolated_pysr(cfg,x,y)
                    row['pysr']={**pi,'equation':equation_metrics(cfg,ps,evalx),
                                 'prediction':prediction_metrics(predictions(dev,co,expression_law(ps)),clean[test],scale)}
                except Exception as e: row['pysr']={'status':'failed','reason':repr(e)}
            else: row['pysr']={'status':'not run; enable --pysr'}
            # Deliberately misspecified model: omit stress, fit quadratic temperature
            # surrogate for affine case; non-affine cases use affine approximation.
            X=np.column_stack([np.ones(len(x)),x[:,0],x[:,0]**2])
            wrongcoef=np.linalg.lstsq(X,y,rcond=None)[0]
            wrong=sum(sp.Float(float(v),10)*e for v,e in zip(wrongcoef,[1,T,T*T]))
            wronglaw=expression_law(wrong)
            tr=d['train'][:count]
            try:
                row['wrong_equation']={'equation':equation_metrics(cfg,wrong,evalx),
                    'train_prediction':prediction_metrics(predictions(dev,d['conditions'][tr],wronglaw),clean[tr],scale),
                    'test_prediction':prediction_metrics(predictions(dev,co,wronglaw),clean[test],scale)}
            except ValueError as e: row['wrong_equation']={'error':str(e),'expression':str(wrong)}
        print(f'noise={noise:g}, n={count}, expression={expr}, test NRMSE={row["network_prediction"]["normalized_rmse"]:.5f}',flush=True)
        return row,(net,p,expr,evalx)
    for i,noise in enumerate(cfg['noise_levels']):
        row,details=experiment(noise,sizes[0],i==0)
        report['noise'].append(row)
        if i==0: saved=details
        save_json(results/'report.json',report)
    for n in sorted(set(min(n,sizes[0]) for n in cfg['train_sizes'])):
        row=report['noise'][0] if n==sizes[0] else experiment(cfg['noise_levels'][0],n)[0]
        report['efficiency'].append(row)
        save_json(results/'report.json',report)
    net,p,expr,evalx=saved
    t=np.linspace(evalx[:,0].min(),evalx[:,0].max(),200)
    fig,ax=plt.subplots(figsize=(7,4))
    stresses=np.quantile(evalx[:,1],[.1,.5,.9]) if net.d==2 else [0.]
    for i,s in enumerate(stresses):
        xx=np.column_stack([t,np.full_like(t,s)]) if net.d==2 else t[:,None]
        color=f'C{i}'
        ax.plot(t,evaluate(true,xx),color=color,label=f'True, stress={s:.3f}' if net.d==2 else 'True')
        ax.plot(t,evaluate(expr,xx),'--',color=color,label=f'Extracted, stress={s:.3f}' if net.d==2 else 'Extracted')
        ax.plot(t,net.predict(xx,p),':',color=color,label=f'NN, stress={s:.3f}' if net.d==2 else 'NN')
    ax.set(xlabel='Nondimensional temperature rise',ylabel='Coupling multiplier',title='True vs extracted coupling (fixed-stress slices)')
    ax.legend(fontsize=7,ncol=2); fig.tight_layout(); fig.savefig(results/'coupling_curve.png',dpi=160); plt.close(fig)
    for key,file,xkey,xlabel in [('noise','error_vs_noise.png','noise','Noise (% of train RMS)'),('efficiency','data_efficiency.png','train_count','Training operating conditions')]:
        rows=report[key]; x=[r[xkey]*(100 if key=='noise' else 1) for r in rows]
        fig,ax=plt.subplots(figsize=(7,4))
        for k,label in [('network_prediction','Neural test observation NRMSE'),('symbolic_prediction','Symbolic test observation NRMSE'),('baseline_prediction','Baseline test observation NRMSE')]:
            ax.plot(x,[r[k].get('normalized_rmse',np.nan) for r in rows],'o-',label=label)
        ax.plot(x,[r['equation']['curve_relative_rmse'] for r in rows],'s--',label='Symbolic law relative RMSE')
        ax.set(xlabel=xlabel,ylabel='Error (fraction)',title=file.replace('_',' ').replace('.png','').title())
        ax.set_yscale('log'); ax.legend(fontsize=8); ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(results/file,dpi=160); plt.close(fig)
    np.savez_compressed(results/'learned_model.npz',parameters=p,W=net.W,b=net.b)
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['verify','generate','train','extract','run'])
    p.add_argument('--config',default='configs/phase1.yaml'); p.add_argument('--root',default='.')
    p.add_argument('--pysr',action='store_true'); p.add_argument('--backend',choices=['scipy','torch'],default='scipy')
    p.add_argument('--noise',type=float,default=None); p.add_argument('--count',type=int,default=None)
    a=p.parse_args(); cfg=load_config(a.config); root=Path(a.root)
    if a.stage=='verify': print(verify(cfg,root/'results/verification.json'))
    elif a.stage=='generate':
        verify(cfg,root/'results/verification.json'); print(generate(cfg,root/'data'))
    elif a.stage=='train':
        verify(cfg,root/'results/verification.json')
        noise=cfg['noise_levels'][0] if a.noise is None else a.noise
        d=np.load(root/'data'/f'obs_{noise:g}.npz')
        net,p,x,info=fit(cfg,d,a.count,a.backend)
        (root/'results').mkdir(exist_ok=True)
        np.savez_compressed(root/'results'/'checkpoint.npz',parameters=p,W=net.W,b=net.b,x=x,y=net.predict(x,p))
        save_json(root/'results'/'training.json',info); print(info)
    elif a.stage=='extract':
        z=np.load(root/'results'/'checkpoint.npz')
        expr,info=sparse_extract(cfg,z['x'],z['y'])
        if a.pysr:
            try: _,info['pysr']=isolated_pysr(cfg,z['x'],z['y'])
            except Exception as e: info['pysr']={'status':'failed','reason':repr(e)}
        save_json(root/'results'/'extraction.json',info); print(info)
    else: run(cfg,root,a.pysr,a.backend)

if __name__=='__main__': main()
