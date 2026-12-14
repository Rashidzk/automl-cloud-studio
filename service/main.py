import json, os, subprocess, sys, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

app=FastAPI(title='AutoML Cloud Studio',version='1.1.0')
STATIC=Path(__file__).parent/'static'
app.mount('/static',StaticFiles(directory=STATIC),name='static')
ROOT=Path(os.environ.get('ARTIFACT_DIR','artifacts')).resolve(); ROOT.mkdir(parents=True,exist_ok=True)
CPUS=min(4,int(os.environ.get('TRAINING_CPUS','4')),os.cpu_count() or 1)
executor=ThreadPoolExecutor(max_workers=1)

def save_status(path,state,**extra):
    tmp=path/'status.tmp'; tmp.write_text(json.dumps(dict(job_id=path.name,status=state,**extra))); tmp.replace(path/'status.json')
def read_status(path): return json.loads((path/'status.json').read_text())
def get_job_dir(job_id):
    try: path=ROOT/str(uuid.UUID(job_id))
    except ValueError: raise HTTPException(400,'Invalid job ID')
    if not (path/'status.json').is_file(): raise HTTPException(404,'Job not found')
    return path
for path in ROOT.iterdir():
    if (path/'status.json').is_file() and read_status(path)['status'] in ('queued','running'): save_status(path,'failed',error='Service restarted during training')
def run_training(path,target,budget):
    save_status(path,'running')
    try:
        with (path/'training.log').open('w') as log:
            subprocess.run([sys.executable,'-m','service.worker','--job-dir',str(path),'--target',target,'--time-limit',str(budget),'--cpus',str(CPUS)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=budget+180)
        save_status(path,'completed')
    except Exception as exc: save_status(path,'failed',error=str(exc))
@app.get('/',include_in_schema=False)
def home(): return FileResponse(STATIC/'index.html')
@app.get('/health')
def health(): return dict(status='healthy',framework='AutoGluon',training_cpus=CPUS)
@app.post('/train',status_code=202)
def train(file:UploadFile=File(...),target:str=Form(...),time_limit:int=Form(60,ge=10,le=300)):
    content=file.file.read(20*1024*1024+1)
    if len(content)>20*1024*1024: raise HTTPException(413,'Maximum CSV size is 20 MiB')
    if not content: raise HTTPException(400,'Empty file')
    path=ROOT/str(uuid.uuid4()); path.mkdir(); dataset=path/'dataset.csv'; dataset.write_bytes(content)
    try:
        if target not in pd.read_csv(dataset,nrows=0).columns: raise ValueError('Target column not found')
    except Exception as exc:
        dataset.unlink(); path.rmdir(); raise HTTPException(400,str(exc))
    save_status(path,'queued'); executor.submit(run_training,path,target,time_limit)
    return dict(job_id=path.name,status='queued',status_url=f'/jobs/{path.name}')
@app.get('/jobs/{job_id}')
def job_status(job_id:str): return read_status(get_job_dir(job_id))
@app.get('/models')
def models(): return {'models':[dict(model_id=p.name,metrics_url=f'/models/{p.name}/metrics') for p in sorted(ROOT.iterdir()) if (p/'status.json').is_file() and read_status(p)['status']=='completed']}
def ready(job_id):
    path=get_job_dir(job_id)
    if read_status(path)['status']!='completed': raise HTTPException(409,'Model is not ready')
    return path
@app.get('/models/{job_id}/metrics')
def metrics(job_id:str): return json.loads((ready(job_id)/'metrics.json').read_text())
class PredictionRequest(BaseModel): rows:list[dict]
@app.post('/predict/{job_id}')
def predict(job_id:str,request:PredictionRequest):
    from autogluon.tabular import TabularPredictor
    path=ready(job_id)
    if not 1<=len(request.rows)<=1000: raise HTTPException(400,'Provide 1 to 1000 rows')
    predictor=TabularPredictor.load(str(path/'model')); df=pd.DataFrame(request.rows)
    missing=[f for f in predictor.features() if f not in df]
    if missing: raise HTTPException(400,{'missing_features':missing})
    try: return jsonable_encoder(dict(predictions=predictor.predict(df).tolist(),probabilities=predictor.predict_proba(df).to_dict(orient='records')))
    except Exception as exc: raise HTTPException(400,str(exc))
