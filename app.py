import itertools
import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title='廃熱マッチング', layout='wide')
st.markdown('''<style>.stApp{background:#f5f8fc} h1,h2,h3{color:#142d50} [data-testid="stMetric"]{background:white;padding:12px;border-radius:8px}</style>''', unsafe_allow_html=True)
st.title('廃熱マッチング・地域開発シミュレーション')
st.caption('東京ガス 新規事業構想デモ｜架空データ・概算モデル')
centers={'湾岸データセンター':(3000,45),'郊外データセンター':(1800,40)}
plots=[('A',0.35,0.25,4500),('B',-0.65,0.30,8000),('C',0.30,-0.85,12000),('D',-1.10,-0.65,6500),('E',1.35,0.55,10000)]
# demand kW, temperature C, area m2, equipment cost million yen, avoided heat yen/kWh
kinds={'温浴施設':(850,60,3500,90,12),'養殖施設':(550,28,5000,45,10),'農業用温室':(1000,35,7500,60,9)}
with st.sidebar:
    st.header('マッチング条件')
    center=st.selectbox('データセンター',list(centers))
    maxdist=st.slider('最大輸送距離（km）',0.3,2.0,1.5,0.1)
    budget=st.slider('設備投資予算（億円）',0.5,10.0,5.0,0.5)*100
    climate=st.selectbox('気候条件',['標準','寒冷','温暖'])
    run=st.button('マッチング実行',type='primary',use_container_width=True)
    st.caption('条件を変更したら再実行してください。')
heat,temp=centers[center]
factor={'標準':1,'寒冷':1.2,'温暖':0.8}[climate]

def optimize():
    options=[]
    for name,x,y,area in plots:
        d=abs(x)+abs(y) # road-aligned route
        candidates=[None]
        for kind,(q,t,a,c,price) in kinds.items():
            if a>area or d>maxdist: continue
            q=q*factor
            loss=1-math.exp(-0.06*d)
            hp=t>temp-3
            cop=3.5
            electricity=q/cop if hp else 0
            source=(q-electricity)/(1-loss)
            cost=c+65*d+(35 if hp else 0)
            saving=(q*price-electricity*22+source*2)*6000/1e6-cost*0.02
            candidates.append(dict(plot=name,kind=kind,x=x,y=y,d=d,q=q,source=source,loss=loss,cost=cost,saving=saving,hp=hp))
        options.append(candidates)
    results=[]
    for combo in itertools.product(*options):
        rows=[r for r in combo if r is not None]
        if not rows: continue
        cost=sum(r['cost'] for r in rows); source=sum(r['source'] for r in rows); saving=sum(r['saving'] for r in rows)
        if cost<=budget and source<=heat and saving>0:
            results.append(dict(rows=rows,cost=cost,source=source,saving=saving,payback=cost/saving))
    return sorted(results,key=lambda r:r['saving'],reverse=True)[:10]

key=(center,maxdist,budget,climate)
if run:
    st.session_state['results']=optimize(); st.session_state['condition']=key
    st.session_state.pop('plan',None)
results=st.session_state.get('results',[]) if st.session_state.get('condition')==key else []
if st.session_state.get('condition')==key and not results: st.warning('条件を満たすプランがありません。予算または距離を広げてください。')
plan=None
if results:
    plan=results[st.selectbox('表示する開発プラン',range(len(results)),format_func=lambda i:f"第{i+1}案｜年間削減 {results[i]['saving']:.1f} 百万円",key='plan')]
    cols=st.columns(4)
    for col,label,value in zip(cols,['廃熱利用率','年間コスト削減','初期投資','投資回収期間'],[f"{plan['source']/heat:.1%}",f"{plan['saving']:.1f} 百万円",f"{plan['cost']/100:.2f} 億円",f"{plan['payback']:.1f} 年"]): col.metric(label,value)
else:
    st.info('左側の条件を設定し、マッチング実行を押してください。')
