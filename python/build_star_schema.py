"""Build FactSales and the three dimension tables from Sprocket_Central_Cleaned.xlsx."""
import pandas as pd
from openpyxl.styles import Font, PatternFill

SOURCE, OUTPUT = "Sprocket_Central_Cleaned.xlsx", "Sprocket_Star_Schema.xlsx"
tx = pd.read_excel(SOURCE, sheet_name="Transactions")
cust = pd.read_excel(SOURCE, sheet_name="Customers")

# ---------- DimProduct: our own key, because product_id is unreliable ----------
attrs = ["brand", "product_line", "product_class", "product_size", "list_price", "standard_cost"]
known = tx[tx.brand != "Unknown"][attrs].drop_duplicates().sort_values(attrs[:4] + ["list_price"]).reset_index(drop=True)
known.insert(0, "product_key", range(1, len(known) + 1))
unknown = pd.DataFrame([{"product_key": 0, "brand": "Unknown", "product_line": "Unknown",
                         "product_class": "Unknown", "product_size": "Unknown"}])
dim_product = pd.concat([unknown, known], ignore_index=True)

key_map = known.copy()
tx = tx.merge(key_map, on=attrs, how="left")
tx["product_key"] = tx.product_key.fillna(0).astype(int)   # missing product details -> key 0

# ---------- DimCustomer: RFM segment added, plus an Unknown row for orphan customers ----------
ok = tx[tx.order_status == "Approved"]
r = ok.groupby("customer_id").agg(last_purchase=("transaction_date", "max"),
        frequency=("transaction_id", "count"), monetary=("profit", "sum"))
r["recency"] = (pd.Timestamp("2017-12-31") - r.last_purchase).dt.days
score = lambda s: pd.qcut(s.rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
r["rfm_total"] = score(-r.recency) + score(r.frequency) + score(r.monetary)
r["rfm_segment"] = pd.cut(r.rfm_total, [0, 5, 7, 9, 12], labels=["Low", "Fair", "Good", "Top"]).astype(str)

keep = ["customer_id", "first_name", "last_name", "gender", "age", "age_band", "wealth_segment",
        "job_industry_category", "job_title", "owns_car", "tenure", "deceased_indicator",
        "state", "postcode", "property_valuation"]
dim_customer = cust[keep].merge(r[["rfm_segment"]], on="customer_id", how="left")
dim_customer["rfm_segment"] = dim_customer.rfm_segment.fillna("No approved purchases")
orphans = sorted(set(tx.customer_id) - set(dim_customer.customer_id))
orphan_rows = pd.DataFrame({"customer_id": orphans})
for c in ["first_name", "last_name", "gender", "age_band", "wealth_segment", "job_industry_category",
          "job_title", "owns_car", "deceased_indicator", "state", "rfm_segment"]:
    orphan_rows[c] = "Unknown"
dim_customer = pd.concat([dim_customer, orphan_rows], ignore_index=True)

# ---------- DimDate: one row per day of 2017 ----------
days = pd.date_range("2017-01-01", "2017-12-31")
dim_date = pd.DataFrame({"date_key": days.strftime("%Y%m%d").astype(int), "date": days,
    "year": days.year, "quarter": "Q" + days.quarter.astype(str), "month_number": days.month,
    "month_name": days.strftime("%B"), "month_short": days.strftime("%b"), "year_month": days.strftime("%Y-%m"),
    "day_of_month": days.day, "weekday_number": days.dayofweek + 1, "weekday_name": days.strftime("%A"),
    "is_weekend": (days.dayofweek >= 5).astype(int)})

# ---------- FactSales ----------
fact = pd.DataFrame({"transaction_id": tx.transaction_id,
    "date_key": tx.transaction_date.dt.strftime("%Y%m%d").astype(int),
    "customer_id": tx.customer_id, "product_key": tx.product_key,
    "order_status": tx.order_status, "is_approved": (tx.order_status == "Approved").astype(int),
    "online_order": tx.online_order, "list_price": tx.list_price,
    "standard_cost": tx.standard_cost, "profit": tx.profit}).sort_values("transaction_id")

# ---------- checks ----------
assert len(fact) == 20000 and fact.transaction_id.is_unique
assert fact.date_key.isin(dim_date.date_key).all()
assert fact.customer_id.isin(dim_customer.customer_id).all() and dim_customer.customer_id.is_unique
assert fact.product_key.isin(dim_product.product_key).all() and dim_product.product_key.is_unique
assert fact[["date_key", "customer_id", "product_key"]].notna().all().all()
print("rows:", {"FactSales": len(fact), "DimCustomer": len(dim_customer), "DimProduct": len(dim_product), "DimDate": len(dim_date)})
print("orphan customers added:", orphans, "| unknown-product orders:", (fact.product_key == 0).sum())
print("approved profit:", round(fact[fact.is_approved == 1].profit.sum(), 2), "| source:", round(ok.profit.sum(), 2))

with pd.ExcelWriter(OUTPUT, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xl:
    for name, df in {"FactSales": fact, "DimCustomer": dim_customer, "DimProduct": dim_product, "DimDate": dim_date}.items():
        df.to_excel(xl, sheet_name=name, index=False)
        ws = xl.sheets[name]; ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows():
            for c in row: c.font = Font(name="Arial", bold=c.row == 1, color="FFFFFF" if c.row == 1 else "000000")
        for c in ws[1]:
            c.fill = PatternFill("solid", fgColor="1F3864")
            ws.column_dimensions[c.column_letter].width = max(14, len(str(c.value)) + 4)
