from pathlib import Path
import numpy as np
import pandas as pd

def main():
    root=Path(__file__).resolve().parents[1]; raw=root/'data'/'raw'; out=root/'data'/'processed'; out.mkdir(parents=True,exist_ok=True)
    accounts=pd.read_csv(raw/'accounts.csv',parse_dates=['created_at'])
    events=pd.read_csv(raw/'product_events.csv',parse_dates=['event_timestamp'])
    subs=pd.read_csv(raw/'subscriptions.csv',parse_dates=['trial_start','paid_start','cancellation_date'])
    touch=pd.read_csv(out/'touchpoints_clean.csv',parse_dates=['touch_timestamp'])
    spend=pd.read_csv(out/'marketing_spend_clean.csv',parse_dates=['week_start'])

    first=(touch.sort_values('touch_timestamp').groupby('account_id',as_index=False).first()[['account_id','channel_clean','campaign_clean']]
           .rename(columns={'channel_clean':'first_touch_channel','campaign_clean':'first_touch_campaign'}))
    last=(touch.sort_values('touch_timestamp').groupby('account_id',as_index=False).last()[['account_id','channel_clean','campaign_clean']]
          .rename(columns={'channel_clean':'last_touch_channel','campaign_clean':'last_touch_campaign'}))

    flags=(events.assign(v=1).pivot_table(index='account_id',columns='event_name',values='v',aggfunc='max',fill_value=0).reset_index())
    times=(events.pivot_table(index='account_id',columns='event_name',values='event_timestamp',aggfunc='min').reset_index())
    times=times.rename(columns={c:f'{c}_time' for c in times.columns if c!='account_id'})

    funnel=(accounts.merge(first,on='account_id',how='left').merge(last,on='account_id',how='left').merge(flags,on='account_id',how='left').merge(times,on='account_id',how='left').merge(subs,on='account_id',how='left'))
    for c in ['signup','workspace_created','data_source_connected','first_report_created','teammate_invited','weekly_active']:
        if c not in funnel: funnel[c]=0
        funnel[c]=funnel[c].fillna(0).astype(int)
    latest=funnel[['data_source_connected_time','first_report_created_time']].max(axis=1)
    funnel['activation_within_7d']=(latest.notna() & ((latest-funnel['created_at']).dt.total_seconds()<=7*24*3600)).astype(int)
    funnel['paid_account']=funnel['paid_start'].notna().astype(int); funnel['churned_account']=funnel['cancellation_date'].notna().astype(int)
    funnel.to_csv(out/'account_funnel_mart.csv',index=False)

    life=funnel[['account_id','industry','company_size_band','employee_count','region','created_at','first_touch_channel','last_touch_channel','activation_within_7d','teammate_invited','paid_start','plan','starting_mrr','current_mrr','cancellation_date']].copy()
    life['expanded']=(life['current_mrr']>life['starting_mrr']*1.05).astype(int)
    life['lifecycle_state']=np.select([life['cancellation_date'].notna(),life['paid_start'].notna()&(life['expanded']==1),life['paid_start'].notna(),life['activation_within_7d'].eq(1)],['Churned','Expanding','Paid','Activated'],default='New / Unactivated')
    life.to_csv(out/'lifecycle_mart.csv',index=False)

    acq=funnel.groupby('first_touch_channel').agg(accounts=('account_id','nunique'),activated_accounts=('activation_within_7d','sum'),paid_accounts=('paid_account','sum'),new_mrr=('starting_mrr','sum'),current_mrr=('current_mrr','sum')).reset_index().rename(columns={'first_touch_channel':'channel'})
    s=spend.groupby('channel').agg(spend=('spend','sum'),impressions=('impressions','sum'),clicks=('clicks','sum')).reset_index()
    mart=s.merge(acq,on='channel',how='outer').fillna(0)
    mart['ctr']=np.where(mart['impressions']>0,mart['clicks']/mart['impressions'],np.nan)
    mart['cpc']=np.where(mart['clicks']>0,mart['spend']/mart['clicks'],np.nan)
    mart['cost_per_signup']=np.where(mart['accounts']>0,mart['spend']/mart['accounts'],np.nan)
    mart['activated_cac']=np.where(mart['activated_accounts']>0,mart['spend']/mart['activated_accounts'],np.nan)
    mart['cac']=np.where(mart['paid_accounts']>0,mart['spend']/mart['paid_accounts'],np.nan)
    mart.to_csv(out/'channel_performance_mart.csv',index=False)
    print('Built processed marts.')
if __name__=='__main__': main()
