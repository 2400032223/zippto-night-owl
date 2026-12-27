from analysis import *
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
ss = getSampleStyleSheet(); S_ = []
def H(x): S_.append(Paragraph(x, ss['Heading2']))
def P(x): S_.append(Paragraph(x, ss['BodyText']))
def tbl(rows, w=None):
    cell = ss['BodyText'].clone('c', fontSize=7.5, leading=9)
    S_.append(Table([[Paragraph(str(v), cell) for v in r] for r in rows], colWidths=w, repeatRows=1,
        style=[('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')]))
def df(x): tbl([list(x.columns)] + x.values.tolist())

H('CFO memo: should Zippto keep delivering from midnight to 4 AM?')
P('<b>Decision:</b> Do not continue nights in their current form. 1) End free night delivery and charge the Rs 25 fee to all. '
  '2) Keep nights in Bengaluru and Mumbai on a 4-week test with a break-even target. 3) Cut back or merge night stores in Hyderabad and Gurugram, and stop if they do not improve in 4 weeks.')
P('<b>Evidence</b>')
P('1. Since launch a night order earns <b>Rs -21.52</b> against <b>Rs 97.17</b> in the day. Before store cost it earns Rs 48.71, so volume per store is the problem: '
  'break-even needs about 47 orders per store-night, against about 33 now (at current mix).')
P('2. The loss is concentrated: per night order Hyderabad Rs -52.14, Gurugram Rs -50.65, Mumbai Rs -9.41, Bengaluru Rs -1.77.')
P('3. Free delivery raised night orders per user 14.85%, but the lift faded from 37% in week 9 to 0% in week 16. It did not significantly raise conversion or day orders, '
  'and it cut margin per user by Rs 14.02 over 8 weeks (95% CI Rs 7.79 to 20.24).')
P('<b>Risks</b>')
P('Night orders may be part of why some users stay; we did not test nights against no nights. Only 8 weeks of data, so the long-run habit is unknown. '
  'Removing free delivery may upset users who had it. Even control users (paying the fee) average Rs -8.53 per night order, so ending free delivery alone is not enough. '
  'Refunds are higher at night (2.72% vs 1.81%); deducting them in full would make night margin Rs -34.44.')
S_.append(PageBreak())

H('M1. Data quality')
tbl([['Issue','Rows affected','Fix'],
 ['UTC timestamps (legacy_pos) mixed with IST (app)', f"{info['utc']:,}", 'Added 5 h 30 min to UTC rows before defining night'],
 ['Non-standard city spellings', f"{info['bad_city']:,}", 'Mapped to 4 cities'],
 ['Duplicate order rows (same order_id)', f"{info['dups']:,}", 'Kept one; time, status and amounts agree across copies'],
 ['Test orders (is_test), after de-duplication', f"{info['tests']:,}", 'Removed'],
 ['Refunds as negative rows (id ends -R)', f"{info['refunds']:,}", 'Attached to the original order; not counted as orders'],
 ['Cancelled orders', f"{info['cancelled']:,}", 'Excluded']], [190,70,200])
P(f"Before: {info['raw']:,} raw rows. After: {info['clean']:,} delivered orders.")

H('M2. Unit economics since launch (Rs per order)')
P('Margin = 22% x (GMV - discount) + delivery fee - rider - packaging (7) - night store cost. Store cost is Rs 2,300 x 16 night stores x 56 nights. '
  'Refunds are not deducted, following the cost sheet formula.')
b = bands.T; tbl([['Line','Day','Night']] + [[i, r['day'], r['night']] for i, r in b.iterrows()])
S_.append(Spacer(1,8)); P('Margin per order by hour band and city:')
tbl([['Hour band'] + list(hb.columns)] + [[i] + r.tolist() for i, r in hb.iterrows()])
P('<b>No, night orders are not margin-positive</b> in any city.')

H('M3. The 12 questions')
def ans(k):
    return '; '.join(', '.join(str(v) for v in r) for r in A[k].values.tolist())
ans12 = '; '.join(f"{r.experiment_group}: {r.per_user:.4f}" for r in A[12].itertuples()) + '; lift 14.85%'
tbl([['#','Answer','Query']] + [[k, ans12 if k == 12 else ans(k), Q[k].replace('>','&gt;').replace('<','&lt;')] for k in sorted(Q)], [20,190,250])
P('Table o = cleaned delivered orders, e = experiment assignment. Since launch = 28 Sep 2026 IST onward.')

H('M4. Experiment: free delivery vs control')
P(f"<b>Randomisation:</b> {info['free']:,} free vs {info['control']:,} control (sample ratio p = {info['srm_p']}); city mix p = {info['city_p']}. Pre-launch behaviour is balanced:")
df(balance); P('Effects per assigned user since launch (aov and cm_per_order are per night buyer). Welch t-test, 95% CI:'); df(effects)
P('<b>Novelty check</b>, night orders per user by week:'); df(weekly)
P('The lift decays to zero, so the 8-week average overstates the lasting effect. Caveats: several metrics were tested; only one experiment period; groups may influence each other through rider and store load.')

H('M7. AI judgment')
P('AI (Claude) wrote the cleaning, analysis, dashboard code and the draft of this report.')
P('Where its first check was wrong: it matched refund rows to orders on order_id directly and matched 0% of them, because refund ids carry an -R suffix. Stripping the suffix matched all of them.')
P('A related trap: exact-row matching finds only about 1,100 duplicates, because copies differ in city spelling and time zone. Matching on order_id finds 3,702.')
P('Checks in the code: conflicting values between duplicate copies (none), unmatched refunds (none), every city mapped, night orders only from night stores.')
SimpleDocTemplate('report.pdf', leftMargin=56, rightMargin=56, topMargin=48, bottomMargin=48).build(S_)