left,right=st.columns([3,2])
selected={r['plot']:r for r in plan['rows']} if plan else {}
with left:
    st.subheader('地域開発マップ')
    fig=go.Figure()
    for r in selected.values():
        fig.add_trace(go.Scatter(x=[0,r['x'],r['x']],y=[0,0,r['y']],mode='lines',line=dict(color='#268bd2',width=5),hoverinfo='skip',showlegend=False))
    fig.add_trace(go.Scatter(x=[0],y=[0],mode='markers+text',marker=dict(size=52,symbol='square',color='#142d50'),text=['DC'],textfont=dict(color='white',size=16),textposition='middle center',hovertext=f'{center}<br>廃熱 {heat} kW / {temp} ℃',hoverinfo='text',name='建設決定済み'))
    for name,x,y,area in plots:
        r=selected.get(name)
        detail=f'区画 {name} / {area:,} m²'
        if r: detail+=f"<br>{r['kind']}<br>距離 {r['d']:.2f} km<br>熱損失 {r['loss']:.1%}<br>初期投資 {r['cost']:.1f} 百万円<br>年間削減 {r['saving']:.1f} 百万円"
        fig.add_trace(go.Scatter(x=[x],y=[y],mode='markers+text',marker=dict(size=46,symbol='square',color='#68b5e8' if r else '#d5dde6'),text=[name if r else '?'],textposition='middle center',hovertext=detail,hoverinfo='text',showlegend=False))
        fig.add_annotation(x=x,y=y,yshift=-35,text=r['kind'] if r else f'未開発区画 {name}',showarrow=False,font=dict(color='#142d50',size=13))
    fig.update_layout(height=500,margin=dict(l=10,r=10,t=10,b=10),plot_bgcolor='#edf3ed',paper_bgcolor='white',showlegend=False,xaxis=dict(range=[-1.65,1.9],title='km',dtick=.5,gridcolor='white'),yaxis=dict(range=[-1.35,1.15],title='km',dtick=.5,gridcolor='white',scaleanchor='x',scaleratio=1))
    st.plotly_chart(fig,use_container_width=True)
    st.caption('濃紺：建設決定済み　水色：誘致提案　灰色：未開発　青線：熱輸送配管')
with right:
    st.subheader('熱供給・需要施設')
    st.metric('供給可能廃熱',f'{heat:,} kW',f'{temp} ℃',delta_color='off')
    st.caption('冷却費削減単価：2 円/kWh（仮定）')
    st.dataframe(pd.DataFrame([{'施設':k,'需要 kW':round(v[0]*factor),'必要 ℃':v[1],'熱生成 円/kWh':v[4]} for k,v in kinds.items()]),hide_index=True,use_container_width=True)
    if selected:
        name=st.selectbox('施設の詳細',list(selected),format_func=lambda n:f"区画 {n}：{selected[n]['kind']}")
        r=selected[name]
        st.write(f"輸送距離：{r['d']:.2f} km ／ 熱損失：{r['loss']:.1%}")
        st.write(f"設備投資：{r['cost']:.1f} 百万円 ／ 年間削減：{r['saving']:.1f} 百万円")
        st.write('ヒートポンプ：'+('必要' if r['hp'] else '不要'))
if results:
    st.subheader('マッチング結果ランキング')
    st.dataframe(pd.DataFrame([{'順位':i+1,'施設の組み合わせ':' / '.join(r['plot']+':'+r['kind'] for r in p['rows']),'廃熱利用率':f"{p['source']/heat:.1%}",'年間削減（百万円）':round(p['saving'],1),'初期投資（億円）':round(p['cost']/100,2),'回収（年）':round(p['payback'],1)} for i,p in enumerate(results)]),hide_index=True,use_container_width=True)
with st.expander('計算モデル・前提条件'):
    st.write('各区画に施設を最大1つ配置する全探索。敷地面積、輸送距離、廃熱供給量、予算を制約とし、年間削減額を最大化します。年間稼働6,000時間、配管費65百万円/km、熱損失率1−exp(−0.06×距離km)、保守費は初期投資の年2%、ヒートポンプCOP3.5。電力単価22円/kWh。年間削減額は熱生成費・冷却費の回避額から電力費・保守費を差し引いたものです。土地・建物費、ポンプ動力、季節変動、配管共用効果は未考慮。地域全体の熱関連コストを対象とし、東京ガス単独の利益ではありません。')
