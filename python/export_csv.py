"""Export the star schema and shortlist workbooks to CSV files in a data folder."""
import os
import pandas as pd

os.makedirs("data", exist_ok=True)
star = {n: pd.read_excel("Sprocket_Star_Schema.xlsx", sheet_name=n)
        for n in ["FactSales", "DimCustomer", "DimProduct", "DimDate"]}
short = {n: pd.read_excel("New_Customer_Shortlist.xlsx", sheet_name=n)
         for n in ["Shortlist", "Excluded"]}

star["DimDate"]["date"] = star["DimDate"]["date"].dt.strftime("%Y-%m-%d")   # plain ISO dates for SQL
for name, df in {**star, **short}.items():
    df.to_csv(f"data/{name}.csv", index=False)
    print(name, len(df))
