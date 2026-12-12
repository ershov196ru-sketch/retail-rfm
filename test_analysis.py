import pandas as pd
import pytest

from analysis import analyze, segment


def test_segment_thresholds_are_inclusive_where_documented():
    rfm = pd.DataFrame({'recency_days': [45, 45, 120, 121, 121],
                        'frequency': [3, 2, 9, 1, 8], 'monetary': [0, 999, 999, 400, 399]})
    assert segment(rfm).tolist() == [
        'Active loyal', 'Active occasional', 'Developing', 'Lapsed high value', 'Lapsed other'
    ]


def test_holdout_does_not_leak_and_boundary_is_exclusive():
    d = pd.DataFrame({'CustomerID': [1, 1, 1, 1, 2],
                      'InvoiceNo': ['a', 'a', 'b', 'c', 'd'],
                      'InvoiceDate': pd.to_datetime(['2011-09-01', '2011-09-01', '2011-10-01',
                                                      '2011-10-03', '2011-10-01']),
                      'gross_sales': [10, 15, 100, 999, 5]})
    customers, summary = analyze(d, pd.Timestamp('2011-10-01'), pd.Timestamp('2011-10-03'))
    assert customers.index.tolist() == [1]
    assert customers.at[1, 'frequency'] == 1
    assert customers.at[1, 'monetary'] == pytest.approx(25)
    assert summary['holdout_sales'].sum() == pytest.approx(100)
