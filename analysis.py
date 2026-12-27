"""Zippto Night Owl: cleaning (pandas), the 12 questions (SQLite), experiment (scipy)."""
import json, sqlite3, numpy as np, pandas as pd
from scipy import stats

raw = pd.read_csv('data/orders.csv.gz')
stores = pd.read_csv('data/stores.csv'); cust = pd.read_csv('data/customers.csv')
exp = pd.read_csv('data/experiment_assignment.csv')
cost = json.load(open('data/cost_sheet.json'))
rider = pd.read_csv('data/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
LAUNCH = pd.Timestamp('2026-09-28')

# 1. timestamps: legacy_pos is UTC (ends in Z), app is already IST
d = raw.copy()
utc = d.created_at.str.endswith('Z')
t = pd.to_datetime(d.created_at.str.rstrip('Z').str.replace('T', ' '))
d['ts'] = t + pd.to_timedelta(np.where(utc, 330, 0), unit='min')
# 2. city spellings
alias = {'bombay':'Mumbai','mumbai':'Mumbai','bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru',
         'gurgaon':'Gurugram','gurugram':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
bad_city = (~d.city.isin(['Mumbai','Bengaluru','Gurugram','Hyderabad'])).sum()
d['city'] = d.city.str.strip().str.lower().map(alias); assert d.city.notna().all()
# 3. duplicates: same order_id (re-exported by the second system)
g = d.groupby('order_id')
conflicts = {c: int((g[c].nunique() > 1).sum()) for c in ['ts','status','gmv','discount','delivery_fee','store_id','customer_id']}
n0 = len(d); d = d.drop_duplicates('order_id'); dups = n0 - len(d)
# 4. test orders
tests = int(d.is_test.sum()); d = d[~d.is_test]
# 5. refunds (negative rows, id ends -R) attached to the original order
ref = d[d.status == 'REFUNDED']
amt = (-ref.gmv).groupby(ref.order_id.str.replace('-R', '')).sum()
o = d[d.status == 'DELIVERED'].copy()
o['refund'] = o.order_id.map(amt).fillna(0)
unmatched = len(set(amt.index) - set(o.order_id))

# features and margin
o['hour'] = o.ts.dt.hour
o['band'] = np.where(o.hour < 4, 'night', 'day')
o['since_launch'] = o.ts >= LAUNCH
o['week'] = ((o.ts.dt.normalize() - pd.Timestamp('2026-08-03')).dt.days // 7) + 1
o['on_time'] = (o.delivered_minutes <= o.promised_minutes).astype(int)
o['revenue'] = cost['gross_margin_on_goods'] * (o.gmv - o.discount) + o.delivery_fee
o['rider_cost'] = o.hour.map(rider)
o = o.merge(exp[['customer_id','experiment_group']], on='customer_id', how='left')

nights = pd.date_range(LAUNCH, o.ts.max().normalize())
en = stores[stores.night_enabled.astype(bool)]
rate = cost['night_store_cost_per_store_per_night_inr']
night = o.since_launch & (o.band == 'night')
# store cost per store-week (includes empty nights), spread over that store-week's night orders
wk = pd.Series(((nights - pd.Timestamp('2026-08-03')).days // 7) + 1).value_counts()
n_sw = o[night].groupby(['store_id','week']).size()
assert o[night].store_id.isin(en.store_id).all()
assert all((s, w) in n_sw.index for s in en.store_id for w in wk.index)
o['store_cost'] = 0.0
o.loc[night, 'store_cost'] = [rate * wk[w] / n_sw[(s, w)] for s, w in zip(o[night].store_id, o[night].week)]
o['margin'] = o.revenue - o.rider_cost - cost['packaging_cost_per_order'] - o.store_cost
store_night = o[night].groupby(['store_id', o[night].ts.dt.date]).size()
empty = len(en) * len(nights) - len(store_night)

con = sqlite3.connect(':memory:')
o.assign(ts=o.ts.astype(str)).to_sql('o', con, index=False)
exp.to_sql('e', con, index=False); con.execute('create table t(id)')
con.executemany('insert into t values (?)', [(c,) for c in raw[raw.is_test].customer_id.unique()])
S = "FROM o WHERE since_launch=1"
Q = {
 1: "SELECT COUNT(*) orders FROM o",
 2: f"SELECT city, ROUND(SUM(gmv-refund),2) net_gmv {S} GROUP BY city ORDER BY net_gmv DESC",
 3: f"SELECT ROUND(100.0*AVG(band='night'),2) night_share_pct {S}",
 4: f"SELECT band, ROUND(AVG(gmv),2) aov {S} GROUP BY band",
 5: f"SELECT band, ROUND(100.0*AVG(on_time),2) on_time_pct {S} GROUP BY band",
 6: f"SELECT band, ROUND(SUM(margin)/COUNT(*),2) cm_per_order {S} GROUP BY band",
 7: f"SELECT city, ROUND(AVG(margin),2) night_cm {S} AND band='night' GROUP BY city ORDER BY night_cm",
 8: f"SELECT ROUND(100.0*AVG(n>=2),2) repeat_pct FROM (SELECT customer_id, COUNT(*) n {S} AND band='night' GROUP BY customer_id)",
 9: f"SELECT band, ROUND(100.0*SUM(refund)/SUM(gmv),2) refund_pct {S} GROUP BY band",
}
A = {k: pd.read_sql(q, con) for k, q in Q.items()}
Q[10] = "raw rows - rows after drop_duplicates('order_id')  (pandas)"; A[10] = pd.DataFrame({'duplicates':[dups]})
Q[11] = "raw created_at ending in 'Z'  (pandas)"; A[11] = pd.DataFrame({'utc_rows':[int(utc.sum())]})
Q[12] = """SELECT e.experiment_group, COUNT(DISTINCT e.customer_id) users, COUNT(o.order_id) night_orders,
 1.0*COUNT(o.order_id)/COUNT(DISTINCT e.customer_id) per_user FROM e LEFT JOIN o ON o.customer_id=e.customer_id
 AND o.since_launch=1 AND o.band='night' GROUP BY 1"""
A[12] = pd.read_sql(Q[12], con)

# experiment: per assigned user
post = o[o.since_launch]; pre = o[~o.since_launch]
u = exp.set_index('customer_id').join(cust.set_index('customer_id'))
def add(name, s): u[name] = s.reindex(u.index).fillna(0)
pn = post[post.band == 'night']
add('night_orders', pn.groupby('customer_id').size()); u['converted'] = (u.night_orders > 0).astype(int)
add('all_orders', post.groupby('customer_id').size()); add('day_orders', post[post.band=='day'].groupby('customer_id').size())
add('margin_all', post.groupby('customer_id').margin.sum()); add('night_margin', pn.groupby('customer_id').margin.sum())
add('pre_orders', pre.groupby('customer_id').size()); add('pre_gmv', pre.groupby('customer_id').gmv.sum())
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
def compare(a, b, name):
    diff = a.mean() - b.mean(); se = np.sqrt(a.var()/len(a) + b.var()/len(b))
    return dict(metric=name, free=round(a.mean(),4), control=round(b.mean(),4), diff=round(diff,4),
                ci_low=round(diff-1.96*se,4), ci_high=round(diff+1.96*se,4),
                lift_pct=round(100*diff/abs(b.mean()),2), p=float(f'{stats.ttest_ind(a,b,equal_var=False).pvalue:.3g}'))
M = ['converted','night_orders','all_orders','day_orders','night_margin','margin_all']
effects = pd.DataFrame([compare(T[m], C[m], m) for m in M] +
    [compare(pn[pn.experiment_group=='free_delivery'].groupby('customer_id')[m].mean(),
             pn[pn.experiment_group=='control'].groupby('customer_id')[m].mean(), 'night_'+n) for m, n in [('gmv','aov'),('margin','cm_per_order')]])
balance = pd.DataFrame([compare(T[m], C[m], m) for m in ['pre_orders','pre_gmv']])
srm_p = stats.chisquare([len(T), len(C)]).pvalue
city_p = stats.chi2_contingency(pd.crosstab(u.experiment_group, u.city))[1]
weekly = pd.DataFrame([dict(week=w, **{k: v for k, v in compare(
    *[x.index.to_series().map(pn[pn.week==w].groupby('customer_id').size()).fillna(0) for x in (T, C)], 'night_orders').items() if k!='metric'})
    for w in sorted(wk.index)])
bands = o[o.since_launch].groupby('band')[['revenue','rider_cost','store_cost','margin','gmv','discount','delivery_fee','refund']].mean().round(2)
bands['packaging'] = cost['packaging_cost_per_order']
o['hour_band'] = pd.cut(o.hour, [-1,3,7,11,15,19,23], labels=['00-04','04-08','08-12','12-16','16-20','20-24'])
hb = o[o.since_launch].pivot_table(index='hour_band', columns='city', values='margin', aggfunc='mean', observed=True).round(2)
info = dict(raw=len(raw), utc=int(utc.sum()), bad_city=int(bad_city), dups=dups, tests=tests, conflicts=conflicts,
    refunds=len(ref), unmatched=unmatched, cancelled=int((d.status=='CANCELLED').sum()), clean=len(o),
    nights=len(nights), stores=len(en), empty=empty, last=str(o.ts.max()), srm_p=round(srm_p,3), city_p=round(city_p,3),
    free=len(T), control=len(C))
if __name__ == '__main__':
    keep = ['order_id','customer_id','city','store_id','ts','week','hour','band','since_launch','experiment_group',
            'gmv','refund','margin','on_time']
    o[keep].to_csv('data/orders_clean.csv.gz', index=False)
    for k in A: print(k, A[k].to_dict('records'))
    print(info); print(effects.to_string()); print(balance.to_string()); print(weekly.to_string()); print(bands.T); print(hb)
    print('night CM if refunds deducted', (post.margin - post.refund).groupby(post.band).mean().round(2).to_dict())
    print('fee by group/band', post.groupby(['experiment_group','band']).delivery_fee.mean().round(2).to_dict())
    print('promo', post.groupby(['band', post.promo_code.fillna('none')]).size().to_dict())
    print('without store cost', (post.margin+post.store_cost).groupby(post.band).mean().round(2).to_dict())
