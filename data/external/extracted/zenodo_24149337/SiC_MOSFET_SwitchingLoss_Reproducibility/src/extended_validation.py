"""Optional extension: SHAP, Eon/Eoff, cross-voltage, and digitization perturbation.
Results are independent recomputation, not a claim to be the missing sicloss source code.
"""
import warnings, json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.impute import SimpleImputer
from reproduce import PHYS_SET,SEED0,MANUFACTURERS,xgb_model,fit_predict,mvals,TARGET
warnings.filterwarnings('ignore')
root=Path(__file__).resolve().parent.parent
output=root/'results'/'base'
c=pd.read_csv(root/'data/1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
d=pd.read_csv(root/'data/all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv')

# Separate Eon and Eoff models: share exact hyperparameters and held-out manufacturer partitions.
xy=[]
for t in ('Eon_uJ','Eoff_uJ'):
    yt=c[t].to_numpy();p=np.zeros(len(c))
    for tr,te in LeaveOneGroupOut().split(c,groups=c.manufacturer):
        imp=SimpleImputer(strategy='median',keep_empty_features=True)
        xtr=imp.fit_transform(c.iloc[tr][PHYS_SET]);xte=imp.transform(c.iloc[te][PHYS_SET]);reg=xgb_model(SEED0)
        reg.fit(xtr,yt[tr]);p[te]=reg.predict(xte)
    xy.append({'target':t,**mvals(yt,p)})
pd.DataFrame(xy).to_csv(output/'eon_eoff_manufacturer_oof.csv',index=False,float_format='%.6f')
print('Eon/Eoff',xy)

# Train full 1200V XGBoost and evaluate 650V-class & 1700V test domains.
external=[]
for v in [600,1700]:
    test=d[d.voltage_class_V==v]
    p=fit_predict(c,test,PHYS_SET)
    external.append({'voltage_class_V':v,'N':len(test),**mvals(test[TARGET],p)})
pd.DataFrame(external).to_csv(output/'external_voltage_results.csv',index=False,float_format='%.6f')
print('External voltage',external)

# SHAP fold-level inference. Note that attribution interpretation varies with correlated features.
try:
 import shap
 rows=[];rr=[]
 for m in MANUFACTURERS:
    tr=c[c.manufacturer!=m];te=c[c.manufacturer==m]
    pred,mod,imp,_=fit_predict(tr,te,PHYS_SET,seed=SEED0,return_model=True)
    expl=shap.TreeExplainer(mod)
    sv=expl.shap_values(imp.transform(te[PHYS_SET]))
    absolute=np.mean(np.abs(sv),axis=0)
    rows.append(pd.Series(absolute,index=PHYS_SET,name=m))
    p=pd.DataFrame({'row_id':te.row_id,'manufacturer':m})
    for ix,col in enumerate(PHYS_SET):p[col]=sv[:,ix]
    rr.append(p)
 per=pd.DataFrame(rows);per.index.name='manufacturer'
 per.to_csv(output/'shap_per_manufacturer.csv',float_format='%.7f')
 global_shap=per.mean(axis=0).sort_values(ascending=False)
 global_shap.rename('MeanAbsSHAP_uJ').to_csv(output/'shap_global_macro.csv',header=True)
 rhos=[]
 for i,m in enumerate(MANUFACTURERS):
    for n in MANUFACTURERS[i+1:]:
        rho=spearmanr(per.loc[m].rank(ascending=False),per.loc[n].rank(ascending=False)).statistic
        rhos.append(float(rho))
 print('SHAP ranking',global_shap.head(10).to_dict(),'spearman',np.mean(rhos),np.median(rhos))
except Exception as e:print('SHAP failed (optional):',type(e).__name__,str(e)[:400])

# Independent digitization perturbation. Does not replace physically verified re-digitization.
# Per-raw metadata gives a maximum relative error bound for Quality B values.
# One RNG per repetition + independent Eon/Eoff perturbation values.
mc=[]
for i in range(30):
  rng=np.random.default_rng(SEED0+i)
  trial=c.copy()
  ix=trial.source_quality.to_numpy()=='B';p=trial.digitization_unc_pct.fillna(0).to_numpy()/100.
  eon=trial.Eon_uJ.to_numpy(float).copy();eoff=trial.Eoff_uJ.to_numpy(float).copy()
  eon[ix]*=1+rng.uniform(-p[ix],p[ix]);eoff[ix]*=1+rng.uniform(-p[ix],p[ix]);trial[TARGET]=eon+eoff
  y=trial[TARGET].to_numpy();pred=np.empty(len(trial))
  for tr,te in LeaveOneGroupOut().split(trial,groups=trial.manufacturer):
    pred[te]=fit_predict(trial.iloc[tr],trial.iloc[te],PHYS_SET,seed=SEED0)
  mc.append({'repeat':i,**mvals(y,pred)})
mcp=pd.DataFrame(mc);mcp.to_csv(output/'digitization_MC_independent.csv',index=False,float_format='%.7f')
print('MC independent',mcp[['MAE','R2']].agg(['mean','std','min','max']).to_string())
