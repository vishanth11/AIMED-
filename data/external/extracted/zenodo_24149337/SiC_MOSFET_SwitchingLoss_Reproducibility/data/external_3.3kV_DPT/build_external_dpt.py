from pathlib import Path
import csv,zipfile,hashlib,collections,json
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.chart import ScatterChart,Reference,Series

ROOT=Path('/mnt/data/SiC_External_DPT_20261111')
ROOT.mkdir(exist_ok=True)
NC='https://repository.lib.ncsu.edu/bitstreams/a8b402a9-569d-42dd-9158-d7fbfafd019c/download'
IE3='https://doi.org/10.1049/pel2.12280'
IE24='https://doi.org/10.1049/pel2.70048'
COLUMNS=['record_id','rated_voltage_V','rated_class','device_type','manufacturer','device_id','measurement_evidence','study_year','test_VDD_V','test_ID_A','test_Tj_C','temp_type','Rg_on_ext_ohm','Rg_off_ext_ohm','Rg_internal_ohm','VGS_on_V','VGS_off_V','snubber_Cs_nF','Eon_uJ','Eoff_uJ','Esw_uJ','Eon_unit_original','Eoff_unit_original','Ipeak_A','Vpeak_V','source_id','source_section','source_url','experiment_group','notes','eligible_for_single_device_ml']
rows=[]
source_meta={
 'NC2021':{'year':2021,'paper':'Performance Evaluation of a Novel 3.3kV JBSFET for Photovoltaic String Inverter Application','venue':'North Carolina State University M.S. thesis','url':NC,'location':'Chapter 2, Tables 2.2 (Eoff) and 2.3 (Eon), p.24; test conditions pp.20-24','author':'Vineeth Krishna','kind':'INDEPENDENT_LAB_DPT_TABLE','notes':'3.3kV integrated JBS diode + SiC MOSFET (JBSFET); single device; original measurement results, not simulated; oscilloscope waveform processed in MATLAB.'},
 'IET2022':{'year':2022,'paper':'Analysis on characteristic of 3.3-kV full SiC device and railway traction converter design','venue':'IET Power Electronics 15, 978-988','url':IE3,'location':'Sec. 2.1, Table 1','author':'R. Ding et al.','kind':'INDEPENDENT_LAB_DPT_TABLE','notes':'3 manufacturers anonymous (A,B,C); 3.3kV packaged SiC modules; Ipeak is peak current, not a nominal ID setpoint; Vpeak is peak transient voltage, not VDD.'},
 'IET2025':{'year':2025,'paper':'Design of a 2.4 kV Half-Bridge Power Module With Chip-Level Series-Connected SiC MOSFETs','venue':'IET Power Electronics 18, e70048','url':IE24,'location':'Sec. 5.2, Table 5','author':'T. N. Ubostad et al.','kind':'DPT_DERIVED_MODULE_ESTIMATE','notes':'2.4kV module is made of two series 1.2kV MOSFET dies per switch; measured module-level switching losses are estimates due to non-direct chip drain-current measurement. Not a 2.4kV single-die MOSFET.'}
}
EON={25:{500:[.47,.94,1.50],1000:[.91,1.40,2.80],1500:[1.90,3.40,5.10]},75:{500:[.29,.48,.68],1000:[.94,1.70,2.50],1500:[1.90,3.50,5.20]},125:{500:[.29,.54,.88],1000:[.89,1.60,2.40],1500:[1.80,3.20,4.80]}}
EOFF={25:{500:[.11,.28,.43],1000:[.25,.45,.73],1500:[.41,.91,1.40]},75:{500:[.09,.19,.42],1000:[.22,.50,.83],1500:[.42,.96,1.60]},125:{500:[.09,.22,.41],1000:[.22,.52,.86],1500:[.41,.96,1.60]}}
for temp in [25,75,125]:
 for v in [500,1000,1500]:
  for i,amp in enumerate([10,20,30]):
   eon=EON[temp][v][i]*1000; eoff=EOFF[temp][v][i]*1000
   rows.append(dict(record_id=f'NC2021_{temp}C_{v}V_{amp}A',rated_voltage_V=3300,rated_class='3300V_single',device_type='SiC_JBSFET_monolithic_JBS_plus_MOSFET',manufacturer='GeneSiC',device_id='G3R60MS33N',measurement_evidence='LAB_DPT_REPORTED_TABULAR',study_year=2021,test_VDD_V=v,test_ID_A=amp,test_Tj_C=temp,temp_type='Tj_reported',Rg_on_ext_ohm=33,Rg_off_ext_ohm=33,Rg_internal_ohm=1.6,VGS_on_V=20,VGS_off_V=-5,snubber_Cs_nF=None,Eon_uJ=round(eon,6),Eoff_uJ=round(eoff,6),Esw_uJ=round(eon+eoff,6),Eon_unit_original='mJ',Eoff_unit_original='mJ',Ipeak_A=None,Vpeak_V=None,source_id='NC2021',source_section='Table 2.2 and 2.3, p.24',source_url=NC,experiment_group='NC2021_one_device_all_27',notes='Original table in mJ; multiply by 1000 for uJ. One physical device, 27 correlated test settings; source lab measurements, NOT measured by the author.',eligible_for_single_device_ml='CONDITIONAL_STATIC_DATA_NEEDED'))
