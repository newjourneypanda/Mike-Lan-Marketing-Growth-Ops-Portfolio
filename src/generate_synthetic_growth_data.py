from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
N_ACCOUNTS = 5000
START_DATE = pd.Timestamp('2025-01-01')
END_DATE = pd.Timestamp('2026-09-30')
CHANNELS = ['Paid Search','LinkedIn Paid','Paid Social','Organic / Content','Partner / Referral','Founder / Exec Network','Webinar / Event']
CHANNEL_P = np.array([0.24,0.14,0.18,0.20,0.10,0.04,0.10])

ACTIVATION_EFFECT = {
    'Paid Search': 0.15, 'LinkedIn Paid': 0.10, 'Paid Social': -0.35,
    'Organic / Content': 0.30, 'Partner / Referral': 0.45,
    'Founder / Exec Network': 0.55, 'Webinar / Event': 0.18,
}
PAID_EFFECT = {
    'Paid Search': 0.12, 'LinkedIn Paid': 0.30, 'Paid Social': -0.25,
    'Organic / Content': 0.16, 'Partner / Referral': 0.35,
    'Founder / Exec Network': 0.65, 'Webinar / Event': 0.20,
}
RETENTION_EFFECT = {
    'Paid Search': 0.00, 'LinkedIn Paid': 0.10, 'Paid Social': -0.22,
    'Organic / Content': 0.22, 'Partner / Referral': 0.30,
    'Founder / Exec Network': 0.50, 'Webinar / Event': 0.12,
}
SIZE_EFFECT = {'1-20': 0.0, '21-100': 0.18, '101-500': 0.35, '501+':0.55}
PLAN_MRR = {'Starter': 79, 'Team': 249, 'Business': 699, 'Enterprise': 1800}

def sigmoid(x): return 1/(1+np.exp(-x))

def draw_size_band(rng, channel):
    if channel == 'Founder / Exec Network': p = [0.20,0.35,0.30,0.15]
    elif channel == 'LinkedIn Paid': p = [0.35,0.38,0.22,0.05]
    elif channel == 'Partner / Referral': p = [0.42,0.36,0.18,0.04]
    else: p = [0.58,0.30,0.10,0.02]
    return rng.choice(['1-20','21-100','101-500','501+'], p=p)

def employees_from_band(rng, band):
    lo, hi = {'1-20':(3,20),'21-100':(21,100),'101-500':(101,500),'501+':(501,2500)}[band]
    return int(rng.integers(lo, hi+1))

def campaign_name(channel, rng):
    d = {
        'Paid Search':['PS_Brand','PS_AI_Workflows','PS_Analytics'],
        'LinkedIn Paid':['LI_Product_Leaders','LI_AI_Ops','LI_Midmarket'],
        'Paid Social':['PSOC_Productivity','PSOC_Retarget','PSOC_AI_Teams'],
        'Organic / Content':['Content_AI_Work','SEO_Growth','Thought_Leadership'],
        'Partner / Referral':['Partner_Cloud','Partner_Agency','Referral_User'],
        'Founder / Exec Network':['Founder_Network','Exec_Roundtable'],
        'Webinar / Event':['Webinar_AI_Native','Virtual_Workshop','Conference_Followup'],
    }
    return rng.choice(d[channel])

def make_accounts(rng):
    signup_dates = START_DATE + pd.to_timedelta(rng.integers(0,(END_DATE-START_DATE).days+1,N_ACCOUNTS), unit='D')
    primary_channels = rng.choice(CHANNELS, N_ACCOUNTS, p=CHANNEL_P)
    bands = [draw_size_band(rng,ch) for ch in primary_channels]
    accounts = pd.DataFrame({
        'account_id': np.arange(1,N_ACCOUNTS+1),
        'industry': rng.choice(['SaaS','Professional Services','FinTech','Ecommerce','Healthcare','Manufacturing'],N_ACCOUNTS,p=[0.35,0.18,0.12,0.14,0.10,0.11]),
        'company_size_band': bands,
        'employee_count': [employees_from_band(rng,b) for b in bands],
        'region': rng.choice(['US-East','US-Central','US-West','Europe','Other'],N_ACCOUNTS,p=[0.28,0.22,0.24,0.18,0.08]),
        'created_at': signup_dates.date.astype(str),
        'primary_channel': primary_channels,
        'primary_campaign': [campaign_name(ch,rng) for ch in primary_channels],
        '_latent_fit': rng.normal(0,0.7,N_ACCOUNTS),
    })
    return accounts

