#!/usr/bin/env python3
"""Independent audit reimplementation for SiC switching-loss master thesis.
Uses actual uploaded 45-device raw/modeling CSVs. Does not reconstruct missing original Python source.
Outputs grouped held-out regression, CP (correct k-th order statistic),
and exact backwards replication of original HTML's NumPy-higher convention.
"""
import argparse, hashlib, json, platform, warnings, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupShuffleSplit, LeaveOneGroupOut, train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from xgboost import XGBRegressor
import sklearn, xgboost
warnings.filterwarnings('ignore', category=FutureWarning)
SEED0=20261013
MANUFACTURERS=['Infineon','ROHM','STMicroelectronics','Wolfspeed','onsemi']
RAW_FEATURES=['VDD_V','ID_A','temperature_C','Rg_ext_ohm','VGS_on_V','VGS_off_V','rds_on_typ_mohm','ciss_pF','coss_pF','crss_pF','qg_nC','qgd_nC','rg_internal_ohm']
PHYS_FEATURES=['VDD_over_Vrating','VxI_kW','QgV_uJ','QgdV_uJ','ECoss_linear_uJ','Rg_total_ohm','Rds_I2_W']
PHYS_SET=RAW_FEATURES+PHYS_FEATURES
TARGET='Etot_calc_uJ'

def xgb_model(seed=SEED0):
    return XGBRegressor(n_estimators=250,max_depth=4,learning_rate=0.05,subsample=0.85,
        colsample_bytree=0.85,reg_alpha=0.05,reg_lambda=1.0,objective='reg:squarederror',
        random_state=int(seed),n_jobs=1)

def get_model(name,seed=SEED0):
    if name=='XGBoost':return xgb_model(seed)
    if name=='ExtraTrees':return ExtraTreesRegressor(n_estimators=250,max_features=1.0,random_state=int(seed),n_jobs=1)
    if name=='RandomForest':return RandomForestRegressor(n_estimators=250,max_features='sqrt',random_state=int(seed),n_jobs=1)
    if name=='Ridge':return Ridge(alpha=1.0)
    raise ValueError(name)

def mvals(y,p):
    y=np.asarray(y,float);p=np.asarray(p,float)
    return {'MAE':float(mean_absolute_error(y,p)),'RMSE':float(np.sqrt(mean_squared_error(y,p))),
            'R2':float(r2_score(y,p)),'MAPE':float(np.mean(np.abs((y-p)/np.where(y==0,np.nan,y)))*100)}

def fit_predict(train,test,features,model='XGBoost',seed=SEED0,return_model=False):
    imp=SimpleImputer(strategy='median',keep_empty_features=True)
    Xtr=imp.fit_transform(train[features]);Xte=imp.transform(test[features])
    scaler=None
    if model=='Ridge':
        scaler=StandardScaler();Xtr=scaler.fit_transform(Xtr);Xte=scaler.transform(Xte)
    estimator=get_model(model,seed)
    estimator.fit(Xtr,train[TARGET].to_numpy())
    prediction=estimator.predict(Xte)
    return (prediction,estimator,imp,scaler) if return_model else prediction

def calc_q(errors,alpha=.1,policy='correct'):
    """Correct: s_(ceil((n+1)*(1-alpha))), 1-indexed. If k>n, q=infinity.
    legacy_higher: historical np.quantile(errors,min(k/n,1),method='higher') => often (k+1)th.
    legacy_clip: same legacy computation, finite by capping k to n.
    """
    errors=np.asarray(errors,float).ravel()
    n=len(errors)
    if n<1: return float('inf'), 0, n
    k=int(np.ceil((n+1)*(1-alpha)))
    if k>n:
        if policy=='legacy_clip': return float(np.quantile(errors,1.0,method='higher')),k,n
        return float('inf'),k,n
    if policy=='correct':q=float(np.partition(errors,k-1)[k-1])
    elif policy in ('legacy_higher','legacy_clip'):
        # EXACT recreation of original HTML output. This is NOT the standard kth order statistic.
        q=float(np.quantile(errors,min(1.0,k/n),method='higher'))
    else:raise ValueError(policy)
    return q,k,n