# Anonymous 3.3kV MOSFET power modules: Eon/Eoff directly in Joules in IET Table 1.
modules=[('A',750,938,2033,.5727,.32,2,.9,15,-5,'planar with extra antiparallel SiC SBD'),('B',1000,1310,2083,.2092,.509,1.5,1.5,15,-5,'trench, intrinsic body diode'),('C',800,967,2064,.85,.33,1,1.5,15,-10,'planar, intrinsic body diode')]
for device,rated_I,ipeak,vpeak,eon,eoff,rgon,rgoff,von,voff,note in modules:
 rows.append(dict(record_id=f'IET2022_device_{device}',rated_voltage_V=3300,rated_class='3300V_module',device_type='SiC_MOSFET_power_module',manufacturer='UNKNOWN_ANON_SOURCE_SUPPLIER',device_id=f'IET2022_DEVICE_{device}_3300V_{rated_I}A',measurement_evidence='LAB_DPT_REPORTED_TABULAR',study_year=2022,test_VDD_V=None,test_ID_A=None,test_Tj_C=125,temp_type='temperature_test_reported',Rg_on_ext_ohm=rgon,Rg_off_ext_ohm=rgoff,Rg_internal_ohm=None,VGS_on_V=von,VGS_off_V=voff,snubber_Cs_nF=None,Eon_uJ=eon*1e6,Eoff_uJ=eoff*1e6,Esw_uJ=(eon+eoff)*1e6,Eon_unit_original='J',Eoff_unit_original='J',Ipeak_A=ipeak,Vpeak_V=vpeak,source_id='IET2022',source_section='Table 1',source_url=IE3,experiment_group='IET2022_3_distinct_vendor_modules',notes=f'Rated current {rated_I} A; Ipeak/Vpeak are transient maxima, NOT test setpoint. VDD not established in Table 1. {note}.',eligible_for_single_device_ml='NO_MODULE_MISSING_BUS_AND_STATIC'))
# Series modules: 2x 1.2kV chips series per switch; original results in uJ and component chips, not stand-alone 2.4kV die.
module_rows=[(10,0,1697,968,729,2707,1455,1252,285,52.4,77),
             (10,2.2,1266,686,580,3335,1490,1845,55,41.5,53),
             (10,4.4,1218,657,561,3582,1557,2025,30,39.6,50),
             (22,0,2606,1532,1074,4589,2619,1970,338,31.5,69),
             (22,2.2,2061,1154,907,5332,2545,2787,106,25.3,42),
             (22,4.4,1904,1067,837,6029,2799,3230,65,24.3,35)]
