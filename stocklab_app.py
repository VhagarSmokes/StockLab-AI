"""StockLab | run from the project root with streamlit run stocklab_app.py."""
from pathlib import Path
import re
import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parent
DATA, MODELS, REPORTS = [ROOT / p for p in ('data', 'models', 'reports')]
st.set_page_config(page_title='StockLab • Retail intelligence', page_icon='◩', layout='wide')
st.markdown("""<style>
.block-container{max-width:1390px;padding-top:3.2rem}
[data-testid="stMetric"]{border:1px solid #8fa5b44d;border-radius:14px;padding:14px 17px;background:#658aa00a}
[data-testid="stMetricValue"]{font-size:clamp(1.35rem,2.2vw,2rem);font-weight:650}
[data-testid="stSidebar"]{border-right:1px solid #8fa5b435}
h1{letter-spacing:-.035em} h3{letter-spacing:-.02em}
.kicker{font-size:12px;color:#139e8b;font-weight:750;letter-spacing:.15em}
</style>""", unsafe_allow_html=True)
pages = ['Overview','Demand forecast','Inventory risk','Model performance','Deep learning',
         'Store segments','Customer feedback','AI Copilot','Business agent']
sales = pd.read_csv(DATA/'processed_sales.csv').sort_values(['store','day'])
with st.sidebar:
    st.title('◩ StockLab')
    st.caption('RETAIL INTELLIGENCE   /   01')
    page = st.radio('Workspace', pages, label_visibility='collapsed')
    st.divider()
    st.caption(f"Simulated milk demand • {sales.store.nunique()} stores • {sales.day.nunique()} days")
    st.caption('Forecasts use observations available through the preceding day.')
st.markdown(f'<div class="kicker">STOCKLAB &nbsp; / &nbsp; 0{pages.index(page)+1} &nbsp; / &nbsp; SIMULATION</div>',unsafe_allow_html=True)
st.title(page)
palette = ['#0eaf98','#7886f9','#ed884a','#e35c87']

def metrics(*items):
    for box,(label,value) in zip(st.columns(len(items)),items):
        box.metric(label,value)

def chart(fig):
    fig.update_layout(height=340,margin=dict(t=15,l=8,b=12,r=14),legend=dict(
        orientation='h',y=1.02,yanchor='bottom',title_text=''))
    st.plotly_chart(fig,width="stretch")

def lines(frame,fields):
    fig=px.line(frame,x='day',y=fields,labels={'value':'Milk packets','day':'Simulation day'},
                color_discrete_sequence=palette)
    fig.update_layout(hovermode='x unified')
    chart(fig)

def table(frame):
    st.dataframe(frame.round(3),hide_index=True,width="stretch")

def pick_store(frame):
    return st.selectbox('Store', sorted(frame.store.unique().tolist()),
        format_func=lambda n:f"{n}  ·  {sales.loc[sales.store==n,'city'].iloc[0]}")

def load(name,script):
    path=MODELS/(name+'.pkl')
    if not path.exists():
        st.warning(f'Missing {path.name}. Rebuild locally from the project terminal.')
        st.code(f'./venv/Scripts/python.exe src/{script}.py')
        st.stop()
    return joblib.load(path)

def export(frame,name):
    st.download_button('Download CSV',frame.to_csv(index=False),name+'.csv','text/csv')

def next_day():
    store=pick_store(sales)
    h=sales[sales.store==store].sort_values('day')
    day=int(h.day.max())+1
    promo=st.toggle('Promotion planned')
    st.caption(f"Day {day} • {'Weekend' if day%7>=5 else 'Weekday'} • Last seven days shown in the input details")
    row=dict(base=h.base.iloc[-1],promo=int(promo),weekend=int(day%7>=5),
             lag_1=h.demand.iloc[-1],lag_7=h.demand.iloc[-7],rolling_mean_7=h.demand.tail(7).mean())
    model=load('demand_model','train_model')
    qty=max(0,round(float(model.predict(pd.DataFrame([row])[load('features','train_model')])[0])))
    stock=st.number_input('Planned packets',0,10000,60,key=f'stock_{store}')
    metrics(('Forecast',qty),('Planned',stock),('Gap to cover',max(0,qty-stock)),('Above forecast',max(0,stock-qty)))
    if (MODELS/'stockout_model.pkl').exists():
        classifier=load('stockout_model','classification')
        cols=load('stockout_features','classification')
        risk=classifier.predict_proba(pd.DataFrame([dict(row,stock=stock)])[cols])[0,1]
        st.info(f'Estimated stockout probability at {stock} packets · {risk:.1%}. Changing stock affects risk while demand stays fixed.')
    st.subheader('Last 30 days')
    lines(h.tail(30),['demand','stock'])
    with st.expander('Model inputs'):
        table(pd.DataFrame([row]))
        table(h.tail(7)[['day','demand']])

