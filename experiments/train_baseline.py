import argparse,json,time,joblib
from pathlib import Path
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder,StandardScaler
parser=argparse.ArgumentParser(); parser.add_argument('--environment',default='yandex'); args=parser.parse_args()
train=pd.read_csv('data/processed/train.csv'); test=pd.read_csv('data/processed/test.csv')
X_train=train.drop(columns='income'); y_train=train['income']; X_test=test.drop(columns='income'); y_test=test['income']
numeric=X_train.select_dtypes(include='number').columns.tolist(); categorical=X_train.select_dtypes(exclude='number').columns.tolist()
preprocessor=ColumnTransformer([('numeric',Pipeline([('imputer',SimpleImputer(strategy='median')),('scaler',StandardScaler())]),numeric),('categorical',Pipeline([('imputer',SimpleImputer(strategy='most_frequent')),('encoder',OneHotEncoder(handle_unknown='ignore'))]),categorical)])
model=Pipeline([('preprocessor',preprocessor),('classifier',LogisticRegression(max_iter=1000,random_state=42))])
start=time.perf_counter(); model.fit(X_train,y_train); training_time=time.perf_counter()-start
start=time.perf_counter(); predictions=model.predict(X_test); inference_time=time.perf_counter()-start
probabilities=model.predict_proba(X_test)[:,1]
metrics=dict(model='LogisticRegression',environment=args.environment,accuracy=accuracy_score(y_test,predictions),precision=precision_score(y_test,predictions),recall=recall_score(y_test,predictions),f1=f1_score(y_test,predictions),roc_auc=roc_auc_score(y_test,probabilities),training_time_seconds=training_time,inference_time_seconds=inference_time,test_samples=len(test))
Path('models').mkdir(exist_ok=True); Path('results').mkdir(exist_ok=True)
joblib.dump(model,'models/baseline.joblib'); Path('results/baseline_metrics.json').write_text(json.dumps(metrics,indent=4)); print(json.dumps(metrics,indent=4))