def make_users(accounts, rng):
    roles = ['Founder / Executive','Product','Marketing','Data / Analytics','Engineering','Operations']
    probs = [0.16,0.22,0.18,0.14,0.17,0.13]
    return pd.DataFrame({
        'user_id': np.arange(1,len(accounts)+1),
        'account_id': accounts['account_id'],
        'signup_date': accounts['created_at'],
        'job_role': rng.choice(roles,len(accounts),p=probs),
        'is_primary_user': 1,
        'first_touch_channel': accounts['primary_channel'],
        'first_touch_campaign': accounts['primary_campaign'],
    })

def make_touchpoints(accounts, users, rng):
    switch = {'Organic / Content':0.42,'LinkedIn Paid':0.26,'Paid Social':0.24,'Partner / Referral':0.14,'Founder / Exec Network':0.05,'Webinar / Event':0.18,'Paid Search':0.06}
    src = {'Paid Search':('google','cpc'),'LinkedIn Paid':('linkedin','paid_social'),'Paid Social':('meta','paid_social'),'Organic / Content':('google_or_content','organic'),'Partner / Referral':('partner','referral'),'Founder / Exec Network':('founder_network','referral'),'Webinar / Event':('event','event')}
    user_map = dict(zip(users.account_id, users.user_id))
    rows=[]; tid=1
    for _,a in accounts.iterrows():
        signup=pd.Timestamp(a.created_at); primary=a.primary_channel; primary_campaign=a.primary_campaign
        n=int(np.clip(rng.poisson(2.4)+1,1,8)); offsets=sorted(rng.integers(1,45,n), reverse=True)
        for j,days_before in enumerate(offsets):
            is_last = j==len(offsets)-1
            channel=primary; campaign=primary_campaign
            if is_last and rng.random()<switch[primary]:
                channel='Paid Search'; campaign=rng.choice(['PS_Brand','PS_AI_Workflows'])
            elif not is_last and j>0 and rng.random()<0.35:
                channel=rng.choice(['Organic / Content','Webinar / Event',primary]); campaign=campaign_name(channel,rng)
            ts=signup-pd.Timedelta(days=int(days_before))+pd.Timedelta(hours=int(rng.integers(8,22)))
            utm_source,utm_medium=src[channel]
            if rng.random()<0.025: utm_source=None
            if rng.random()<0.020: campaign=None
            rows.append([tid,int(user_map[a.account_id]),int(a.account_id),ts.isoformat(),channel,campaign,utm_source,utm_medium,rng.choice(['page_view','content_view','ad_click','webinar_touch'],p=[0.42,0.27,0.23,0.08]),int(is_last)])
            tid+=1
    return pd.DataFrame(rows,columns=['touch_id','user_id','account_id','touch_timestamp','channel','campaign','utm_source','utm_medium','interaction_type','is_signup_touch'])

def make_product_and_subscriptions(accounts, users, rng):
    events=[]; subs=[]; eid=1; user_map=dict(zip(users.account_id,users.user_id))
    for _,a in accounts.iterrows():
        aid=int(a.account_id); uid=int(user_map[aid]); signup=pd.Timestamp(a.created_at); ch=a.primary_channel; fit=a._latent_fit; sz=a.company_size_band
        events.append([eid,uid,aid,signup.isoformat(),'signup',None]); eid+=1
        workspace=signup+pd.Timedelta(minutes=int(rng.integers(3,180))); events.append([eid,uid,aid,workspace.isoformat(),'workspace_created',None]); eid+=1
        activated=rng.binomial(1,sigmoid(-0.35+ACTIVATION_EFFECT[ch]+0.32*fit+SIZE_EFFECT[sz]))
        invited=0
        if activated:
            connect=signup+pd.Timedelta(hours=int(rng.integers(1,72)))
            report=connect+pd.Timedelta(hours=int(rng.integers(1,72)))
            if report>signup+pd.Timedelta(days=7): report=signup+pd.Timedelta(days=int(rng.integers(2,7)))
            events.append([eid,uid,aid,connect.isoformat(),'data_source_connected',None]); eid+=1
            events.append([eid,uid,aid,report.isoformat(),'first_report_created',None]); eid+=1
            invited=rng.binomial(1,sigmoid(-0.55+0.45*SIZE_EFFECT[sz]+0.25*fit))
            if invited:
                invite=report+pd.Timedelta(hours=int(rng.integers(2,120))); events.append([eid,uid,aid,invite.isoformat(),'teammate_invited',None]); eid+=1
        paid=rng.binomial(1,sigmoid(-1.6+PAID_EFFECT[ch]+1.15*activated+0.35*invited+0.34*fit+SIZE_EFFECT[sz]))
        paid_start=pd.NaT; plan=None; start_mrr=0.0; current_mrr=0.0; cancel=pd.NaT
        if paid:
            paid_start=signup+pd.Timedelta(days=int(rng.integers(7,22)))
            if sz=='1-20': plan=rng.choice(['Starter','Team'],p=[0.75,0.25])
            elif sz=='21-100': plan=rng.choice(['Team','Business'],p=[0.70,0.30])
            elif sz=='101-500': plan=rng.choice(['Business','Enterprise'],p=[0.70,0.30])
            else: plan=rng.choice(['Business','Enterprise'],p=[0.25,0.75])
            start_mrr=float(PLAN_MRR[plan]*np.exp(rng.normal(0,0.08)))
            retained=rng.binomial(1,sigmoid(0.65+RETENTION_EFFECT[ch]+0.70*activated+0.60*invited+0.25*fit))
            if retained:
                expansion=1.0+(max(0,rng.normal(0.18,0.10)) if invited else 0)
                current_mrr=start_mrr*expansion
            else:
                cand=paid_start+pd.Timedelta(days=int(rng.integers(30,181)))
                if cand<=END_DATE: cancel=cand; current_mrr=0.0
                else: current_mrr=start_mrr
            for w in range(int(rng.integers(2,10 if retained else 5))):
                dt=paid_start+pd.Timedelta(days=7*w+int(rng.integers(0,5)))
                if dt<=END_DATE: events.append([eid,uid,aid,dt.isoformat(),'weekly_active',None]); eid+=1
        subs.append([aid,signup.date().isoformat(),None if pd.isna(paid_start) else paid_start.date().isoformat(),plan,round(start_mrr,2),round(current_mrr,2),None if pd.isna(cancel) else cancel.date().isoformat()])
    return pd.DataFrame(events,columns=['event_id','user_id','account_id','event_timestamp','event_name','event_value']), pd.DataFrame(subs,columns=['account_id','trial_start','paid_start','plan','starting_mrr','current_mrr','cancellation_date'])