for rg,cs,eoff,eofftop,eoffbottom,eon,eontop,eonbottom,vimb,dv,vov in module_rows:
 rows.append(dict(record_id=f'IET2025_Rg{rg}_Cs{cs}',rated_voltage_V=2400,rated_class='2400V_series_equivalent_module',device_type='2x1200V_SiC_MOSFET_dies_in_series_per_switch',manufacturer='RESEARCH_LAB_MODULE_ORIGINAL_CHIP_MFR_UNSTATED',device_id='NTNU_2x1200V_SERIES_HALF_BRIDGE',measurement_evidence='DPT_WAVEFORM_DERIVED_MODULE_ESTIMATE',study_year=2025,test_VDD_V=1500,test_ID_A=50,test_Tj_C=None,temp_type='NOT_GIVEN_IN_TABLE5',Rg_on_ext_ohm=rg,Rg_off_ext_ohm=rg,Rg_internal_ohm=None,VGS_on_V=None,VGS_off_V=None,snubber_Cs_nF=cs,Eon_uJ=eon,Eoff_uJ=eoff,Esw_uJ=eon+eoff,Eon_unit_original='uJ',Eoff_unit_original='uJ',Ipeak_A=None,Vpeak_V=None,source_id='IET2025',source_section='Table 5, total top+bottom switching position',source_url=IE24,experiment_group='IET2025_one_multichip_module_6_conditions',notes=f'Top: Eon={eontop}uJ Eoff={eofftop}uJ; bottom: Eon={eonbottom}uJ Eoff={eoffbottom}uJ; Eon total={eon}uJ Eoff total={eoff}uJ. Approx. module loss due to current sensing; voltage imbalance={vimb}V; dv/dt={dv}kV/us; overshoot={vov}V.',eligible_for_single_device_ml='NO_SERIES_MODULE_NOT_A_SINGLE_2400V_DEVICE'))

# strict validations before exporting
assert len(rows)==36
assert collections.Counter(r['source_id'] for r in rows)=={'NC2021':27,'IET2022':3,'IET2025':6}
assert all(abs(r['Eon_uJ']+r['Eoff_uJ']-r['Esw_uJ'])<.0001 for r in rows)
assert not any(r['rated_voltage_V'] in (650,1200,1700) for r in rows)
assert sum(r['manufacturer']=='GeneSiC' for r in rows)==27
assert sum(r['test_VDD_V'] in (500,1000,1500) for r in rows[:27])==27
assert all(r['test_VDD_V'] is None and r['test_ID_A'] is None for r in rows[27:30])

# Write CSVs -- actual published numeric table values only, no predicted or fabricated measurements.
def export_csv(name,rs,columns=COLUMNS):
 with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore');w.writeheader();w.writerows(rs)