def data_audit(raw,model,cohort):
    assert len(raw)==283, 'Original raw record count differs'
    a=raw.loc[raw.training_use=='YES']; assert len(a)==281
    assert len(model)==281 and len(cohort)==240
    assert raw.row_id.is_unique and model.row_id.is_unique and cohort.row_id.is_unique
    assert set(model.row_id)==set(a.row_id)
    assert set(cohort.row_id)==set(model[model.voltage_class_V==1200].row_id)
    assert np.allclose(raw.Eon_uJ+raw.Eoff_uJ,raw.Etot_calc_uJ)
    assert np.allclose(model.Eon_uJ+model.Eoff_uJ,model.Etot_calc_uJ)
    assert (model.Eon_uJ>=0).all() and (model.Eoff_uJ>=0).all()
    tol={'VxI_kW':model.VDD_V*model.ID_A/1000,
         'QgV_uJ':model.qg_nC*model.VDD_V/1000,
         'QgdV_uJ':model.qgd_nC*model.VDD_V/1000,
         'ECoss_linear_uJ':.5*model.coss_pF*1.e-6*(model.VDD_V**2),
         'Rg_total_ohm':model.Rg_ext_ohm+model.rg_internal_ohm,
         'Rds_I2_W':(model.rds_on_typ_mohm/1000)*model.ID_A**2,
         'VDD_over_Vrating':model.VDD_V/model.voltage_rating_V}
    errs={k:float(np.nanmax(np.abs(v-model[k]))) for k,v in tol.items()}
    assert all(v<1.e-7 for v in errs.values()),f'feature mismatch: {errs}'
    return {'raw_count':len(raw),'used_count':len(model),'cohort_1200':len(cohort),
            'devices':int(model.device_key.nunique()),'manufacturers':int(model.manufacturer.nunique()),
            'cohort_1200_devices':int(cohort.device_key.nunique()),
            'voltage_points':{str(int(k)):int(v) for k,v in model.voltage_class_V.value_counts().sort_index().items()},
            'quality_1200':cohort.source_quality.value_counts().to_dict(),
            'manufacturers_1200':cohort.manufacturer.value_counts().to_dict(),
            'max_abs_feature_errors':errs,'source_checksum_status':'source files are original, not generated'}

def manufacturer_holdout(cohort,features,model='XGBoost'):
    y=cohort[TARGET].to_numpy();preds=np.full(len(cohort),np.nan)
    rec=[]
    for tr,te in LeaveOneGroupOut().split(cohort,y,cohort.manufacturer):
        name=cohort.iloc[te].manufacturer.iloc[0]
        assert name not in set(cohort.iloc[tr].manufacturer)
        preds[te]=fit_predict(cohort.iloc[tr],cohort.iloc[te],features,model,SEED0)
        rec.append({'manufacturer':name,'N':len(te),**mvals(y[te],preds[te])})
    assert np.isfinite(preds).all()
    return preds,pd.DataFrame(rec)

def run_cp(cohort):
    source=[];target=[]
    for m in MANUFACTURERS:
        src=cohort[cohort.manufacturer!=m].reset_index(drop=True)
        tgt=cohort[cohort.manufacturer==m].reset_index(drop=True)
        for seed in range(SEED0,SEED0+10):
            a,b=next(GroupShuffleSplit(n_splits=1,test_size=.30,random_state=seed)
                .split(src,groups=src.curve_id))
            assert not set(src.iloc[a].curve_id).intersection(src.iloc[b].curve_id)
            calpred,xgb,imp,scaler=fit_predict(src.iloc[a],src.iloc[b],PHYS_SET,'XGBoost',seed,True)
            tgtpred=xgb.predict(imp.transform(tgt[PHYS_SET]))
            src_errors=np.abs(src.iloc[b][TARGET].to_numpy()-calpred)
            y=tgt[TARGET].to_numpy()
            for policy in ('correct','legacy_higher'):
                q,k,n=calc_q(src_errors,policy=policy)
                source.append({'manufacturer':m,'seed':seed,'policy':policy,'coverage':float(np.mean(np.abs(y-tgtpred)<=q)),
                   'MPIW_uJ':float(2*q),'MAE_uJ':float(np.mean(np.abs(y-tgtpred))),
                   'n_cal_rows':n,'n_cal_curves':src.iloc[b].curve_id.nunique(),
                   'n_proper_train_rows':len(a),'order_k':k})
            for frac in [.2,.3,.4,.5]:
                c,t=next(GroupShuffleSplit(n_splits=1,train_size=frac,random_state=seed)
                     .split(tgt,groups=tgt.curve_id))
                assert not set(tgt.iloc[c].curve_id).intersection(tgt.iloc[t].curve_id)
                score=np.abs(y[c]-tgtpred[c])
                for policy in ('correct','legacy_higher','legacy_clip'):
                    q,k,n=calc_q(score,policy=policy)
                    p=tgtpred[t]
                    target.append({'manufacturer':m,'seed':seed,'frac':frac,'policy':policy,
                        'coverage':float(np.mean(np.abs(y[t]-p)<=q)),
                        'MPIW_uJ':float(2*q),'MAE_uJ':float(np.mean(np.abs(y[t]-p))),
                        'n_cal_rows':n,'n_test_rows':len(t),
                        'n_cal_curves':tgt.iloc[c].curve_id.nunique(),'n_test_curves':tgt.iloc[t].curve_id.nunique(),
                        'order_k':k,'infinite_interval':bool(not np.isfinite(q))})
    return pd.DataFrame(source),pd.DataFrame(target)