def chat(agent):
    key='agent' if agent else 'rag'
    state=st.session_state
    log=state.setdefault(key+'_log',[])
    st.caption('Local Qwen • '+('Five calculation tools • remembers four turns in this session' if agent else
               'Searches knowledge_base.json • ask each question in full'))
    st.info('Try “Calculate costs at ₹30 per shortage and ₹10 per excess unit.”' if agent else
            'Try “What is the total demand and stockout rate across all stores?”')
    if st.button('Clear conversation'):
        log.clear()
        state.pop(key,None)
    def show(answer,details):
        with st.chat_message('assistant'):
            st.write(answer)
            with st.expander('Tool results' if agent else 'Retrieved documents'):
                if not details:
                    st.warning('No calculation tool ran. Check any numerical claims.')
                for obj in details:
                    if agent:
                        st.write(obj['tool'])
                        st.json(obj)
                    else:
                        st.caption(f"Source {obj['id']} • similarity {obj['score']:.3f}")
                        st.text(obj['document'])
    for q,a,details in log:
        st.chat_message('user').write(q)
        show(a,details)
    question=st.chat_input('Ask about the simulated business')
    if question:
        st.chat_message('user').write(question)
        try:
            with st.spinner('Checking the data…'):
                if agent:
                    from src.ai_agent import StockLabAgent
                    if key not in state:
                        state[key]=StockLabAgent()
                else:
                    from src.rag_engine import StockLabRAG
                    stamp=(DATA/'knowledge_base.json').stat().st_mtime_ns
                    if key not in state or state.get('kb_time')!=stamp:
                        state[key]=StockLabRAG()
                        state.kb_time=stamp
                a,details=state[key].ask(question)
            log.append((question,a,details))
            show(a,details)
        except Exception as error:
            st.error(f'Check Ollama and the project environment. {error}')

if page=='Overview':
    city=st.multiselect('Cities',sorted(sales.city.unique()),default=sorted(sales.city.unique()))
    if not city:
        st.info('Choose a city to begin.')
        st.stop()
    d=sales[sales.city.isin(city)]
    metrics(('Demand',f'{d.demand.sum():,}'),('Unmet units',f'{d.shortage.sum():,}'),
            ('Unused units',f'{d.excess_stock.sum():,}'),('Stockout rate',f'{d.stockout.mean():.2%}'))
    totals=d.groupby('city',as_index=False)[['demand','shortage','excess_stock']].sum().sort_values('shortage',ascending=False)
    top=totals.iloc[0]
    st.info(f"{top.city} accounts for {top.shortage:,} unmet units in this selection. Check individual stores before moving stock.")
    st.subheader('Daily demand and supply')
    lines(d.groupby('day',as_index=False)[['demand','stock']].sum(),['demand','stock'])
    left,right=st.columns(2)
    with left:
        st.subheader('Inventory gaps by city')
        chart(px.bar(totals,x='city',y=['shortage','excess_stock'],barmode='group',color_discrete_sequence=palette))
    with right:
        st.subheader('Daily store demand by promotion')
        chart(px.box(d,x=d.promo.map({0:'Regular',1:'Promotion'}),y='demand',labels={'x':''},color_discrete_sequence=palette))
    export(d,'city_selection')
elif page=='Demand forecast':
    next_day()
elif page=='Inventory risk':
    risk=pd.read_csv(DATA/'stockout_predictions.csv')
    st.caption('Test days 150–179 • probabilities reflect historical stock levels')
    threshold=st.slider('Flag stockout risk at or above',0.05,0.95,0.5,0.05)
    flags=risk.stockout_probability>=threshold
    actual=risk.stockout.eq(1)
    metrics(('Alerts',int(flags.sum())),('Missed stockouts',int((actual & ~flags).sum())),
            ('False alarms',int((flags & ~actual).sum())),('Recall',f'{flags[actual].mean():.1%}'))
    with st.expander('Review flagged store-days'):
        table(risk[flags].sort_values('stockout_probability',ascending=False)[['store','city','day','stock','demand','stockout_probability','stockout']])
    st.subheader('Inventory cost simulator')
    st.caption('All 180 days • assumed penalties in rupees per packet. These are simulated costs.')
    a,b=st.columns(2)
    loss=a.number_input('Unmet unit cost',0,10000,30)
    waste=b.number_input('Unused unit cost',0,10000,10)
    u=sales.shortage.sum()*loss
    v=sales.excess_stock.sum()*waste
    metrics(('Shortage cost',f'₹{u:,}'),('Excess cost',f'₹{v:,}'),('Total cost',f'₹{u+v:,}'))
    st.subheader('Replay the forecast policy')
    st.caption('Final 30 days only • each store starts fresh daily. Buffer chosen here is exploratory.')
    pred=pd.read_csv(DATA/'predictions.csv')
    buffer=st.slider('Extra units per store',-10,25,0)
    def cost(stock):
        gap=pred.demand-stock
        return gap.clip(lower=0)*loss+(-gap).clip(lower=0)*waste
    pred['proposal']=(pred.predicted_demand.round()+buffer).clip(lower=0)
    pred['original_cost']=cost(pred.stock)
    pred['proposed_cost']=cost(pred.proposal)
    old,new=pred.original_cost.sum(),pred.proposed_cost.sum()
    metrics(('Original',f'₹{old:,}'),('Proposed',f'₹{new:,.0f}'),('Cost reduction',f'₹{old-new:,.0f}'))
    export(pred,'policy_replay')
