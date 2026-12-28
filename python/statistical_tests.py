"""Reproduce the statistical tests cited in the report.
Reads Sprocket_Central_Cleaned.xlsx (from clean_sprocket.py). Needs pandas, openpyxl and scipy.
"""
import pandas as pd
from scipy import stats

tx = pd.read_excel("Sprocket_Central_Cleaned.xlsx", sheet_name="Transactions")
cust = pd.read_excel("Sprocket_Central_Cleaned.xlsx", sheet_name="Customers")
tx["month"] = tx.transaction_date.dt.month
ok = tx[tx.order_status == "Approved"]

# ---------- 1. Is demand seasonal? (all orders, including cancelled) ----------
days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
monthly = tx.groupby("month").size()
expected = [d / 365 * monthly.sum() for d in days]          # expected orders if every day were equal
print("Orders by month vs days in month: p = %.3f" % stats.chisquare(monthly, expected).pvalue)
weekday = tx.groupby(tx.transaction_date.dt.day_name()).size()
print("Orders by weekday:                p = %.3f" % stats.chisquare(weekday).pvalue)
print("Cancel rate by month:             p = %.3f" % stats.chi2_contingency(pd.crosstab(tx.month, tx.order_status))[1])

# ---------- 2. Does any customer characteristic separate value? ----------
buyers = cust[cust.frequency > 0]            # customers with at least one approved order
print("\nAverage profit per customer, Kruskal-Wallis across groups of 30+ customers")
for col in ["wealth_segment", "job_industry_category", "age_band", "owns_car", "state", "gender"]:
    groups = [g.profit.values for _, g in buyers.groupby(col) if len(g) >= 30]
    print(f"  {col:<24} p = {stats.kruskal(*groups).pvalue:.3f}")
print("\nSpearman correlation with profit per customer")
for col in ["past_3_years_bike_related_purchases", "tenure", "property_valuation"]:
    r, p = stats.spearmanr(buyers[col], buyers.profit, nan_policy="omit")
    print(f"  {col:<38} r = {r:+.2f}")

# ---------- 3. Does RFM predict repeat buying? Score on Jan-Sep, check Oct-Dec ----------
def rfm_table(data, as_of):
    r = data.groupby("customer_id").agg(last=("transaction_date", "max"),
        frequency=("transaction_id", "count"), monetary=("profit", "sum"))
    r["recency"] = (pd.Timestamp(as_of) - r["last"]).dt.days
    score = lambda s: pd.qcut(s.rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
    r["total"] = score(-r.recency) + score(r.frequency) + score(r.monetary)
    r["segment"] = pd.cut(r.total, [0, 5, 7, 9, 12], labels=["Low", "Fair", "Good", "Top"])
    return r

past = rfm_table(ok[ok.transaction_date <= "2017-09-30"], "2017-09-30")
later = ok[ok.transaction_date > "2017-09-30"].groupby("customer_id").profit.sum()
past["bought_again"] = past.index.isin(later.index)
past["next_profit"] = later.reindex(past.index).fillna(0)
print("\nHoldout: segment scored on Jan-Sep, outcome in Oct-Dec")
print(past.groupby("segment", observed=True).agg(customers=("bought_again", "size"),
      bought_again=("bought_again", "mean"), avg_profit_next=("next_profit", "mean")).round(2))
