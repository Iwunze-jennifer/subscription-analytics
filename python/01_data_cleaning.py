import pandas as pd
import numpy as np

#  LOAD
df = pd.read_csv('subscription_customers_raw.csv')
print(f"Raw shape: {df.shape}")

#  1. REMOVE DUPLICATES
# Why: duplicated customers distort churn rate and revenue totals
before = len(df)
df = df.drop_duplicates()
print(f"Removed {before - len(df)} duplicates")

#  2. CLEAN SIGNUP DATE (robust multi-format parsing) 
# Why: the column mixes ISO, UK, US and dotted formats. We normalise
# separators first, then try formats in order so each row parses correctly.
s = df['Signup_Date'].astype(str).str.replace('.', '-', regex=False).str.strip()
s = s.replace('nan', np.nan)

# Try the common formats one at a time, filling in as each succeeds
parsed = pd.to_datetime(s, format='%Y-%m-%d', errors='coerce')
parsed = parsed.fillna(pd.to_datetime(s, format='%d/%m/%Y', errors='coerce'))
parsed = parsed.fillna(pd.to_datetime(s, format='%m-%d-%Y', errors='coerce'))
parsed = parsed.fillna(pd.to_datetime(s, format='%d-%m-%Y', errors='coerce'))
df['Signup_Date'] = parsed

# 3. STANDARDISE REGION 
# Why: 5 spellings of "North" would split regional analysis
region_map = {'north':'North','n':'North','south':'South','s':'South',
              'east':'East','e':'East','west':'West','w':'West'}
df['Region'] = df['Region'].str.strip().str.lower().map(region_map)

#  4. STANDARDISE ACQUISITION CHANNEL 
# Why: this column drives the whole channel-attribution analysis
channel_map = {
    'organic search':'Organic Search','organic':'Organic Search','seo':'Organic Search',
    'paid search':'Paid Search','paid-search':'Paid Search','ppc':'Paid Search','paid':'Paid Search',
    'social media':'Social Media','social':'Social Media','socialmedia':'Social Media',
    'email':'Email','e-mail':'Email',
    'referral':'Referral','refer':'Referral',
    'direct':'Direct','none':'Direct'
}
df['Acquisition_Channel'] = df['Acquisition_Channel'].str.strip().str.lower().map(channel_map)

#  5. STANDARDISE SUBSCRIPTION TIER 
tier_map = {'basic':'Basic','tier 1':'Basic',
            'standard':'Standard','tier 2':'Standard',
            'premium':'Premium','tier 3':'Premium'}
df['Subscription_Tier'] = df['Subscription_Tier'].str.strip().str.lower().map(tier_map)

# # 6. CLEAN MONTHLY SPEND 
# # Why: mixed currency strings can't be summed; outliers skew forecasts
# def clean_spend(v):
#     if pd.isna(v): return np.nan
#     v = str(v).replace('£','').replace('GBP','').replace(',','').strip()
#     try: return float(v)
#     except ValueError: return np.nan
# df['Monthly_Spend'] = df['Monthly_Spend'].apply(clean_spend)
# df.loc[df['Monthly_Spend'] > 200, 'Monthly_Spend'] = np.nan  # cap 10x outliers


# ── 6. CLEAN MONTHLY SPEND (tier-aware outlier detection) ──
# Why: strip currency formatting, then catch 10x data-entry errors by
# checking spend against what's plausible for each tier. A flat cap missed
# Basic customers mis-keyed at ~£190, so we validate against tier instead.
def clean_spend(v):
    if pd.isna(v): return np.nan
    v = str(v).replace('£','').replace('GBP','').replace(',','').strip()
    try: return float(v)
    except ValueError: return np.nan
df['Monthly_Spend'] = df['Monthly_Spend'].apply(clean_spend)

#  Plausible upper bounds per tier (generous — well above normal ranges)
tier_ceiling = {'Basic': 40, 'Standard': 70, 'Premium': 140}
df['_ceiling'] = df['Subscription_Tier'].map(tier_ceiling)
# Null any spend that exceeds its tier's plausible ceiling (likely 10x error)
df.loc[df['Monthly_Spend'] > df['_ceiling'], 'Monthly_Spend'] = np.nan
df.drop(columns='_ceiling', inplace=True)

# 7. FIX SUPPORT TICKETS 
# Why: negative tickets are impossible; treat as unknown
df.loc[df['Support_Tickets'] < 0, 'Support_Tickets'] = np.nan

#  8. STANDARDISE CHURN STATUS (target variable) 
# Why: must be clean binary for churn analysis
churn_map = {'yes':'Churned','churned':'Churned','1':'Churned','true':'Churned',
             'no':'Active','active':'Active','0':'Active','false':'Active'}
df['Churn_Status'] = df['Churn_Status'].str.strip().str.lower().map(churn_map)

# 9. PARSE LAST ACTIVE DATE
df['Last_Active_Date'] = pd.to_datetime(df['Last_Active_Date'], errors='coerce')

# 10. FINAL TYPES 
df['Tenure_Months'] = pd.to_numeric(df['Tenure_Months'], errors='coerce')

# SAVE 
df.to_csv('subscription_customers_cleaned.csv', index=False)

print(f"\nCleaned shape: {df.shape}")
print(f"\nNulls after cleaning:\n{df.isnull().sum()}")
print(f"\nStandardised values:")
for c in ['Region','Acquisition_Channel','Subscription_Tier','Churn_Status']:
    print(f"  {c}: {sorted(df[c].dropna().unique())}")