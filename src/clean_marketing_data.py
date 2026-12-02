from pathlib import Path
import pandas as pd

CHANNEL_MAP={'Paid Social':'Paid Social','Facebook Ads':'Paid Social','Meta Paid':'Paid Social','paid_social':'Paid Social','Instagram Ads':'Paid Social'}

def norm_campaign(x):
    if pd.isna(x): return x
    return str(x).strip().replace('-','_')

def main():
    root=Path(__file__).resolve().parents[1]; raw=root/'data'/'raw'; out=root/'data'/'processed'; out.mkdir(parents=True,exist_ok=True)
    spend=pd.read_csv(raw/'marketing_spend.csv'); touch=pd.read_csv(raw/'touchpoints.csv')
    spend['channel']=spend['raw_channel'].replace(CHANNEL_MAP); spend['campaign_name_clean']=spend['campaign_name'].map(norm_campaign)
    before=len(spend)
    spend=spend.drop_duplicates(subset=['week_start','raw_channel','campaign_id','campaign_name','spend','impressions','clicks']).copy()
    touch['channel_clean']=touch['channel'].replace(CHANNEL_MAP); touch['campaign_clean']=touch['campaign'].map(norm_campaign)
    touch['utm_source_missing']=touch['utm_source'].isna().astype(int); touch['campaign_missing']=touch['campaign'].isna().astype(int)
    spend.to_csv(out/'marketing_spend_clean.csv',index=False); touch.to_csv(out/'touchpoints_clean.csv',index=False)
    print(f'Removed {before-len(spend)} duplicate spend rows.')
    print('Saved cleaned marketing datasets.')
if __name__=='__main__': main()
