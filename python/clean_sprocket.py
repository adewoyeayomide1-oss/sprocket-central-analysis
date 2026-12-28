"""Clean and transform the KPMG Sprocket Central workbook.
Keep this script in the same folder as KPMG_Dataset.xlsx and run: python clean_sprocket.py
"""
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment

SOURCE, OUTPUT = "KPMG_Dataset.xlsx", "Sprocket_Central_Cleaned.xlsx"
AS_OF = pd.Timestamp("2017-12-31")   # end of the transaction year, used for ages and recency

raw = pd.read_excel(SOURCE, sheet_name=None)
def load(name):
    return raw[name].dropna(axis=1, how="all").dropna(how="all").copy()

tx, demo, addr, new = (load(s) for s in
    ["Transactions", "CustomerDemographic", "CustomerAddress", "NewCustomerList"])
log = []
def note(sheet, issue, rows, action):
    log.append({"Sheet": sheet, "Issue": issue, "Rows affected": int(rows), "Action": action})

# ---------- shared customer cleaning ----------
def clean_people(df, sheet):
    gender_map = {"F": "Female", "Femal": "Female", "M": "Male", "U": "Unknown"}
    note(sheet, "Inconsistent gender labels (F, Femal, M)", df.gender.isin(["F", "Femal", "M"]).sum(), "Mapped to Female / Male")
    note(sheet, "Gender recorded as U", (df.gender == "U").sum(), "Relabelled Unknown")
    df["gender"] = df.gender.replace(gender_map)

    dob = pd.to_datetime(df.DOB.astype("string").str[:10], format="%Y-%m-%d", errors="coerce")
    assert dob.notna().sum() == df.DOB.notna().sum(), "some dates of birth failed to parse"
    note(sheet, "Missing date of birth", dob.isna().sum(), "Left blank; age band = Unknown")
    bad = dob < "1920-01-01"
    note(sheet, "Impossible date of birth (before 1920)", bad.sum(), "Set to blank")
    df["DOB"] = dob.mask(bad)
    df["age"] = ((AS_OF - df.DOB).dt.days // 365.25).astype("Int64")
    df["age_band"] = pd.cut(df.age.astype("float"), [0, 29, 39, 49, 59, 69, 200],
        labels=["Under 30", "30-39", "40-49", "50-59", "60-69", "70+"]).astype("object").fillna("Unknown")

    note(sheet, "Industry misspelt 'Argiculture'", (df.job_industry_category == "Argiculture").sum(), "Corrected to Agriculture")
    df["job_industry_category"] = df.job_industry_category.replace("Argiculture", "Agriculture")
    for col in ["last_name", "job_title", "job_industry_category"]:
        note(sheet, f"Missing {col}", df[col].isna().sum(), "Filled with Unknown (not guessed)")
        df[col] = df[col].fillna("Unknown")
    return df

demo = clean_people(demo, "CustomerDemographic")
new = clean_people(new, "NewCustomerList")

note("CustomerDemographic", "'default' column holds junk text, code strings and dates", demo["default"].notna().sum(), "Column removed")
demo = demo.drop(columns="default")
note("CustomerDemographic", "Missing tenure", demo.tenure.isna().sum(), "Left blank")
demo["tenure"] = demo.tenure.astype("Int64")
note("CustomerDemographic", "Deceased customers", (demo.deceased_indicator == "Y").sum(), "Kept, but excluded from targeting")

# ---------- addresses ----------
full = {"New South Wales": "NSW", "Victoria": "VIC"}
note("CustomerAddress", "State written two ways", addr.state.isin(full).sum(), "Standardised to NSW / VIC")
addr["state"] = addr.state.replace(full)

# ---------- new customer list ----------
extra = [c for c in new.columns if str(c).startswith("Unnamed") or c in ("Rank", "Value")]
note("NewCustomerList", "Unlabelled score, Rank and Value columns (source formulas use RANDBETWEEN, so scores are random)", len(new), "Columns removed")
new = new.drop(columns=extra)

# ---------- transactions ----------
product_cols = ["brand", "product_line", "product_class", "product_size", "standard_cost", "product_first_sold_date"]
note("Transactions", "Missing product details", tx.brand.isna().sum(), "Text filled with Unknown; cost, date and profit left blank")
for col in product_cols[:4]:
    tx[col] = tx[col].fillna("Unknown")
note("Transactions", "Missing online_order", tx.online_order.isna().sum(), "Labelled Unknown")
tx["online_order"] = tx.online_order.map({1: "Yes", 0: "No"}).fillna("Unknown")
note("Transactions", "Cancelled orders", (tx.order_status == "Cancelled").sum(), "Kept and flagged; excluded from customer metrics")
note("Transactions", "product_id is 0, and IDs do not map to one product", (tx.product_id == 0).sum(), "Kept; do not use product_id to identify products")
note("Transactions", "Customer not in CustomerDemographic", (~tx.customer_id.isin(demo.customer_id)).sum(), "Kept in Transactions; not in Customers")
note("CustomerAddress", "Address with no demographic record", (~addr.customer_id.isin(demo.customer_id)).sum(), "Not carried into Customers")
note("CustomerDemographic", "Customer with no address", (~demo.customer_id.isin(addr.customer_id)).sum(), "Kept; location = Unknown")

tx["profit"] = (tx.list_price - tx.standard_cost).round(2)
tx["month"] = tx.transaction_date.dt.strftime("%Y-%m")

# ---------- one row per customer, with RFM inputs ----------
ok = tx[tx.order_status == "Approved"]
rfm = ok.groupby("customer_id").agg(
    last_purchase=("transaction_date", "max"), frequency=("transaction_id", "count"),
    revenue=("list_price", "sum"), profit=("profit", "sum")).reset_index()
rfm["recency_days"] = (AS_OF - rfm.last_purchase).dt.days
cust = demo.merge(addr, on="customer_id", how="left").merge(rfm, on="customer_id", how="left")
cust["state"] = cust.state.fillna("Unknown")
cust[["frequency", "revenue", "profit"]] = cust[["frequency", "revenue", "profit"]].fillna(0)
cust[["revenue", "profit"]] = cust[["revenue", "profit"]].round(2)
assert len(cust) == len(demo)

# ---------- export ----------
sheets = {"Cleaning_Log": pd.DataFrame(log).query("`Rows affected` > 0"),
          "Customers": cust, "Transactions": tx, "NewCustomers": new}
with pd.ExcelWriter(OUTPUT, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xl:
    for name, df in sheets.items():
        df.to_excel(xl, sheet_name=name, index=False)
        ws = xl.sheets[name]
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows():
            for cell in row:
                cell.font = Font(name="Arial", bold=cell.row == 1, color="FFFFFF" if cell.row == 1 else "000000")
        for cell in ws[1]:
            cell.fill = PatternFill("solid", fgColor="1F3864")
            ws.column_dimensions[cell.column_letter].width = max(14, len(str(cell.value)) + 4)
    log_ws = xl.sheets["Cleaning_Log"]
    for col, width in zip("ABCD", [22, 70, 15, 62]):
        log_ws.column_dimensions[col].width = width
    for row in log_ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

print(sheets["Cleaning_Log"].to_string(index=False))
print({k: v.shape for k, v in sheets.items()})
print(cust.age.describe(), tx.profit.min(), new.age.min(), new.age.max())