def group_summary_source(s):
    return s.groupby(['policy','manufacturer'],sort=False)[['coverage','MPIW_uJ','MAE_uJ','n_cal_rows']].mean().reset_index()

def group_summary_target(t):
    return t.groupby(['policy','frac'],sort=False).agg(
       coverage=('coverage','mean'),MPIW_uJ=('MPIW_uJ','mean'),MAE_uJ=('MAE_uJ','mean'),
       infinite_runs=('infinite_interval','sum'),runs=('coverage','size'),
       min_n_cal=('n_cal_rows','min'),median_n_cal=('n_cal_rows','median'),
       min_n_curves=('n_cal_curves','min'),max_n_curves=('n_cal_curves','max')).reset_index()

def bootstrap_curve(cohort,preds,boot=1000,seed=SEED0):
    rng=np.random.default_rng(seed);records=[];d=cohort.reset_index(drop=True)
    # Group selection within each manufacturer preserves manufacturer mix (descriptive only).
    chunks={m:[d.index[(d.manufacturer==m)&(d.curve_id==v)].to_numpy()
        for v in d.loc[d.manufacturer==m,'curve_id'].unique()] for m in MANUFACTURERS}
    y=d[TARGET].to_numpy()
    for _ in range(boot):
        ix=np.concatenate([np.concatenate([clu[j] for j in rng.integers(len(clu),size=len(clu))])
                      for clu in chunks.values()])
        records.append(mvals(y[ix],preds[ix]))
    return pd.DataFrame(records)

def all_models(cohort):
    out=[]
    for model in ('Ridge','RandomForest','ExtraTrees','XGBoost'):
        pred,per=manufacturer_holdout(cohort,PHYS_SET,model)
        out.append({'model':model,**mvals(cohort[TARGET],pred)})
    return pd.DataFrame(out)

def row_group(cohort):
    data=[]
    y=cohort[TARGET].to_numpy()
    for mode in ('row_random','curve_group'):
        for seed in range(SEED0,SEED0+10):
            if mode=='row_random': tr,te=train_test_split(np.arange(len(cohort)),test_size=.2,random_state=seed)
            else: tr,te=next(GroupShuffleSplit(test_size=.2,random_state=seed).split(cohort,groups=cohort.curve_id))
            p=fit_predict(cohort.iloc[tr],cohort.iloc[te],PHYS_SET,seed=seed)
            data.append({'split':mode,'seed':seed,**mvals(y[te],p)})
    return pd.DataFrame(data)

def make_figures(s,t,pred,cohort,out):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError: return
    out.mkdir(exist_ok=True,parents=True)
    sm=group_summary_source(s)
    fig,ax=plt.subplots(figsize=(9,4.2))
    x=np.arange(len(MANUFACTURERS)); w=.36
    for j,(pol,lbl) in enumerate([('correct','Correct k-th'),('legacy_higher','Legacy np.higher')]):
        d=sm[sm.policy==pol].set_index('manufacturer').reindex(MANUFACTURERS)
        ax.bar(x+(j-.5)*w,d.coverage.values*100,w,label=lbl)
    ax.axhline(90,linestyle='--',c='black',lw=1,label='Nominal (not guaranteed OOD)')
    ax.set_xticks(x,MANUFACTURERS,rotation=20,ha='right');ax.set_ylabel('Empirical coverage (%)');ax.set_title('Source-only CP: implementation sensitivity');ax.legend(fontsize=9);fig.tight_layout();fig.savefig(out/'fig08_corrected_cp_source.png',dpi=200);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.3))
    tm=group_summary_target(t)
    for pol,label in [('correct','Correct order-statistic'),('legacy_clip','Legacy clipped NumPy')]:
        a=tm[tm.policy==pol].sort_values('frac')
        ax.plot(a.frac*100,a.coverage*100,marker='o',label=label)
    ax.axhline(90,linestyle='--',color='black',lw=1,label='Nominal 90%')
    ax.set_xticks([20,30,40,50]);ax.set_xlabel('Target calibration curves (%)');ax.set_ylabel('Empirical coverage (%)');ax.set_ylim(60,100)
    ax.set_title('Target recalibration: legacy clip vs correct CP');ax.legend(fontsize=9);fig.tight_layout();fig.savefig(out/'fig09_corrected_cp_target.png',dpi=200);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4))
    yy=cohort[TARGET].to_numpy();ax.scatter(yy,pred,s=12,alpha=.6)
    b=max(np.max(yy),np.max(pred));ax.plot([0,b],[0,b],color='black',lw=1,linestyle='--')
    ax.set_xlabel('Observed E_sw (uJ)');ax.set_ylabel('Predicted E_sw (uJ)');ax.set_title('Leave-one-manufacturer-out XGBoost');fig.tight_layout();fig.savefig(out/'mfr_oof_scatter.png',dpi=190);plt.close(fig)

