import argparse,json,time,os
from pathlib import Path
import pandas as pd
from autogluon.tabular import TabularPredictor
from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,roc_auc_score
parser=argparse.ArgumentParser(); parser.add_argument('--time-limit',type=int,default=300); parser.add_argument('--cpus',type=int,default=min(4,os.cpu_count() or 1)); parser.add_argument('--environment',default='yandex'); args=parser.parse_args()
train=pd.read_csv('data/processed/train.csv'); validation=pd.read_csv('data/processed/validation.csv'); test=pd.read_csv('data/processed/test.csv'); X_test=test.drop(columns='income'); y_test=test['income']
run_name=f'{args.environment}_{args.time_limit}s_{args.cpus}cpu'; model_path=Path('models')/run_name; results_path=Path('results')/run_name; results_path.mkdir(parents=True,exist_ok=True)
if model_path.exists(): raise FileExistsError(model_path)
start=time.perf_counter()
predictor=TabularPredictor(label='income',problem_type='binary',eval_metric='roc_auc',path=str(model_path)).fit(train_data=train,tuning_data=validation,time_limit=args.time_limit,presets='medium_quality',hyperparameters={'GBM':{},'CAT':{},'RF':{},'XT':{}},num_cpus=args.cpus,num_gpus=0)
training_time=time.perf_counter()-start
start=time.perf_counter(); predictions=predictor.predict(X_test); inference_time=time.perf_counter()-start
probabilities=predictor.predict_proba(X_test)[1]
metrics=dict(environment=args.environment,model='AutoGluon',best_model=predictor.model_best,time_budget_seconds=args.time_limit,cpus=args.cpus,accuracy=accuracy_score(y_test,predictions),precision=precision_score(y_test,predictions),recall=recall_score(y_test,predictions),f1=f1_score(y_test,predictions),roc_auc=roc_auc_score(y_test,probabilities),training_time_seconds=training_time,inference_time_seconds=inference_time,test_samples=len(test))
leaderboard=predictor.leaderboard(test,silent=True); leaderboard.to_csv(results_path/'leaderboard.csv',index=False); (results_path/'metrics.json').write_text(json.dumps(metrics,indent=4)); print(json.dumps(metrics,indent=4)); print(leaderboard.to_string(index=False))