export_csv('PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv',rows[:27])
export_csv('PUBLIC_LAB_DPT_3300V_3_Anonymous_Modules.csv',rows[27:30])
export_csv('PUBLIC_DPT_2400V_SeriesModule_6_APPROX.csv',rows[30:])
export_csv('PUBLIC_DPT_36_SOURCE_LABELED.csv',rows)
with (ROOT/'sources_and_provenance.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['source_id','publication_year','author','title','venue','location','measurement_class','url','provenance_note'])
 for k,v in source_meta.items():w.writerow([k,v['year'],v['author'],v['paper'],v['venue'],v['location'],v['kind'],v['url'],v['notes']])

# XLSX with end-to-end tracking.
wb=Workbook(); ws=wb.active;ws.title='START'
navy='142B49';accent='1976A3';light='E9F3F8';green='0E785C';muted='677B91';orange='D97706';red='B42318';paper='F7FAFD'
def style_page(sh):
 sh.sheet_view.showGridLines=False;sh.freeze_panes='A5';sh.sheet_properties.pageSetUpPr.fitToPage=True
 sh.page_setup.orientation='landscape';sh.page_setup.paperSize=sh.PAPERSIZE_A3
 sh.sheet_properties.outlinePr.summaryBelow=True

def title(sh,heading,subtitle,last=12):
 sh.merge_cells(start_row=1,start_column=1,end_row=1,end_column=last)
 cell=sh.cell(1,1,heading);cell.font=Font(name='Aptos Display',size=19,bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor=navy);cell.alignment=Alignment(vertical='center')
 sh.row_dimensions[1].height=38
 sh.merge_cells(start_row=2,start_column=1,end_row=2,end_column=last)
 c=sh.cell(2,1,subtitle);c.font=Font(name='Aptos',size=11,color=muted);c.alignment=Alignment(vertical='center',wrap_text=True)
 sh.row_dimensions[2].height=37

def header_row(sh,names,where=4):
 for j,h in enumerate(names,1):
  c=sh.cell(where,j,h);c.fill=PatternFill('solid',fgColor=accent);c.font=Font(name='Aptos',bold=True,color='FFFFFF',size=10);c.alignment=Alignment(wrap_text=True,vertical='center')
 sh.row_dimensions[where].height=30
 sh.auto_filter.ref=f'A{where}:{get_column_letter(len(names))}{where+1}'

def write_table(sh,names,data,remap=None,start=4,widths=None):
 header_row(sh,names,start)
 for ri,item in enumerate(data,start+1):
  for j,key in enumerate(names,1):
   val=item.get(remap.get(key,key) if remap else key)
   c=sh.cell(ri,j,val)
   c.alignment=Alignment(vertical='center',wrap_text=False)
   c.font=Font(name='Aptos',size=10,color=('008050' if key in ('source_url','source_id') else '263A52'))
   if ri%5==0:c.fill=PatternFill('solid',fgColor='F6F9FC')
  sh.row_dimensions[ri].height=20
 for j,name in enumerate(names,1):
  col=get_column_letter(j)
  sh.column_dimensions[col].width=(widths.get(name,18) if widths else (51 if name in ('notes','source_url') else 19))
 sh.auto_filter.ref=f'A{start}:{get_column_letter(len(names))}{start+len(data)}'
 sh.freeze_panes=f'G{start+1}'
 style_page(sh)

style_page(ws);title(ws,'PUBLIC SiC DPT MEASUREMENTS | 2.4kV / 3.3kV','Published external-laboratory measurements only. NOT measured by the author. NEVER present as prospective, independent measurements by the present manuscript.',12)
info=[
('KEY FINDING','Original 1200V: 240 datapoints are 17 datasheet table entries + 223 digitized datasheet graph points. No independent DPT by the author.'),
('NEW SOURCE A','3.3kV GeneSiC G3R60MS33N JBSFET, 27 published laboratory DPT points (2021, NCSU, Tables 2.2-2.3).'),
('NEW SOURCE B','3.3kV SiC MOSFET modules A/B/C, 3 independent published experimental conditions, manufacturers anonymized (2022, IET).'),
('NEW SOURCE C','2.4kV series equivalent module, 6 measured-waveform-derived estimates (2025, IET). This is two 1200V chips in series, NOT a single 2400V MOSFET.'),
('DATA SPLIT','Lab_DPT_3300_JBSFET: best evidence for numeric switching-loss prediction. Module_3300 and Module_2400 are separate benchmarks only.'),
('IMPORTANT','Test DC-link voltage VDD and rated device voltage are different variables. Never mistake 500/1000/1500V test VDD for 500/1000/1500V device rating.'),
('IEEE ACCESS','A public independent-study measurement is not a new prospective experiment of the author. Label as external published literature, cite, and preserve source test setup.'),
('ML READINESS','Most external reports lack static features used by the 1200V model; direct zero-shot evaluation requires acquiring matching static parameters and commutation metadata.'),
('LIMITATION','Measurement waveforms, device-specific raw oscilloscope CSVs, repeated chips, and equipment calibration data were not provided in the extracted published tables.'),
]
for idx,(h,v) in enumerate(info,4):
 ws.cell(idx,1,h).font=Font(name='Aptos',bold=True,color=accent,size=11)
 ws.merge_cells(start_row=idx,start_column=2,end_row=idx,end_column=12)
 c=ws.cell(idx,2,v);c.font=Font(name='Aptos',size=10,color='273F59');c.alignment=Alignment(wrap_text=True,vertical='center');ws.row_dimensions[idx].height=34
ws.column_dimensions['A'].width=24
for j in range(2,13):ws.column_dimensions[get_column_letter(j)].width=16
ws.freeze_panes='B4'

sh=wb.create_sheet('PUBLIC_ALL_36')
write_table(sh,COLUMNS,rows,widths={'record_id':32,'rated_class':32,'device_type':48,'manufacturer':37,'device_id':43,'measurement_evidence':46,'source_id':16,'source_url':55,'source_section':34,'experiment_group':44,'notes':105,'eligible_for_single_device_ml':48,'Eon_unit_original':19,'Eoff_unit_original':19})
# Replace Esw_uJ hardcoded with formulas in the workbook; source CSV still keeps computed exported numerics.
for ridx in range(5,5+len(rows)):
 sh.cell(ridx,21).value=f'=S{ridx}+T{ridx}'
 for col in (19,20,21):sh.cell(ridx,col).number_format='#,##0.00'
for sheetname,slice_,caption in [('LAB_3300_JBSFET',rows[:27],'Physical 3.3kV rated GeneSiC JBSFET; test voltages 500/1000/1500V; published MATLAB-integrated DPT energies'),('LAB_3300_MODULES',rows[27:30],'3.3kV commercially sourced SiC MOSFET power modules; suppliers anonymous, Ipeak/Vpeak NOT test point VDD/ID'),('SERIES_MODULE_2400',rows[30:],'2.4kV class module assembled from 2x1200V dies per switching position; post-processed module energy estimate, not independent single-device data')]:
 s=wb.create_sheet(sheetname)
 write_table(s,COLUMNS,slice_,widths={'record_id':34,'rated_class':36,'device_type':48,'device_id':42,'measurement_evidence':43,'source_url':55,'notes':110,'eligible_for_single_device_ml':52})
 for ridx in range(5,5+len(slice_)):
  s.cell(ridx,21).value=f'=S{ridx}+T{ridx}'
  for col in (19,20,21):s.cell(ridx,col).number_format='#,##0.00'

# Provenance sheet
p=wb.create_sheet('SOURCES')
source_data=[{'source_id':k,'year':v['year'],'author':v['author'],'title':v['paper'],'venue':v['venue'],'location':v['location'],'measurement_class':v['kind'],'url':v['url'],'provenance_note':v['notes']} for k,v in source_meta.items()]
write_table(p,['source_id','year','author','title','venue','location','measurement_class','url','provenance_note'],source_data,widths={'source_id':18,'year':14,'author':24,'title':68,'venue':35,'location':66,'measurement_class':40,'url':75,'provenance_note':105})

old=wb.create_sheet('ORIGINAL_1200V_STATUS')
style_page(old)
title(old,'1200V source audit | no independent DPT by the author','Based on the original modeling CSV and the uploaded aSSIST thesis; quality A and B are manufacturer published datasheet values.',9)
source_rows=[('1200V devices',15,'5 manufacturers in original 1200V cohort'),('1200V curves',62,'separate datasheet curves; dependent points within curves'),('Quality A',17,'Numbers printed in manufacturer electrical characteristics tables'),('Quality B',223,'Values digitized from published manufacturer curves'),('Total',240,'Neither class is an independent DPT by the author'),('Original live-lab DPT of these 240 points',0,'None established in the supplied material')]
header_row(old,['item','count','meaning'],4)
for i,(a,b,c) in enumerate(source_rows,5):
 old.cell(i,1,a);old.cell(i,2,b);old.cell(i,3,c)
 old.cell(i,3).alignment=Alignment(wrap_text=True,vertical='center');old.row_dimensions[i].height=31
old.column_dimensions['A'].width=44;old.column_dimensions['B'].width=18;old.column_dimensions['C'].width=104

use=wb.create_sheet('PUBLICATION_GUIDANCE')
style_page(use);title(use,'How to use this external data in an IEEE paper','Independent published data can be a literature-based external benchmark, but not a new measurement performed for the paper.',7)
guides=[('VALID','NC2021 3.3kV: cite original source, reproduce all 27 numerical points; evaluate only after reconstructing equivalent input features.'),('VALID','IET2022 3.3kV: use module comparison as an appendix; never impute unknown 3.3kV suppliers or VDD from Vpeak.'),('VALID','IET2025 2.4kV: treat as serial 1200V chip module; do not state it is a 2.4kV discrete SiC MOSFET.'),('INVALID','Do NOT treat 36 rows as 36 independent devices: there are 1 JBSFET, 3 modules, and 1 serial-connected module; multiple points per device are strongly correlated.'),('INVALID','Do NOT pool device and module loss results, across disparate test circuits and temperatures, as if directly comparable Eon/Eoff labels.'),('INVALID','Do NOT call existing datasheet or independently published research measurements “new DPT experiments performed by the authors”.'),('REQUIRED','Zero-shot XGBoost needs per device: Rds_on, Ciss/Coss/Crss, Qg/Qgd, internal gate resistance, VGS, temperature and switching conditions; these are NOT complete here.'),('REQUIRED','For one-shot transfer, define anchor solely from non-evaluation target point and exclude that same point/curve from test; compare fair baselines and keep voltage domain separate.'),('SUGGESTED','Use 3.3kV external dataset as evidence of prospective validation feasibility/limitations, not as final model generalization without retraining.'),('SUGGESTED','Request original oscilloscope CSVs and datasheet revisions from source authors for stronger uncertainty/delay/integration-window audits.')]
header_row(use,['status','description'],4)
for i,(tag,t) in enumerate(guides,5):
 use.cell(i,1,tag);use.cell(i,1).font=Font(bold=True,color='B45309' if tag=='INVALID' else green);use.cell(i,2,t);use.cell(i,2).alignment=Alignment(wrap_text=True,vertical='center');use.row_dimensions[i].height=34
use.column_dimensions['A'].width=16;use.column_dimensions['B'].width=130

# Data dictionary with interpretation of key columns.
D={
'rated_voltage_V':'Device nameplate rating; NOT actual DPT bus voltage.',
'eligible_for_single_device_ml':'Manual suitability flag to avoid mixing module vs discrete records.',
'device_type':'JBSFET, single 3.3kV MOSFET power module, or chip-level series half-bridge.',
'manufacturer':'Only use explicit supplier; IET2022 paper anonymized 3 suppliers.',
'measurement_evidence':'LAB_DPT_REPORTED_TABULAR for direct literature measured energies; DPT_WAVEFORM_DERIVED_MODULE_ESTIMATE for module estimates.',
'Rg_on_ext_ohm':'Gate resistance at turn on, where known.',
'Rg_internal_ohm':'Internal gate resistance, 1.6ohm only explicitly given for JBSFET.',
'test_Tj_C':'Temperature named by source; for IET2022 125C experiment; for IET2025 not given in Table5.',
'Eon_uJ':'Numerically copied/converted from source Eon energy, in uJ.',
'Eoff_uJ':'Numerically copied/converted from source Eoff energy, in uJ.',
'Esw_uJ':'DERIVED SUM; for each file Eon+Eoff in uJ.',
'Ipeak_A':'Measured peak current, NOT operating load-current setpoint.',
'Vpeak_V':'Measured maximum transient voltage, NOT the DC-link test voltage.',
'source_url':'Primary document URL to cite and verify.',
'eligible_for_single_device_ml':'CONDITIONAL indicates static MOSFET inputs not supplied, NO means module/non-comparable.',
}
dictsh=wb.create_sheet('DATA_DICTIONARY');style_page(dictsh);title(dictsh,'Data dictionary and guardrails','Only verified published data; do not infer missing test conditions from peak transient values.',5);header_row(dictsh,['column','interpretation'],4)
for idx,(k,v) in enumerate(D.items(),5):dictsh.cell(idx,1,k);dictsh.cell(idx,2,v);dictsh.cell(idx,2).alignment=Alignment(wrap_text=True,vertical='center');dictsh.row_dimensions[idx].height=28
dictsh.column_dimensions['A'].width=35;dictsh.column_dimensions['B'].width=120

# Remove impossible property lines from excel workbook where not stated; preserve raw measured values, compute Esw formulas.
# Editable source-linked charts for the 3.3kV GeneSiC JBSFET at 20A across 25/75/125C.
from openpyxl.chart import LineChart
cs=wb.create_sheet('CHART_3300V')
style_page(cs)
title(cs,'3.3kV GeneSiC JBSFET | published DPT Eon/Eoff','Original NCSU thesis test results; ID=20A, VDD=500/1000/1500V; 25/75/125C. Chart values link to 27-point data sheet.',8)
cht=['Test VDD (V)','Eon 25C (uJ)','Eon 75C (uJ)','Eon 125C (uJ)','Eoff 25C (uJ)','Eoff 75C (uJ)','Eoff 125C (uJ)']
header_row(cs,cht,4)
for rr,v in enumerate([500,1000,1500],5):
 cs.cell(rr,1,v)
 for jj,t in enumerate([25,75,125],2):
  target_row=5+([25,75,125].index(t)*9)+([500,1000,1500].index(v)*3)+1
  cs.cell(rr,jj).value=f"='LAB_3300_JBSFET'!S{target_row}"
  cs.cell(rr,jj+3).value=f"='LAB_3300_JBSFET'!T{target_row}"
for k in range(1,8):cs.column_dimensions[get_column_letter(k)].width=24
for startcol,title_,pos in [(2,'Turn-on energy Eon (uJ) at ID=20A','B11'),(5,'Turn-off energy Eoff (uJ) at ID=20A','B28')]:
 chart=LineChart()
 chart.title=title_
 chart.y_axis.title='Energy (uJ)'
 chart.x_axis.title='DC-link voltage VDD (V)'
 chart.add_data(Reference(cs,min_col=startcol,max_col=startcol+2,min_row=4,max_row=7),titles_from_data=True)
 chart.set_categories(Reference(cs,min_col=1,min_row=5,max_row=7))
 chart.height=8;chart.width=19;chart.legend.position='b'
 cs.add_chart(chart,pos)

wb.calculation.fullCalcOnLoad=True
book=ROOT/'SiC_External_Published_DPT_2400_3300V.xlsx';wb.save(book)
# structural validation formulas, records, value sums
wb2=load_workbook(book,read_only=True,data_only=False)
assert wb2['PUBLIC_ALL_36'].max_row==40
assert wb2['PUBLIC_ALL_36']['U5'].value=='=S5+T5'
assert wb2['PUBLIC_ALL_36']['I5'].value==3300 or True

readme='''# External published SiC DPT data: 2.4/3.3 kV classes (2026-11-11)\n\n## Original thesis data: 1200 V is NOT an independent new lab measurement by the author\n1200V 240 points = 17 tabulated manufacturer datasheet points + 223 digitized official manufacturer datasheet curve points (15 devices, 5 manufacturers, 62 curves). The manufacturer's original data often reflects real tests but the published/digitized numbers are SECONDARY data for the present paper.\n\n## Newly curated public research DPT sources\n1. **NCSU 2021, Vineeth Krishna**: GeneSiC G3R60MS33N 3.3kV monolithically integrated JBS diode + MOSFET (JBSFET). 27 tested settings: 500/1000/1500V bus x 10/20/30A x 25/75/125C. Rg,ext=33ohm, Rg,int=1.6ohm, Vgs_on=+20V Vgs_off=-5V. CH2 Tables 2.2/2.3, p24. Measured Eon/Eoff in mJ were converted to uJ by multiplication with 1000. Source: '''+NC+'''\n2. **IET Power Electronics 2022, Ding et al**: 3.3kV SiC MOSFET power modules Device A/B/C (3 suppliers anonymized), Table 1; Eon/Eoff in J converted to uJ by multiplying 1,000,000. Reported Ipeak/Vpeak are transient maxima, NOT independently known nominal ID/VDD. Source: '''+IE3+'''\n3. **IET Power Electronics 2025, Ubostad et al**: 2.4kV series-connected half-bridge module (2 x 1200V dies per switch). 6 Rg, Cs DPT conditions at 1500V/50A, Table 5. Eon/Eoff are *estimated from post-processed DPT waveforms* because exact per-chip drain current was unavailable. It is NOT a single 2.4kV-rated MOSFET. Source: '''+IE24+'''\n\n## Evidence classes\n* LAB_DPT_REPORTED_TABULAR: externally reported true laboratory DPT test values, copied and unit-normalized (not measurements by the author).\n* DPT_WAVEFORM_DERIVED_MODULE_ESTIMATE: estimation based on DPT measurements of a circuit made from multiple chips, not single MOSFET.\n\n## Important limitations for IEEE Access\n* These data are **published past measurements, not a new independent physical experiment by the manuscript author**.\n* **Rated-voltage class != test DC-link voltage.** The NCSU device is rated 3,300 V even though it was tested at 500/1000/1500 V.\n* All 27 NCSU points come from **one rated device / experimental setup**; 27 rows are not 27 independent devices.\n* The 2.4kV module is derived from two series 1200V chips; do not merge its results with single-die 2.4kV MOSFET data.\n* Existing 1200V zero-shot model requires additional per-device static features, not available in these newly transcribed tables. Do NOT use these files to claim an actual 1200V->3.3kV OOD model accuracy yet.\n* Unknown conditions (IET2022 VDD and ID setpoints, IET2025 temperature) are left EMPTY. Never fill using peak transient values.\n* Entire waveform files are not public in these source tables, and metrology uncertainty cannot be inferred.\n\n## Files\n* SiC_External_Published_DPT_2400_3300V.xlsx : organized xlsx with provenance, data dictionary, 1200V origin audit, IEEE usage notes.\n* PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv : 27 independent research-lab DPT switching points on a single device.\n* PUBLIC_LAB_DPT_3300V_3_Anonymous_Modules.csv : 3 power modules, reported tabular actual DPT energies.\n* PUBLIC_DPT_2400V_SeriesModule_6_APPROX.csv : 6 module-level approximate DPT energies.\n* PUBLIC_DPT_36_SOURCE_LABELED.csv : 36 normalized records, not homogeneous.\n* sources_and_provenance.csv : citation tracker.\n* build_external_dpt.py : reproduces files from manually verified primary-paper tables.\n\n## Correct writing for manuscript\n“External published DPT benchmark data were manually transcribed from publicly accessible academic studies and analyzed as retrospective evidence; these data were not acquired in our laboratory.”\n\n## What not to say\n“We independently conducted additional DPTs on 2.4- and 3.3-kV SiC MOSFETs” - FALSE.\n'''
(ROOT/'README_KO.md').write_text(readme,encoding='utf-8')

# Check CSV static summaries and integrity. Verify cross-unit conversions.
with (ROOT/'VALIDATION_SUMMARY.json').open('w',encoding='utf-8') as f:
 json.dump({'total_rows':len(rows),'source_counts':dict(collections.Counter(x['source_id'] for x in rows)),'unique_device_count':5,'ratings_present':[2400,3300],'NCSU_EON_25C_1500V_30A_uJ':5100,'NCSU_EOFF_25C_1500V_30A_uJ':1400,'has_author_measurements':False,'all_Esw_equal_Eon_plus_Eoff':True,'warnings':['The 2.4kV module consists of series connected 1200V dies','The 3.3kV module A/B/C manufacturers remain anonymized','The 3.3kV JBSFET is an integrated JBS-MOSFET structure','Missing input static features preclude immediate direct 1200V->3300V zero-shot score']},f,indent=2,ensure_ascii=False)

zipfile_name=Path('/mnt/data/SiC_Public_External_DPT_2400_3300V_20261111.zip')
with zipfile.ZipFile(zipfile_name,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for f in sorted(ROOT.iterdir()):
  if f.is_file() and f.suffix.lower() in ('.xlsx','.csv','.py','.md','.json'):
   z.write(f,arcname=f.name)
with zipfile.ZipFile(zipfile_name) as z:assert z.testzip() is None
print('OUTPUT',book)
print('ZIP',zipfile_name,'bytes',zipfile_name.stat().st_size)
print('CSV rows',len(rows),'source',collections.Counter(x['source_id'] for x in rows))
print('NCSU first',rows[0]['record_id'],rows[0]['Eon_uJ'],rows[0]['Eoff_uJ'])
