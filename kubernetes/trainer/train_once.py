import argparse, json, time
from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split
from autogluon.tabular import TabularPredictor

def main():
    p=argparse.ArgumentParser(); p.add_argument('--job-dir',required=True); p.add_argument('--target',required=True); p.add_argument('--time-limit',type=int,default=60); p.add_argument('--cpus',type=int,default=4); a=p.parse_args()
    root=Path(a.job_dir); df=pd.read_csv(root/'dataset.csv'); target=a.target
    if target not in df: raise ValueError('Target not found')
    df=df.dropna(subset=[target])
    if len(df)<100 or df[target].nunique()!=2 or df[target].value_counts().min()<10 or len(df.columns)<2: raise ValueError('Require at least 100 rows, two classes with at least 10 rows each, and one feature')
    pool,test=train_test_split(df,test_size=.2,random_state=42,stratify=df[target]); train,val=train_test_split(pool,test_size=.2,random_state=42,stratify=pool[target])
    start=time.perf_counter()
    predictor=TabularPredictor(label=target,problem_type='binary',eval_metric='roc_auc',path=str(root/'model')).fit(train_data=train,tuning_data=val,time_limit=a.time_limit,presets='medium_quality',hyperparameters={'GBM':{},'CAT':{},'RF':{},'XT':{}},num_cpus=a.cpus,num_gpus=0)
    duration=time.perf_counter()-start
    scores=predictor.evaluate(test,silent=True)
    metrics=dict(best_model=predictor.model_best,target=target,training_time_seconds=duration,time_budget_seconds=a.time_limit,cpus=a.cpus,training_samples=len(train),validation_samples=len(val),test_samples=len(test),features=[c for c in df if c!=target],scores={k:float(v) for k,v in scores.items()})
    predictor.leaderboard(test,silent=True).to_csv(root/'leaderboard.csv',index=False)
    (root/'metrics.json').write_text(json.dumps(metrics,indent=2)); print(json.dumps(metrics,indent=2))
if __name__=='__main__': main()
