"""StockLab report importer. Run from project root. Optional --curves retrains trusted local deep_learning.py in a temporary copy. --no-ui skips server."""
import os, sys, hashlib, tempfile, shutil, runpy, threading, webbrowser, time
from pathlib import Path
from urllib.request import urlopen
os.environ['MLFLOW_DISABLE_AGENT_HINT']='1'
os.environ['MPLBACKEND']='Agg'
import mlflow
import pandas as pd
from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score, r2_score

root=Path(__file__).resolve().parent
if root.name=='src': root=root.parent
os.chdir(root)
db=Path('stocklab_tracking/experiments.db').resolve()
db.parent.mkdir(exist_ok=True)
uri='sqlite:///'+db.as_posix()
mlflow.set_tracking_uri(uri)
client=mlflow.MlflowClient()
name='StockLab'
exp=client.get_experiment_by_name(name)
eid=exp.experiment_id if exp else client.create_experiment(name,artifact_location=(db.parent/'artifacts').as_uri())

def log(label,metrics,params,paths,curves=None):
    paths=[Path(p) for p in paths if Path(p).is_file()]
    digest=hashlib.sha256(str((label,metrics,params,curves)).encode())
    for path in paths:
        digest.update(path.read_bytes())
    key=digest.hexdigest()
    if client.search_runs([eid],f"tags.snapshot = '{key}' AND attributes.status = 'FINISHED'"):
        print('Already tracked:',label)
        return
    with mlflow.start_run(experiment_id=eid,run_name=label,tags={'snapshot':key,'dataset':'synthetic'}):
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        for path in paths:
            mlflow.log_artifact(str(path))
        if curves:
            for i,(train,val) in enumerate(zip(*curves),1):
                mlflow.log_metrics({'train_loss':float(train),'validation_loss':float(val)},step=i)
    print('Logged:',label,metrics)

params={'Linear Regression':{},'Decision Tree':{'max_depth':8},
        'Random Forest':{'n_estimators':100,'min_samples_leaf':5},
        'Gradient Boosting':{'n_estimators':100,'learning_rate':0.05,'max_depth':3}}
for task,report,source in [('Demand','model_comparison','train_model'),('Stockout','classification_comparison','classification'),('Neural','deep_learning_comparison','deep_learning')]:
    path=Path('reports')/(report+'.csv')
    for row in pd.read_csv(path).to_dict('records'):
        model=row.pop('Model')
        split='test' if task=='Neural' else 'validation'
        metrics={split+'_'+k:float(v) for k,v in row.items()}
        config={'task':task,'model':model,'origin':'saved report','configuration':'original StockLab scripts'}
        files=[path,'src/'+source+'.py']
        if task=='Demand':
            config.update(params[model])
            if model=='Random Forest':
                p=pd.read_csv('data/predictions.csv')
                e=p.demand-p.predicted_demand
                base=(p.demand-p.lag_7).abs().mean()
                metrics.update(test_MAE=e.abs().mean(),test_RMSE=(e**2).mean()**.5,
                               test_R2=r2_score(p.demand,p.predicted_demand),baseline_MAE=base,
                               error_reduction_pct=100*(1-e.abs().mean()/base))
                files+=['data/predictions.csv','models/demand_model.pkl','models/features.pkl']
        elif task=='Stockout':
            config['threshold']=0.5
            if model=='Logistic Regression':
                config['max_iter']=1000
                p=pd.read_csv('data/stockout_predictions.csv')
                y,z=p.stockout,p.predicted_stockout
                metrics.update(test_Accuracy=(y==z).mean(),test_Precision=precision_score(y,z),
                               test_Recall=recall_score(y,z),test_F1=f1_score(y,z),
                               test_ROC_AUC=roc_auc_score(y,p.stockout_probability))
                files+=['data/stockout_predictions.csv','reports/classification_dashboard.png',
                        'models/stockout_model.pkl','models/stockout_features.pkl']
            else:config.update(n_estimators=200,min_samples_leaf=5)
        else:
            config.update(window=7,epochs=100,learning_rate=0.003)
            files+=['models/'+model+'.pth','reports/deep_learning_dashboard.png','data/deep_learning_predictions.csv']
        log(task+' | '+model,metrics,config,files)

if '--curves' in sys.argv:
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        for f in ['src/deep_learning.py','data/processed_sales.csv']:
            (work/f).parent.mkdir(exist_ok=True)
            shutil.copy(f,work/f)
        result=runpy.run_path(str(work/'src/deep_learning.py'),run_name='__main__')
        for net in ['cnn','rnn']:
            scores=result[net+'_result']
            log('Retrain | '+net.upper(),{'test_'+k:float(v) for k,v in scores.items() if k!='Model'},
                dict(origin='fresh training',window=7,epochs=100,learning_rate=0.003),
                [work/'models'/(net.upper()+'.pth'),work/'src/deep_learning.py'],
                (result[net+'_train'],result[net+'_val']))

print('StockLab tracking ready.',flush=True)
if '--no-ui' not in sys.argv:
    import subprocess
    url='http://127.0.0.1:5050'
    def open_dashboard():
        for _ in range(60):
            try:
                with urlopen(url,timeout=1):
                    webbrowser.open(url+'/#/experiments/'+str(eid))
                    return
            except OSError:
                time.sleep(1)
    threading.Thread(target=open_dashboard,daemon=True).start()
    print('Open',url,'and select StockLab. Ctrl+C stops this dashboard.',flush=True)
    subprocess.run([sys.executable,'-m','mlflow','server','--backend-store-uri',uri,
                    '--host','127.0.0.1','--port','5050','--workers','1'],check=True)
