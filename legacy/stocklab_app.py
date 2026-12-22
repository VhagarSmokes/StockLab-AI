"""Run from the StockLab project with streamlit run stocklab_app.py."""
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
st.set_page_config(page_title="StockLab | Inventory", layout="wide")
palette = ["#149F90", "#6487E8", "#DD8741", "#CD6591"]

st.markdown("""
<style>
.block-container{max-width:1480px;padding:3.9rem clamp(1rem,4vw,4.5rem) 4rem}
[data-testid="stSidebar"]{border-right:1px solid #8394a431}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1rem}
.brand{font-size:1.5rem;font-weight:720;letter-spacing:-.045em;display:flex;align-items:center;gap:10px}
.brand i{display:block;width:29px;height:29px;background:linear-gradient(135deg,#139e90 44%,transparent 44% 56%,#139e90 56%);border-radius:6px}
[data-testid="stSidebar"] [role="radiogroup"]{gap:3px}
[data-testid="stSidebar"] [role="radiogroup"] label{padding:8px 12px;border-radius:6px;width:100%;margin:0}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#8798a519}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#129e901f;box-shadow:inset 3px 0 #149f90}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p{font-weight:650}
[data-testid="stSidebar"] [role="radiogroup"] label>div:first-child:has(input){position:absolute;opacity:0}
[data-testid="stSidebar"] label:focus-within{outline:2px solid #149f90}
h1{font-size:clamp(1.8rem,3vw,2.3rem)!important;letter-spacing:-.04em;padding:0 0 .2rem!important}
h3{letter-spacing:-.02em;font-size:1.15rem!important;padding:.25rem 0!important}
[data-testid="stMetric"]{padding:14px 16px;border:1px solid #8394a43d;border-radius:9px;background:#8198a507}
[data-testid="stMetricValue"]{font-size:clamp(1.26rem,2vw,1.85rem);font-weight:630;letter-spacing:-.035em;font-variant-numeric:tabular-nums}
[data-testid="stMetricLabel"] p{font-size:.88rem;opacity:.84}
[data-testid="stChatMessage"]{border-radius:8px;padding:1rem}
@media(max-width:700px){.block-container{padding:4rem 1rem 3rem}}
</style>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def read_data(path, modified):
    return pd.read_csv(path)


def dataset(path):
    try:
        return read_data(path, path.stat().st_mtime_ns)
    except (OSError, ValueError) as exc:
        st.error(f"Could not open {path.name}. Check the file in {path.parent.name}/.")
        st.caption(str(exc))
        st.stop()


@st.cache_resource(show_spinner=False)
def read_model(path, modified):
    return joblib.load(path)


def load(name, script):
    path = MODELS / (name + ".pkl")
    try:
        return read_model(path, path.stat().st_mtime_ns)
    except Exception as exc:
        st.error(f"Rebuild {path.name} in the project environment.")
        st.code(f"./venv/Scripts/python.exe src/{script}.py")
        st.caption(str(exc))
        st.stop()


sales = dataset(DATA / "processed_sales.csv").sort_values(["store", "day"])
pages = ["Overview", "Demand forecast", "Inventory risk", "Model performance",
         "Deep learning", "Store segments", "Customer feedback", "Ask StockLab", "Business agent"]
with st.sidebar:
    st.markdown('<div class="brand"><i></i>StockLab</div>', unsafe_allow_html=True)
    st.caption("Inventory management")
    page = st.radio("Workspace", pages, label_visibility="collapsed")
    st.divider()
    st.markdown("**Simulated milk sales**")
    st.caption(f"{sales.store.nunique()} stores · {sales.city.nunique()} cities · {sales.day.nunique()} days")
    st.caption("Quantities are in packets. Each record covers one store for one day.")
st.title(page)


def metrics(*items):
    for box, (label, value) in zip(st.columns(len(items)), items):
        box.metric(label, value)


def chart(fig, height=325):
    fig.update_layout(height=height, margin=dict(t=12, l=6, b=10, r=14),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", title_text=""),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(size=13), separators=".,")
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="rgba(135,150,165,.18)", automargin=True, zeroline=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "scrollZoom": False})


def lines(frame, fields):
    labels = dict(demand="Demand", stock="Stock", predicted_demand="Forecast",
                  lag_7="Previous week", actual="Actual")
    fig = px.line(frame, x="day", y=fields, labels={"value":"Packets", "day":"Simulation day"},
                  color_discrete_sequence=palette, markers=len(frame) < 10)
    for trace in fig.data:
        trace.name = labels.get(trace.name, trace.name)
        trace.update(line_width=2.3, hovertemplate="%{y:,.1f}<extra>"+trace.name+"</extra>")
    fig.update_layout(hovermode="x unified")
    chart(fig)


def table(frame):
    st.dataframe(frame.round(3), hide_index=True, width="stretch")


def pick_store(frame):
    return st.selectbox("Store", sorted(frame.store.unique().tolist()),
        format_func=lambda n: f"Store {n}  ·  {sales.loc[sales.store == n,'city'].iloc[0]}")


def export(frame, name):
    st.download_button("Download CSV", frame.to_csv(index=False), name+".csv", "text/csv",
                       key="export_"+name, on_click="ignore")


def overview():
    cities = sorted(sales.city.unique())
    left, right = st.columns([3, 2])
    chosen = left.multiselect("Cities", cities, placeholder="All cities")
    period = right.selectbox("Period", ["All days", "Last 30 days", "Last 14 days", "Last 7 days"])
    days = sorted(sales.day.unique())
    if period != "All days":
        days = days[-int(period.split()[1]):]
    d = sales[sales.city.isin(chosen or cities) & sales.day.isin(days)]
    if d.empty:
        st.info("No records in this period. Choose another city or period.")
        return
    st.caption(f"Days {days[0]}–{days[-1]} · {d.store.nunique()} stores · {len(d):,} store-days")
    metrics(("Demand", f"{d.demand.sum():,}"), ("Unmet demand", f"{d.shortage.sum():,}"),
            ("Excess stock", f"{d.excess_stock.sum():,}"), ("Stockout rate", f"{d.stockout.mean():.2%}"))
    daily = d.groupby("day", as_index=False)[["demand", "stock"]].sum()
    by_store = d.groupby(["city","store"], as_index=False).agg(
        demand=("demand","sum"), shortage=("shortage","sum"), excess=("excess_stock","sum"),
        stockouts=("stockout","sum"), rate=("stockout","mean")).sort_values("shortage", ascending=False)
    left, right = st.columns([1.65, 1])
    with left, st.container(border=True):
        st.subheader("Demand and available stock")
        smooth = st.toggle("7-day moving average", value=False)
        if smooth:
            daily[["demand","stock"]] = daily[["demand","stock"]].rolling(7, min_periods=1).mean()
        lines(daily, ["demand", "stock"])
    with right, st.container(border=True):
        st.subheader("Largest shortages")
        st.caption("Up to six stores by unmet demand")
        top = by_store.head(6).copy()
        top["location"] = top.city + " · " + top.store.astype(str)
        fig = px.bar(top, x="shortage", y="location", orientation="h", text_auto=",.0f",
                     color_discrete_sequence=[palette[2]], labels={"location":"", "shortage":"Packets"})
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[0, max(1, top.shortage.max()*1.4)])
        fig.update_traces(textposition="outside", cliponaxis=False)
        chart(fig, 335)
    st.subheader("Store breakdown")
    st.caption("Stockout rate is the share of store-days when demand exceeded stock.")
    by_store["rate"] = by_store.rate.map("{:.2%}".format)
    table(by_store.rename(columns=dict(city="City", store="Store", demand="Demand",
        shortage="Unmet", excess="Excess", stockouts="Stockout days", rate="Stockout rate")))
    export(d, "sales_selection")
    with st.expander("City totals and promotion history"):
        totals = d.groupby("city", as_index=False)[["shortage","excess_stock"]].sum()
        chart(px.bar(totals, x="city", y=["shortage","excess_stock"], barmode="group",
                     labels={"value":"Packets","city":"City"}, color_discrete_sequence=palette))
        chart(px.box(d, x=d.promo.map({0:"Regular",1:"Promotion"}), y="demand",
                     labels={"x":"","demand":"Daily demand per store"}, color_discrete_sequence=palette))


def report_image(name):
    if (REPORTS/name).is_file():
        st.image(str(REPORTS/name))
    else:
        st.caption("Chart unavailable. The comparison table is shown above.")


def next_day():
    st.caption("Plan tomorrow’s stock using demand through the last recorded day.")
    first, second, third = st.columns(3)
    with first:
        store=pick_store(sales)
    h=sales[sales.store==store].sort_values('day')
    day=int(h.day.max())+1
    stock=second.number_input('Planned packets',0,10000,60,key=f'stock_{store}')
    with third:
        st.write("Promotion")
        promo=st.toggle('Promotion planned')
    if len(h)<7:
        st.warning("At least seven days of demand are required.")
        return
    st.caption(f"Day {day} • {'Weekend' if day%7>=5 else 'Weekday'} • Last seven days shown in the input details")
    row=dict(base=h.base.iloc[-1],promo=int(promo),weekend=int(day%7>=5),
             lag_1=h.demand.iloc[-1],lag_7=h.demand.iloc[-7],rolling_mean_7=h.demand.tail(7).mean())
    model=load('demand_model','train_model')
    qty=max(0,round(float(model.predict(pd.DataFrame([row])[load('features','train_model')])[0])))

    metrics(('Forecast',qty),('Planned',stock),('Gap to cover',max(0,qty-stock)),('Above forecast',max(0,stock-qty)))
    if (MODELS/'stockout_model.pkl').exists():
        classifier=load('stockout_model','classification')
        cols=load('stockout_features','classification')
        risk=classifier.predict_proba(pd.DataFrame([dict(row,stock=stock)])[cols])[0,1]
        st.info(f'Estimated stockout probability at {stock} packets · {risk:.1%}. Changing stock affects risk while demand stays fixed.')
    else:
        st.caption("Run src/classification.py to include stockout risk.")
    st.subheader('Last 30 days')
    lines(h.tail(30),['demand','stock'])
    with st.expander('Model inputs'):
        table(pd.DataFrame([row]))
        table(h.tail(7)[['day','demand']])

def chat(agent):
    key='agent' if agent else 'rag'
    state=st.session_state
    log=state.setdefault(key+'_log',[])
    st.caption("Uses the full dataset. Follow-up questions can refer to recent calculations." if agent else
               "Searches saved reports across all stores. Include the full question each time.")
    suggested = None
    if log and st.button("Clear conversation"):
        log.clear()
        state.pop(key,None)
        st.rerun()
    if not log:
        prompts = [
            "Rank the top five stores by demand.",
            "Calculate inventory cost at ₹30 per unmet packet and ₹10 per excess packet."
        ] if agent else [
            "What are total demand and the stockout rate across all stores?",
            "How does the demand forecast compare with the baseline?"
        ]
        for column, prompt in zip(st.columns(2), prompts):
            if column.button(prompt, width="stretch"):
                suggested = prompt
    def show(answer,details):
        with st.chat_message('assistant', avatar=':material/analytics:'):
            st.write(answer)
            with st.expander('Tool results' if agent else 'Retrieved documents'):
                if not details:
                    st.warning('No calculation ran. Verify numerical claims.' if agent else 'No matching sources returned.')
                for obj in details:
                    if agent:
                        st.write(obj['tool'])
                        st.json(obj)
                    else:
                        st.caption(f"Source {obj['id']} • similarity {obj['score']:.3f}")
                        st.text(obj['document'])
    for q,a,details in log:
        st.chat_message('user', avatar=':material/person:').write(q)
        show(a,details)
    question=st.chat_input('Ask about inventory or demand') or suggested
    if question:
        st.chat_message('user', avatar=':material/person:').write(question)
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
            st.error("Could not complete the request. Check that Ollama is running and the local models are installed.")
            with st.expander("Connection details"):
                st.text(str(error))
                st.code("ollama list")
        else:
            st.rerun()


if page=='Overview':
    overview()
elif page=='Demand forecast':
    next_day()
elif page=='Inventory risk':
    risk=dataset(DATA/'stockout_predictions.csv')
    st.caption('Test days 150–179 • probabilities reflect historical stock levels')
    threshold=st.slider('Alert threshold (%)',5,95,50,5)/100
    flags=risk.stockout_probability>=threshold
    actual=risk.stockout.eq(1)
    metrics(('Alerts',int(flags.sum())),('Missed stockouts',int((actual & ~flags).sum())),
            ('False alarms',int((flags & ~actual).sum())),('Recall',f'{flags[actual].mean():.1%}'))
    with st.expander('Review flagged store-days'):
        alerts=risk[flags].sort_values('stockout_probability',ascending=False)[['store','city','day','stock','demand','stockout_probability','stockout']]
        if alerts.empty:
            st.caption("No alerts at this threshold.")
        else:
            table(alerts)
            export(alerts, "stockout_alerts")
    st.divider()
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
    pred=dataset(DATA/'predictions.csv')
    buffer=st.slider('Extra units per store',-10,25,0)
    def cost(stock):
        gap=pred.demand-stock
        return gap.clip(lower=0)*loss+(-gap).clip(lower=0)*waste
    pred['proposal']=(pred.predicted_demand.round()+buffer).clip(lower=0)
    pred['original_cost']=cost(pred.stock)
    pred['proposed_cost']=cost(pred.proposal)
    old,new=pred.original_cost.sum(),pred.proposed_cost.sum()
    metrics(('Original',f'₹{old:,}'),('Proposed',f'₹{new:,.0f}'),('Savings' if old>=new else 'Additional cost',f'₹{abs(old-new):,.0f}'))
    daily=pred.groupby('day',as_index=False)[['original_cost','proposed_cost']].sum()
    daily.columns=['day','Original','Proposed']
    chart(px.line(daily,x='day',y=['Original','Proposed'],color_discrete_sequence=palette,
                  labels={'value':'Daily cost (₹)','day':'Simulation day'}).update_layout(hovermode='x unified'))
    export(pred,'policy_replay')
elif page=='Model performance':
    p=dataset(DATA/'predictions.csv')
    r=dataset(DATA/'stockout_predictions.csv')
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
    table(dataset(REPORTS/'model_comparison.csv'))
    st.caption('Stockout classification • highest ROC AUC wins')
    table(dataset(REPORTS/'classification_comparison.csv'))
    with st.expander('Confusion matrix and ROC curve'):
        report_image('classification_dashboard.png')
    export(p,'forecasts')
elif page=='Deep learning':
    st.caption('Held-out predictions • CNN and RNN use seven days of demand. Random Forest also knows planned promotions, weekend and store baseline.')
    d=dataset(DATA/'deep_learning_predictions.csv')
    f=dataset(DATA/'predictions.csv')
    d=d.merge(f[['store','day','predicted_demand']],on=['store','day'],validate='one_to_one').rename(columns={'predicted_demand':'Random Forest'})
    store=pick_store(d)
    lines(d[d.store==store].sort_values('day'),['actual','CNN','RNN','Random Forest'])
    st.subheader('Mean absolute error across all stores')
    metrics(*[(name,f"{(d.actual-d[name]).abs().mean():.2f}") for name in ['CNN','RNN','Random Forest']])
    st.subheader('Neural network results')
    table(dataset(REPORTS/'deep_learning_comparison.csv'))
    with st.expander('Learning curves and Store 1 replay'):
        report_image('deep_learning_dashboard.png')
    export(d,'neural_comparison')
elif page=='Store segments':
    c=dataset(DATA/'store_clusters.csv')
    c['cluster']=c.cluster.astype(str)
    st.caption('K-Means • 12 stores profiled on days 0–149 • PCA axes summarize five standardized features')
    chart(px.scatter(c,x='PC1',y='PC2',size='avg_demand',color='cluster',text='store',
                     hover_data=['shortage_rate','avg_stock'],color_discrete_sequence=palette))
    table(c)
    export(c,'store_segments')
    st.subheader('Isolation Forest • last 30 days')
    a=dataset(DATA/'anomaly_predictions.csv')
    a['status']=np.where(a.anomaly==-1,'Review','Typical')
    flagged=a[a.anomaly==-1].sort_values('anomaly_score')
    st.caption(f'{len(flagged)} of {len(a)} observations flagged for review. Unusual observations can be legitimate.')
    chart(px.scatter(a,x='stock',y='demand',color='status',hover_data=['store','day','city'],
                     color_discrete_map={'Typical':palette[0],'Review':palette[2]}))
    table(flagged)
    export(flagged,'flagged_records')
elif page=='Customer feedback':
    st.caption('TF-IDF + logistic regression • small handcrafted English dataset • mixed opinions can be ambiguous')
    review=st.text_area('Review','The product was good but delivery was terrible',max_chars=4000)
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
    table(dataset(REPORTS/'sentiment_results.csv'))
else:
    chat(page=='Business agent')
