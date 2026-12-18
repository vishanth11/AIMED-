from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def plots(r,root):
    root=Path(root)
    def save(fig,name):
        fig.tight_layout();fig.savefig(root/(name+'.png'),dpi=160);plt.close(fig)
    if 'identifiability' in r:
        rows=r['identifiability']['map']
        labels=list(dict.fromkeys(f"{x['kind']} | {x['sensors']} | {x['placement']}" for x in rows))
        noise=sorted(set(x['noise'] for x in rows))
        a=np.full((len(labels),len(noise)),np.nan)
        for x in rows:
            a[labels.index(f"{x['kind']} | {x['sensors']} | {x['placement']}"),noise.index(x['noise'])]=np.log10(x['max_relative_se']) if x['max_relative_se'] else np.nan
        fig,ax=plt.subplots(figsize=(7,9));im=ax.imshow(a,aspect='auto',cmap='viridis')
        ax.set_yticks(range(len(labels)),labels);ax.set_xticks(range(len(noise)),[f'{n*100:g}%' for n in noise]);ax.set_xlabel('Gaussian noise');ax.set_title('Identifiability: log10(max relative standard error)')
        fig.colorbar(im,ax=ax,label='lower is better');save(fig,'identifiability_map')
        act=r['identifiability']['actual'];fig,ax=plt.subplots(figsize=(7,4))
        for kind,pl in sorted(set((v['kind'],v['placement']) for v in act)):
            q=[v for v in act if v['kind']==kind and v['placement']==pl]
            ax.plot([v['noise']*100 for v in q],[100*np.median(v['actual_errors']) for v in q],'o-',label=f'{kind} {pl} actual')
            ax.plot([v['noise']*100 for v in q],[100*np.median(v['predicted_errors']) for v in q],'--',label=f'{kind} {pl} local')
        ax.set(xlabel='Noise (%)',ylabel='Maximum coefficient error (%)',yscale='log',title='Recovery versus noise: nonlinear vs tangent prediction');ax.legend(fontsize=7,ncol=2);save(fig,'recovery_vs_noise')
    if 'profiles' in r:
        fig,axs=plt.subplots(1,2,figsize=(9,3.8))
        for ax,param in zip(axs,['beta','eta']):
            for q in r['profiles']:
                if q['parameter']==param:ax.plot(q['x'],q['delta_chi2'],'o-',label=q['kind'])
            ax.axhline(3.841459,color='k',ls='--',label='95% cutoff');ax.set(xlabel=param,ylabel='Profile Δχ²');ax.legend()
        save(fig,'profile_likelihoods')
    if 'hidden' in r:
        q=r['hidden']['models'];fig,ax=plt.subplots(figsize=(7,4))
        ax.bar([x['mode'].replace('_','\n') for x in q],[x['expression_ops'] for x in q]);ax.set(ylabel='SymPy operation count',title='Extracted equation complexity under partial observation')
        save(fig,'hidden_fields')
    if 'confounding' in r:
        q=r['confounding'];fig,ax=plt.subplots(figsize=(7,4))
        labels=[x['model'] for x in q if x['design']=='passive'];pos=np.arange(len(labels))
        for i,design in enumerate(['passive','intervention']):
            ax.bar(pos+(i-.5)*.35,[100*x['heldout_nrmse'] for x in q if x['design']==design],.35,label=design)
        ax.set_xticks(pos,labels);ax.set(ylabel='Held-out intervention NRMSE (%)',title='Disambiguation using interventions');ax.legend();save(fig,'confounding')
    if 'constraints' in r:
        q=r['constraints']['ablation']; keys=list(q[0]['accepted_without'])
        arr=np.array([[x['accepted_full']]+[x['accepted_without'][k] for k in keys] for x in q])
        fig,ax=plt.subplots(figsize=(9,4));ax.imshow(arr,cmap='RdYlGn',vmin=0,vmax=1,aspect='auto')
        ax.set_yticks(range(len(q)),[x['name'] for x in q]);ax.set_xticks(range(len(keys)+1),['All']+['Without\n'+k.replace('_',' ') for k in keys],rotation=15)
        for i in range(len(q)):
            for j in range(len(keys)+1):ax.text(j,i,'Pass' if arr[i,j] else 'Reject',ha='center',va='center',fontsize=8)
        ax.set_title('Hard constraint ablation');save(fig,'constraint_ablation')
    if 'bayes' in r:
        q=r['bayes']['coverage'];fig,ax=plt.subplots(figsize=(5,5));n=[x['nominal'] for x in q]
        ax.plot([0,1],[0,1],'k--',label='ideal')
        for i,label in enumerate(['beta','eta']):
            ax.plot(n,[x['coefficients'][i] for x in q],'o-',label=f'{label}, nuisance aware')
            ax.plot(n,[x['naive_coefficients'][i] for x in q],'--',label=f'{label}, naive')
        ax.plot(n,[x['curve_pointwise'] for x in q],'s-',label='pointwise coupling')
        ax.set(xlim=(0,1),ylim=(0,1.03),xlabel='Nominal credible coverage',ylabel='Empirical repeated coverage');ax.legend(fontsize=8);save(fig,'calibration')
    if 'ensemble' in r:
        q=r['ensemble'];x=np.array(q['x']);m=np.array(q['curve_mean']);s=np.array(q['curve_sd']);fig,ax=plt.subplots(figsize=(7,4))
        for stress in np.unique(x[:,1]):
            mask=x[:,1]==stress; t=x[mask,0];ax.plot(t,m[mask],label=f'sigma={stress:g}');ax.fill_between(t,m[mask]-2*s[mask],m[mask]+2*s[mask],alpha=.18)
            ax.plot(t,1-.45*t+.35*stress,'k--',lw=.9)
        ax.set(xlabel='theta',ylabel='Mobility multiplier',title='Neural ensemble mean ± 2 SD (not credible interval)');ax.legend();save(fig,'ensemble_spread')
    if 'oed' in r:
        fig,ax=plt.subplots(figsize=(7,4))
        for q in r['oed']:
            ax.plot(q['sizes'],100*np.array(q['actual_median']),'o-',label=q['method']+' actual')
            ax.plot(q['sizes'],100*np.array(q['local_median']),'--',label=q['method']+' local')
        ax.axhline(5,color='k',ls=':',label='5% target');ax.set(xlabel='Operating conditions acquired',ylabel='Median max coefficient error (%)',yscale='log');ax.legend(fontsize=7,ncol=2);save(fig,'active_learning_efficiency')
    if 'regime' in r:
        q=r['regime'];fig,axs=plt.subplots(1,2,figsize=(9,3.5))
        if q['example']:
            v=q['example'];axs[0].plot(v['cusum']);axs[0].axhline(q['threshold'],color='r',ls='--');axs[0].axvline(v['change'],color='k',ls=':');axs[0].axvline(v['alarm'],color='orange',ls='--')
        axs[0].set(xlabel='Experiment index',ylabel='CUSUM',title='Aging change alarm')
        if q['delays']:axs[1].hist(q['delays'],bins=np.arange(max(q['delays'])+2)-.5,rwidth=.8)
        axs[1].set(xlabel='Detection delay (conditions)',ylabel='Count',title='Delay among detected sequences');save(fig,'regime_change_delay')
        if 'severity_sweep' in q:
            fig,ax=plt.subplots(figsize=(7,4));z=q['severity_sweep'];x=[v['fraction'] for v in z]
            ax.plot(x,[np.nan if v['median_delay'] is None else v['median_delay'] for v in z],'o-',label='Median detected delay')
            ax.set(xlabel='Fraction of planted aging shift',ylabel='Delay (conditions)')
            ax2=ax.twinx();ax2.plot(x,[v['detected']/v['replicates'] for v in z],'s--',color='tab:orange',label='Detected fraction');ax2.set(ylabel='Detected fraction',ylim=(0,1.05))
            ax.legend(loc='upper right');ax2.legend(loc='center right');save(fig,'regime_severity_sweep')
    if 'phase1_comparison' in r and 'rows' in r['phase1_comparison']:
        q=r['phase1_comparison']['rows'];fig,ax=plt.subplots(figsize=(6,4))
        a=sorted([x for x in q if x['noise']==.001],key=lambda x:x['train_count'])
        ax.plot([x['train_count'] for x in a],[100*x['phase1_curve_rmse'] for x in a],'o-',label='Phase 1 closure RMSE')
        ax.plot([x['train_count'] for x in a],[100*x['max_relative_se'] for x in a],'s--',label='FIM coefficient SE (different metric)')
        ax.set(xlabel='Training conditions',ylabel='Percent',yscale='log',title='Phase 1 data efficiency / local FIM');ax.legend(fontsize=8);save(fig,'recovery_vs_data_size')