elif page=='Model performance':
    p=pd.read_csv(DATA/'predictions.csv')
    r=pd.read_csv(DATA/'stockout_predictions.csv')
    e=p.demand-p.predicted_demand
    base=(p.demand-p.lag_7).abs().mean()
    st.subheader('Held-out performance • days 150–179')
    metrics(('Forecast MAE',f'{e.abs().mean():.3f}'),('RMSE',f'{np.sqrt((e**2).mean()):.3f}'),
            ('MAE reduction vs lag 7',f'{1-e.abs().mean()/base:.2%}'),
            ('Stockout ROC AUC',f'{roc_auc_score(r.stockout,r.stockout_probability):.4f}'))
    store=pick_store(p)
    lines(p[p.store==store].sort_values('day'),['demand','predicted_demand','lag_7'])
    st.subheader('Model selection • validation days 120–149')
    st.caption('Forecasting • lowest MAE wins')
    table(pd.read_csv(REPORTS/'model_comparison.csv'))
    st.caption('Stockout classification • highest ROC AUC wins')
    table(pd.read_csv(REPORTS/'classification_comparison.csv'))
    with st.expander('Confusion matrix and ROC curve'):
        st.image(str(REPORTS/'classification_dashboard.png'))
    export(p,'forecasts')
elif page=='Deep learning':
    st.caption('Held-out predictions • CNN and RNN use seven days of demand. Random Forest also knows planned promotions, weekend and store baseline.')
    d=pd.read_csv(DATA/'deep_learning_predictions.csv')
    f=pd.read_csv(DATA/'predictions.csv')
    d=d.merge(f[['store','day','predicted_demand']],on=['store','day'],validate='one_to_one').rename(columns={'predicted_demand':'Random Forest'})
    store=pick_store(d)
    lines(d[d.store==store].sort_values('day'),['actual','CNN','RNN','Random Forest'])
    st.subheader('Neural networks • all stores')
    table(pd.read_csv(REPORTS/'deep_learning_comparison.csv'))
    with st.expander('Learning curves and Store 1 replay'):
        st.image(str(REPORTS/'deep_learning_dashboard.png'))
    export(d,'neural_comparison')
elif page=='Store segments':
    c=pd.read_csv(DATA/'store_clusters.csv')
    c['cluster']=c.cluster.astype(str)
    st.caption('K-Means • 12 stores profiled on days 0–149 • PCA axes summarize five standardized features')
    chart(px.scatter(c,x='PC1',y='PC2',size='avg_demand',color='cluster',text='store',
                     hover_data=['shortage_rate','avg_stock'],color_discrete_sequence=palette))
    table(c)
    st.subheader('Isolation Forest • last 30 days')
    a=pd.read_csv(DATA/'anomaly_predictions.csv')
    a['status']=np.where(a.anomaly==-1,'Review','Typical')
    flagged=a[a.anomaly==-1].sort_values('anomaly_score')
    st.caption(f'{len(flagged)} of {len(a)} observations flagged for review. Unusual observations can be legitimate.')
    chart(px.scatter(a,x='stock',y='demand',color='status',hover_data=['store','day','city'],
                     color_discrete_map={'Typical':palette[0],'Review':palette[2]}))
    table(flagged)
    export(flagged,'flagged_records')
elif page=='Customer feedback':
    st.caption('TF-IDF + logistic regression • small handcrafted English dataset • mixed opinions can be ambiguous')
    review=st.text_area('Review','The product was good but delivery was terrible')
    if st.button('Analyse review'):
        pipeline=load('sentiment_model','nlp')
        clean=' '.join(re.sub(r'[^a-z0-9\s]',' ',review.lower()).split())
        if pipeline.named_steps['tfidf'].transform([clean]).nnz:
            probs=pipeline.predict_proba([clean])[0]
            st.subheader(f'Predicted sentiment · {pipeline.classes_[probs.argmax()]}')
            metrics(*[(label,f'{prob:.1%}') for label,prob in zip(pipeline.classes_,probs)])
        else:
            st.warning('No recognized words. Try a longer English review.')
    st.subheader('Illustrative test examples')
    table(pd.read_csv(REPORTS/'sentiment_results.csv'))
else:
    chat(page=='Business agent')
