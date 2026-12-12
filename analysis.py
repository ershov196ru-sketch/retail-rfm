"""CRM segmentation with a strict time split and a 60-day outcome window."""
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from data_fetch import ROOT, fetch

SPLIT = pd.Timestamp('2011-10-01')
HOLDOUT_END = SPLIT + pd.Timedelta(days=60)
RULES = ['Active loyal', 'Active occasional', 'Lapsed high value', 'Lapsed other', 'Developing']


def load_transactions():
    with ZipFile(fetch('uci.zip')) as archive:
        with archive.open(archive.namelist()[0]) as book:
            raw = pd.read_excel(book, engine='openpyxl')
    frame = raw.dropna(subset=['CustomerID', 'InvoiceDate']).copy()
    valid = ~frame['InvoiceNo'].astype(str).str.startswith('C') & frame['Quantity'].gt(0) & frame['UnitPrice'].gt(0)
    sales = frame.loc[valid].copy()
    sales['gross_sales'] = sales['Quantity'] * sales['UnitPrice']
    assert sales['InvoiceDate'].min() < SPLIT < HOLDOUT_END <= sales['InvoiceDate'].max()
    return raw, sales


def segment(customers):
    recent = customers['recency_days'].le(45)
    lapsed = customers['recency_days'].gt(120)
    return np.select(
        [recent & customers['frequency'].ge(3), recent,
         lapsed & customers['monetary'].ge(400), lapsed],
        RULES[:4], default=RULES[4]
    )


def analyze(sales, split=SPLIT, end=HOLDOUT_END):
    history = sales.loc[sales['InvoiceDate'].lt(split)]
    future = sales.loc[sales['InvoiceDate'].ge(split) & sales['InvoiceDate'].lt(end)]
    customers = history.groupby('CustomerID').agg(
        last_purchase=('InvoiceDate', 'max'), frequency=('InvoiceNo', 'nunique'),
        monetary=('gross_sales', 'sum'))
    customers['recency_days'] = (split.normalize() - customers['last_purchase'].dt.normalize()).dt.days
    customers['segment'] = segment(customers)
    outcomes = future.groupby('CustomerID')['gross_sales'].sum()
    customers['future_gross_sales'] = outcomes.reindex(customers.index, fill_value=0)
    customers['returned'] = customers.index.isin(outcomes.index)
    summary = customers.groupby('segment', sort=False).agg(
        customers=('returned', 'size'), repeat_rate=('returned', 'mean'),
        historical_sales=('monetary', 'sum'), holdout_sales=('future_gross_sales', 'sum'),
        sales_per_customer=('future_gross_sales', 'mean'))
    summary = summary.reindex([name for name in RULES if name in summary.index])
    return customers, summary


def chart(summary):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout='constrained')
    sns.barplot(data=summary.reset_index(), y='segment', x='repeat_rate', ax=axes[0], color='#176b87')
    sns.barplot(data=summary.reset_index(), y='segment', x='sales_per_customer', ax=axes[1], color='#009e83')
    from matplotlib.ticker import PercentFormatter
    axes[0].xaxis.set_major_formatter(PercentFormatter(xmax=1))
    axes[0].set(xlabel='Repeat buyer share', ylabel='', xlim=(0, 1))
    axes[1].set(xlabel='Gross sales per known customer (GBP)', ylabel='')
    fig.suptitle('Online Retail | RFM segments in the next 60 days', fontsize=15)
    fig.savefig(ROOT / 'rfm_holdout.png', dpi=140)
    plt.close(fig)


def run():
    raw, sales = load_transactions()
    customers, summary = analyze(sales)
    summary.to_csv(ROOT / 'segment_results.csv', float_format='%.6f')
    pd.Series({'raw_lines': len(raw), 'anonymous_lines': raw['CustomerID'].isna().sum(),
               'included_lines': len(sales), 'known_history_customers': len(customers)},
              name='value').rename_axis('metric').to_csv(ROOT / 'data_audit.csv')
    chart(summary)
    return summary


if __name__ == '__main__':
    print(run().round(3).to_string())
