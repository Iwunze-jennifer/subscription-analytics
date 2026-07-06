# Customer Segmentation & Churn Drivers

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

sns.set_theme(style="whitegrid")
plt.rcParams['axes.titleweight'] = 'bold'
plt.rcParams['axes.titlesize'] = 13
plt.rcParams['axes.titlecolor'] = '#1F3864'
PRIMARY, RED, GREEN, AMBER = '#2F5496', '#C0392B', '#70AD47', '#FBBF24'

# ── Load & prepare ──
df = pd.read_csv('subscription_customers_cleaned.csv')
df = df.dropna(subset=['Monthly_Spend', 'Tenure_Months', 'Support_Tickets', 'Churn_Status'])

# ── Segment on behavioural features ──
# We scale first so no single feature dominates the distance calculation
features = df[['Monthly_Spend', 'Tenure_Months', 'Support_Tickets']]
X = StandardScaler().fit_transform(features)
df['Segment'] = KMeans(n_clusters=4, random_state=42, n_init=10).fit_predict(X)

# ── Profile each segment ──
profile = df.groupby('Segment').agg(
    customers=('Customer_ID', 'count'),
    avg_spend=('Monthly_Spend', 'mean'),
    avg_tenure=('Tenure_Months', 'mean'),
    avg_tickets=('Support_Tickets', 'mean'),
    churn_rate=('Churn_Status', lambda s: (s == 'Churned').mean() * 100)
).round(1)
print("SEGMENT PROFILES:\n", profile, "\n")

# Name segments from their profiles 
names = {1: 'High-Value Loyalists', 2: 'At-Risk (High Support)',
         0: 'New / Low-Tenure', 3: 'Stable Mainstream'}
df['Segment_Name'] = df['Segment'].map(names)

# ── FIG 1: churn by support-ticket band ──
df['tb'] = pd.cut(df['Support_Tickets'], [-1, 0, 2, 4, 100], labels=['0', '1-2', '3-4', '5+'])
cr = df.groupby('tb')['Churn_Status'].apply(lambda s: (s == 'Churned').mean() * 100)
fig, ax = plt.subplots(figsize=(8, 5))
bars = ax.bar(cr.index.astype(str), cr.values, color=[GREEN, GREEN, AMBER, RED], edgecolor='white')
ax.set_title('Churn Nearly Doubles Once Support Tickets Hit 5+')
ax.set_xlabel('Support Tickets'); ax.set_ylabel('Churn Rate (%)')
ax.bar_label(bars, fmt='%.1f%%', padding=3)
plt.tight_layout(); plt.savefig('fig1_churn_by_tickets.png', dpi=150, bbox_inches='tight'); plt.close()

# ── FIG 2: churn by tenure band ──
df['tn'] = pd.cut(df['Tenure_Months'], [0, 6, 12, 24, 36], labels=['0-6', '7-12', '13-24', '25-36'])
cr2 = df.groupby('tn')['Churn_Status'].apply(lambda s: (s == 'Churned').mean() * 100)
fig, ax = plt.subplots(figsize=(8, 5))
bars = ax.bar(cr2.index.astype(str), cr2.values, color=[RED, PRIMARY, PRIMARY, PRIMARY], edgecolor='white')
ax.set_title('Early Months Are Riskiest: First 6 Months Drive Churn')
ax.set_xlabel('Tenure (months)'); ax.set_ylabel('Churn Rate (%)')
ax.bar_label(bars, fmt='%.1f%%', padding=3)
plt.tight_layout(); plt.savefig('fig2_churn_by_tenure.png', dpi=150, bbox_inches='tight'); plt.close()

# ── FIG 3: segment scatter ──
fig, ax = plt.subplots(figsize=(8.5, 5.5))
samp = df.sample(min(6000, len(df)), random_state=1)
palette = {'High-Value Loyalists': GREEN, 'At-Risk (High Support)': RED,
           'New / Low-Tenure': AMBER, 'Stable Mainstream': PRIMARY}
for name, grp in samp.groupby('Segment_Name'):
    ax.scatter(grp['Tenure_Months'], grp['Monthly_Spend'], s=10, alpha=0.5,
               label=name, color=palette.get(name, 'grey'))
ax.set_title('Four Behavioural Segments by Spend and Tenure')
ax.set_xlabel('Tenure (months)'); ax.set_ylabel('Monthly Spend (£)')
ax.legend(markerscale=2, fontsize=8)
plt.tight_layout(); plt.savefig('fig3_segments_scatter.png', dpi=150, bbox_inches='tight'); plt.close()

# ── FIG 4: segment sizes + churn ──
seg = df.groupby('Segment_Name').agg(
    customers=('Customer_ID', 'count'),
    churn=('Churn_Status', lambda s: (s == 'Churned').mean() * 100)
).sort_values('customers')
fig, ax = plt.subplots(figsize=(8.5, 5.5))
ax.barh(seg.index, seg['customers'], color=PRIMARY, alpha=0.85, edgecolor='white')
ax.set_xlabel('Number of Customers'); ax.set_title('Segment Sizes and Their Churn Rates')
for i, (idx, row) in enumerate(seg.iterrows()):
    ax.text(row['customers'] + 2000, i, f"{row['churn']:.0f}% churn",
            va='center', fontsize=9, color=RED, fontweight='bold')
plt.tight_layout(); plt.savefig('fig4_segment_sizes.png', dpi=150, bbox_inches='tight'); plt.close()

print("All four figures saved.")