def make_marketing_spend(rng):
    profiles={'Paid Search':(2200,0.18),'LinkedIn Paid':(1800,0.22),'Paid Social':(1500,0.25),'Organic / Content':(700,0.12),'Partner / Referral':(550,0.15),'Founder / Exec Network':(220,0.10),'Webinar / Event':(900,0.20)}
    ctr={'Paid Search':0.035,'LinkedIn Paid':0.009,'Paid Social':0.014,'Organic / Content':0.020,'Partner / Referral':0.018,'Founder / Exec Network':0.025,'Webinar / Event':0.012}
    rows=[]; rid=1
    for dt in pd.date_range(START_DATE,END_DATE,freq='7D'):
        for ch in CHANNELS:
            base,sd=profiles[ch]
            for k in range(2):
                campaign=campaign_name(ch,rng); raw_ch=ch; raw_campaign=campaign
                if ch=='Paid Social':
                    raw_ch=rng.choice(['Paid Social','Facebook Ads','Meta Paid','paid_social','Instagram Ads'])
                    if rng.random()<0.15: raw_campaign=rng.choice([campaign,campaign.lower(),campaign.replace('_','-')])
                spend=max(0,rng.normal(base,base*sd)); impressions=int(max(100,spend*rng.uniform(80,220))); clicks=int(rng.binomial(impressions,ctr[ch]))
                campaign_id=f'{ch[:3].upper()}_{abs(hash(campaign))%10000:04d}'
                rows.append([rid,dt.date().isoformat(),raw_ch,campaign_id,raw_campaign,round(spend,2),impressions,clicks]); rid+=1
    out=pd.DataFrame(rows,columns=['spend_row_id','week_start','raw_channel','campaign_id','campaign_name','spend','impressions','clicks'])
    dup=out.sample(frac=0.008,random_state=SEED)
    return pd.concat([out,dup],ignore_index=True)

def main():
    rng=np.random.default_rng(SEED); root=Path(__file__).resolve().parents[1]; out=root/'data'/'raw'; out.mkdir(parents=True,exist_ok=True)
    accounts=make_accounts(rng); users=make_users(accounts,rng); touch=make_touchpoints(accounts,users,rng); events,subs=make_product_and_subscriptions(accounts,users,rng); spend=make_marketing_spend(rng)
    accounts.drop(columns=['_latent_fit']).to_csv(out/'accounts.csv',index=False)
    users.to_csv(out/'users.csv',index=False); spend.to_csv(out/'marketing_spend.csv',index=False); touch.to_csv(out/'touchpoints.csv',index=False); events.to_csv(out/'product_events.csv',index=False); subs.to_csv(out/'subscriptions.csv',index=False)
    print('Generated raw tables:')
    for p in sorted(out.glob('*.csv')):
        print(f'  {p.name:<24} {len(pd.read_csv(p)):>8,} rows')

if __name__=='__main__': main()
