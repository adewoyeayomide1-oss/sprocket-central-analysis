"""Build the new-customer shortlist from Sprocket_Central_Cleaned.xlsx."""
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment

SOURCE, OUTPUT = "Sprocket_Central_Cleaned.xlsx", "New_Customer_Shortlist.xlsx"
new = pd.read_excel(SOURCE, sheet_name="NewCustomers")

# 1. Eligibility rules
new["exclusion_reason"] = ""
new.loc[new.deceased_indicator == "Y", "exclusion_reason"] = "Deceased"
new.loc[new.age < 18, "exclusion_reason"] = "Under 18"
new.loc[new.age.isna(), "exclusion_reason"] = "Date of birth missing, adult status unconfirmed"
excluded = new[new.exclusion_reason != ""]
elig = new[new.exclusion_reason == ""].copy()

# 2. Priority tier from past bike purchases (a weak signal, used only for ordering)
q75, q25 = elig.past_3_years_bike_related_purchases.quantile([0.75, 0.25])
def tier(x):
    return "High" if x >= q75 else "Low" if x < q25 else "Medium"
elig["priority_tier"] = elig.past_3_years_bike_related_purchases.map(tier)
elig = elig.sort_values(["past_3_years_bike_related_purchases", "state"], ascending=[False, True])
elig.insert(0, "rank", elig.past_3_years_bike_related_purchases.rank(method="min", ascending=False).astype(int))

cols = ["rank", "priority_tier", "first_name", "last_name", "gender", "age", "age_band", "state",
        "postcode", "address", "wealth_segment", "job_industry_category",
        "past_3_years_bike_related_purchases", "owns_car", "property_valuation"]
short = elig[cols]

# 3. Summary tables for planning volume
steps = pd.DataFrame({"Step": ["New customers received", "Deceased", "Under 18",
        "Date of birth missing", "Shortlist"],
    "Customers": [len(new)] + [(new.exclusion_reason == r).sum() for r in
        ["Deceased", "Under 18", "Date of birth missing, adult status unconfirmed"]] + [len(short)]})
by_state = pd.crosstab(short.state, short.priority_tier, margins=True, margins_name="Total")[["High", "Medium", "Low", "Total"]]
by_wealth = pd.crosstab(short.wealth_segment, short.priority_tier, margins=True, margins_name="Total")[["High", "Medium", "Low", "Total"]]
by_age = pd.crosstab(short.age_band, short.priority_tier, margins=True, margins_name="Total")[["High", "Medium", "Low", "Total"]]

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as xl:
    short.to_excel(xl, sheet_name="Shortlist", index=False)
    excluded[["first_name", "last_name", "age", "state", "exclusion_reason"]].to_excel(xl, sheet_name="Excluded", index=False)
    row = 0
    for title, df, idx in [("Filtering", steps, False), ("By state", by_state, True),
                           ("By wealth segment", by_wealth, True), ("By age band", by_age, True)]:
        pd.DataFrame({title: []}).to_excel(xl, sheet_name="Summary", startrow=row, index=False)
        df.to_excel(xl, sheet_name="Summary", startrow=row + 1, index=idx)
        row += len(df) + 4
    for ws in xl.book.worksheets:
        for r in ws.iter_rows():
            for c in r:
                c.font = Font(name="Arial", bold=c.font.bold)
        if ws.title != "Summary":
            ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
            for c in ws[1]:
                c.font = Font(name="Arial", bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="1F3864")
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(40, max(12, max(len(str(c.value or "")) for c in col[:200]) + 2))

print(steps.to_string(index=False)); print(by_state); print(by_wealth); print(by_age)
print("tier cutoffs: High >=", q75, " Low <", q25)