def save_json(o,path):
    path.write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

def run(root):
    dat=root/'data';out=root/'results'/'base';out.mkdir(parents=True,exist_ok=True)
    raw=pd.read_csv(dat/'all_45_devices'/'SiC_SwitchingLoss_45Device_Raw_v3.csv')
    model=pd.read_csv(dat/'all_45_devices'/'SiC_SwitchingLoss_45Device_Modeling_v3.csv')
    cohort=pd.read_csv(dat/'1200V'/'SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
    audit=data_audit(raw,model,cohort)
    audit['software']={'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,
        'scikit_learn':sklearn.__version__,'xgboost':xgboost.__version__}
    audit['sha256']={x.relative_to(dat).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(dat.rglob('*.csv'))}
    save_json(audit,out/'data_audit.json')
    perf=all_models(cohort);perf.to_csv(out/'models_comparison.csv',index=False,float_format='%.7f')
    mainpred,per=manufacturer_holdout(cohort,PHYS_SET)
    main=pd.DataFrame({'row_id':cohort.row_id,'manufacturer':cohort.manufacturer,'device_key':cohort.device_key,
        'curve_id':cohort.curve_id,'observed_Esw_uJ':cohort[TARGET],
        'predicted_Esw_uJ':mainpred,'abs_error_uJ':np.abs(cohort[TARGET]-mainpred)})
    main.to_csv(out/'manufacturer_oof_predictions.csv',index=False,float_format='%.6f')
    per.to_csv(out/'manufacturer_oof_per_group.csv',index=False,float_format='%.6f')
    predraw,perraw=manufacturer_holdout(cohort,RAW_FEATURES)
    rows=row_group(cohort);rows.to_csv(out/'row_and_curve_repeats.csv',index=False,float_format='%.7f')
    s,t=run_cp(cohort)
    s.to_csv(out/'cp_source_per_run.csv',index=False,float_format='%.7f')
    t.to_csv(out/'cp_target_per_run.csv',index=False,float_format='%.7f')
    sm=group_summary_source(s);tm=group_summary_target(t)
    sm.to_csv(out/'cp_source_summary.csv',index=False,float_format='%.7f')
    tm.to_csv(out/'cp_target_summary.csv',index=False,float_format='%.7f')
    boot=bootstrap_curve(cohort,mainpred);boot.to_csv(out/'bootstrap_recomputed.csv',index=False,float_format='%.7f')
    bsum=boot[['MAE','RMSE','R2']].quantile([.025,.5,.975]);bsum.to_csv(out/'bootstrap_summary.csv',float_format='%.7f')
    summ={
      'main_mfr_OOD':mvals(cohort[TARGET],mainpred),
      'raw_mfr_OOD':mvals(cohort[TARGET],predraw),
      'physics_MAE_improvement_pct':100*(mean_absolute_error(cohort[TARGET],predraw)-mean_absolute_error(cohort[TARGET],mainpred))/mean_absolute_error(cohort[TARGET],predraw),
      'source_cp':{},'target_cp':{},'independence_note':'curve-group disjoint is enforced, but within-curve observations are dependent; pointwise finite sample guarantees not asserted',
      'authoritative_calibration_rule':'k=ceil((n+1)*(1-alpha)); q=sort(errors)[k-1] if k<=n else inf',
      'legacy_rule':'np.quantile(errors, min(1,k/n),method=higher); may select (k+1)th. clip uses max when k>n.'}
    for policy in ('correct','legacy_higher'):
      ss=sm[sm.policy==policy].set_index('manufacturer').reindex(MANUFACTURERS)
      summ['source_cp'][policy]={'macro_coverage_pct':float(ss.coverage.mean()*100),
        'manufacturers':{name:{'coverage_pct':float(row.coverage*100),'MPIW_uJ':float(row.MPIW_uJ),'MAE_uJ':float(row.MAE_uJ)}
            for name,row in ss.iterrows()}}
    for policy in ('correct','legacy_clip'):
      tt=tm[tm.policy==policy].set_index('frac');summ['target_cp'][policy]={str(int(f*100)):{'macro_coverage_pct':float(row.coverage*100),
        'MPIW_uJ':(float(row.MPIW_uJ) if np.isfinite(row.MPIW_uJ) else None),
        'infinite_runs':int(row.infinite_runs),'total_runs':int(row.runs)} for f,row in tt.iterrows()}
    save_json(summ,out/'replication_summary.json')
    make_figures(s,t,mainpred,cohort,root/'results'/'base'/'figures')
    print(json.dumps(summ,ensure_ascii=False,indent=2))
    print('Data and metrics saved:',out.relative_to(root).as_posix())

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent)
    args=p.parse_args();run(args.root)
