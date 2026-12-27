import pandas as pd, streamlit as st
st.set_page_config(page_title='Zippto Night Owl', layout='wide')

@st.cache_data
def load():
    return pd.read_csv('data/orders_clean.csv.gz', parse_dates=['ts'])
d = load()
st.title('Zippto Night Owl: do late-night orders make money?')
f = d
s = st.sidebar
since = s.checkbox('Only since night launch (28 Sep)', True)
if since: f = f[f.since_launch]
for col, label in [('city','City'), ('band','Hour band'), ('week','Week'), ('experiment_group','Experiment group')]:
    pick = s.multiselect(label, sorted(d[col].dropna().unique()))
    if pick: f = f[f[col].isin(pick)]
if f.empty:
    st.warning('No orders match these filters.'); st.stop()

n = f.groupby('customer_id').size()
k = st.columns(6)
k[0].metric('Orders', f'{len(f):,}')
k[1].metric('GMV (Rs)', f'{f.gmv.sum()/1e6:.1f} M')
k[2].metric('AOV (Rs)', f'{f.gmv.mean():.0f}')
k[3].metric('Margin / order (Rs)', f'{f.margin.mean():.2f}')
k[4].metric('Repeat rate', f'{(n >= 2).mean():.1%}')
k[5].metric('On-time', f'{f.on_time.mean():.1%}')
st.caption('Repeat rate = customers with 2+ orders within the current filters. Margin includes night store cost per store-week.')

st.subheader('Weekly margin per order (Rs)')
st.line_chart(f.pivot_table(index='week', columns='band', values='margin', aggfunc='mean'))
a, b = st.columns(2)
a.subheader('Weekly orders'); a.bar_chart(f.groupby('week').size())
b.subheader('Margin per order by city'); b.bar_chart(f.groupby('city').margin.mean())
st.subheader('Margin per order by hour of day')
st.bar_chart(f.groupby('hour').margin.mean())

def summary(x, by):
    return x.groupby(by).agg(orders=('order_id','size'), gmv=('gmv','sum'), aov=('gmv','mean'),
                             margin_per_order=('margin','mean'), on_time=('on_time','mean')).round(2)
st.subheader('Drill down: city, store, orders')
st.dataframe(summary(f, 'city'), use_container_width=True)
city = st.selectbox('City', sorted(f.city.unique()))
c = f[f.city == city]
st.dataframe(summary(c, 'store_id'), use_container_width=True)
store = st.selectbox('Store', sorted(c.store_id.unique()))
st.dataframe(c[c.store_id == store].sort_values('ts', ascending=False).head(500), use_container_width=True)
