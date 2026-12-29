# Sprocket Central: customer and sales analysis

An end-to-end analysis of the Sprocket Central dataset from KPMG's virtual experience (2017 data): data cleaning, dimensional modelling, statistical testing, SQL, a five-page Power BI dashboard and a written report.

> This is an independent portfolio project built on public sample data. It is not client work and is not affiliated with KPMG or Sprocket Central.

## Contents

1. [The business question](#the-business-question)
2. [Summary of findings](#summary-of-findings)
3. [The data](#the-data)
4. [Data quality problems and fixes](#data-quality-problems-and-fixes)
5. [Data model](#data-model)
6. [Methodology](#methodology)
7. [Results](#results)
8. [Recommendations](#recommendations)
9. [Dashboard](#dashboard)
10. [SQL](#sql)
11. [Repository structure](#repository-structure)
12. [How to reproduce](#how-to-reproduce)
13. [Limitations](#limitations)
14. [What I would do next](#what-i-would-do-next)
15. [Source and author](#source-and-author)

## The business question

Sprocket Central is a company that sells bikes and cycling accessories. Its marketing team has a list of 1,000 potential customers and wants to know whom to contact first.

To answer that, I first had to answer three smaller questions:

1. How did the business perform in 2017, and where does its profit come from?
2. What separates a valuable existing customer from the rest?
3. Given the answer to the second question, how should the 1,000 new customers be ranked?

## Summary of findings

- **Performance.** 2017 had 19,821 approved orders and about $10.8M in profit. 179 orders (0.9%) were cancelled. Average profit per order was $551.92.
- **No seasonality.** Monthly orders ranged from 1,558 to 1,756 around an average of 1,652. Month, weekday and quarter show no pattern, and online and offline orders earn about the same.
- **Products drive profit, not customers.** Standard bikes make up about 72% of orders and 74% of profit. Touring bikes are 6% of orders but 12% of profit, because a Touring order earns about $1,093 against $574 for Standard.
- **RFM did not predict repeat buying.** Customers scored Top on January to September data bought again in October to December at 75%, against 79% for Low.
- **Customer characteristics did not separate value.** Age, gender, wealth segment, industry, car ownership, state, past bike purchases, tenure and property valuation all failed to relate to profit per customer.
- **The new-customer list.** 960 of the 1,000 are eligible to contact. I ranked them by past bike purchases, but this is a weak signal that should be tested before it drives spending.

The negative results matter as much as the positive ones. Testing the obvious targeting ideas and reporting that they did not hold is the main point of this project.

## The data

The Kaggle copy of the dataset has four sheets.

| Sheet | Rows | What it holds |
|---|---|---|
| Transactions | 20,000 | Every order placed in 2017: customer, product details, list price, standard cost, online or offline, order status |
| CustomerDemographic | 4,000 | Existing customers: name, gender, date of birth, job and industry, wealth segment, tenure, car ownership |
| CustomerAddress | about 4,000 | State, postcode and property valuation for each customer |
| NewCustomerList | 1,000 | Potential customers to be ranked, with the same attributes plus past bike purchases |

Definitions used throughout:

- **Profit** for an order is `list_price - standard_cost`. The data has no quantities, discounts or marketing costs, so this is margin on the item sold.
- **Revenue** is the sum of list prices over approved orders.
- **Approved** orders exclude the 179 cancelled orders. All sales figures use approved orders unless stated.
- **Currency** is not stated in the dataset. Dollar signs assume Australian dollars, because every customer is in NSW, VIC or QLD.

## Data quality problems and fixes

The raw file needed real work before analysis. Cleaning is done in `python/clean_sprocket.py`, which also writes a `Cleaning_Log` sheet recording every fix.

| Issue | Rows affected | Fix |
|---|---|---|
| New-customer "score", "Rank" and "Value" columns built on `RANDBETWEEN`, so they were random | 1,000 | Removed. The ranking had no real basis |
| `default` column holding junk text, code strings and dates | 3,698 | Dropped the column |
| `product_id` is 0, or maps to several different products | 1,378 orders at ID 0 | Built my own product key |
| Missing product details, and so missing cost and profit | 197 orders | Labelled Unknown, profit left blank and excluded from profit by product |
| Missing online-order flag | 360 orders | Labelled Unknown |
| State written two ways (NSW and New South Wales, VIC and Victoria) | 168 addresses | Standardised to NSW and VIC |
| Gender recorded as U, plus labels F, Femal and M | 88 recorded as U | Mapped to Female, Male or Unknown |
| Impossible date of birth (1843) | 1 customer | Set to blank |
| Missing tenure | 87 customers | Left blank |
| Industry misspelt "Argiculture" | several rows | Corrected to Agriculture |
| Missing last name | 125 customers, 29 new customers | Labelled Unknown |
| Customer with orders but no demographic record | 1 customer, 3 orders | Added an Unknown customer so the sales still count |
| Customers with no address, and addresses with no customer | 4 and 3 | Kept customers (state Unknown), ignored orphan addresses |
| Deceased customers | 2 | Kept, but excluded from targeting |
| Cancelled orders | 179 | Kept and flagged, and excluded from sales metrics |

**Decisions I made on purpose:**

- I did not fill missing values with guesses. Text gaps are labelled Unknown and numeric gaps are left blank.
- I kept cancelled orders in the data with a flag instead of deleting them, so the cancellation rate can be measured.
- I removed the random new-customer scores instead of using them, since a rank built on random numbers is meaningless.

## Data model

The cleaned data is organised as a star schema, with one fact table of orders and three dimension tables.

```mermaid
erDiagram
    DimCustomer ||--o{ FactSales : customer_id
    DimProduct  ||--o{ FactSales : product_key
    DimDate     ||--o{ FactSales : date_key

    FactSales {
        int transaction_id
        int date_key
        int customer_id
        int product_key
        string order_status
        int is_approved
        string online_order
        float list_price
        float standard_cost
        float profit
    }
    DimCustomer {
        int customer_id
        string gender
        int age
        string age_band
        string wealth_segment
        string job_industry_category
        string owns_car
        string state
        string rfm_segment
    }
    DimProduct {
        int product_key
        string brand
        string product_line
        string product_class
        string product_size
        float list_price
        float standard_cost
    }
    DimDate {
        int date_key
        date date
        string month_name
        string quarter
        string weekday_name
        int is_weekend
    }
```

Design notes:

- **Why my own `product_key`.** The original `product_id` could not identify a product. The key is one number for each unique mix of brand, product line, class, size, list price and standard cost. A brand therefore has many keys (Solex has 23). Reports group by `brand`, so only one Solex bar appears.
- **Unknown rows.** Product key 0 is the Unknown product (197 orders). One Unknown customer covers the three orders with no demographic record. Both keep every sale in the totals.
- **New customers sit outside the star.** They have no orders or customer IDs, so the `Shortlist` and `Excluded` tables stand alone.

## Methodology

### Customer value (RFM)

Each customer with at least one approved order is scored on three measures:

- **Recency:** days since the last approved order, counted from 31 December 2017.
- **Frequency:** number of approved orders.
- **Monetary:** total profit from approved orders.

Each measure is split into four equal groups (1 to 4, ties broken by customer ID). The three scores are added to give a total from 3 to 12, then grouped: Low (5 or less), Fair (6 to 7), Good (8 to 9) and Top (10 to 12).

### Holdout test: does RFM predict the future?

An RFM segment is built from past profit, so it will always look good on past profit. The fair test is whether it predicts what happens next:

1. Score every customer using only orders up to 30 September 2017, with recency counted from that date.
2. Check who placed at least one approved order between 1 October and 31 December.
3. Compare the repeat rate across segments.

### Do customer characteristics separate value?

Profit per customer was compared across groups of each characteristic, using the Kruskal-Wallis test, which does not assume a normal distribution (groups under 30 customers were skipped). Numeric characteristics were checked with Spearman correlation. I used 0.05 as the threshold and ran nine comparisons in all, so one result under 0.05 by chance is expected.

### Time patterns

Chi-square tests checked whether orders differ by month (adjusted for days in the month), by weekday, and whether the cancellation rate differs by month.

### New-customer shortlist

Rules applied in order:

1. Remove deceased customers (0 on the list).
2. Remove customers under 18 (23).
3. Remove customers with no date of birth, since adult status cannot be confirmed (17).
4. Rank the remaining 960 by `past_3_years_bike_related_purchases`.
5. Group into tiers: High (72 or more purchases, the top quarter), Low (under 27, the bottom quarter) and Medium for the rest.

Customers with the same purchase count share a rank.

## Results

### Product mix

| Brand | Profit | Avg profit per order |
|---|---|---|
| WeareA2B | $2.73M | $836 |
| Solex | $2.39M | $567 |
| Trek Bicycles | $1.82M | $615 |
| Giant Bicycles | $1.56M | $475 |
| OHM Cycles | $1.47M | $488 |
| Norco Bicycles | $0.86M | $298 |

| Product line | Share of orders | Share of profit | Avg profit per order |
|---|---|---|---|
| Standard | 71.6% | 74.4% | $574 |
| Road | 20.0% | 12.8% | $353 |
| Touring | 6.2% | 12.4% | $1,093 |
| Mountain | 2.1% | 0.4% | $96 |

### Customer value

| RFM segment | Customers | Avg profit in 2017 |
|---|---|---|
| Low | 883 | $1,433 |
| Fair | 840 | $2,435 |
| Good | 868 | $3,460 |
| Top | 902 | $5,009 |

These differ only because the score includes profit. The holdout test shows they do not predict anything:

| Segment (scored Jan to Sep) | Customers | Bought again in Oct to Dec | Avg profit in Oct to Dec |
|---|---|---|---|
| Low | 900 | 79% | $820 |
| Fair | 810 | 76% | $774 |
| Good | 804 | 77% | $804 |
| Top | 942 | 75% | $769 |

| Characteristic | Result |
|---|---|
| Wealth segment | No difference (p = 0.97) |
| Industry | No difference (p = 0.98) |
| Age band | Not significant (p = 0.12). The 70+ group averages $3,500 against about $3,100 elsewhere |
| Car ownership | No difference (p = 0.64) |
| State | No difference (p = 0.59) |
| Gender | p = 0.039, but only because 77 customers with unknown gender average more. Female and male differ by about $70. With nine tests, one result under 0.05 is expected by chance |
| Past bike purchases, tenure, property valuation | Correlations of 0.03, 0.01 and -0.03 |

A pattern this flat across every attribute is unusual in real sales data. It is what generated or heavily anonymised data often looks like, though I cannot confirm that for this dataset.

### Time patterns

| Check | Result |
|---|---|
| Orders by month | 1,558 (Sep) to 1,756 (Oct), average 1,652 approved orders. Not significant (p = 0.06, tested on all orders including cancelled) |
| Orders by weekday | No pattern (p = 0.78) |
| Cancellation rate by month | About 1% every month (p = 0.44) |
| Online vs offline | Near-even split, about $550 profit per order either way |

### New customers

| Step | Customers |
|---|---|
| Received | 1,000 |
| Under 18 | 23 |
| No date of birth | 17 |
| Deceased | 0 |
| **Shortlist** | **960** |

Tiers: High 246, Medium 477, Low 237. By state: NSW 487, VIC 253, QLD 220. By wealth segment: Mass 487, High Net Worth 246, Affluent 227.

## Recommendations

1. Contact the 960 eligible customers and keep the 40 excluded customers off the list.
2. Test the tiers before relying on them. Send the same offer to equal random samples from each tier and compare response and spend. If the tiers respond alike, treat the shortlist as one audience.
3. Build campaigns around Standard bikes for volume, and test Touring bikes as a premium offer. Review whether Mountain bikes earn their shelf space.
4. Do not plan around seasonality, because demand is flat.
5. Improve the data: add quantities, marketing cost, sales channel by customer, income, and several years of history.

## Dashboard

A five-page Power BI report in `powerbi/`, built on the star schema with a KPMG-blue theme. **No Power BI needed to view it: open [`powerbi/Sprocket_Central_Dashboard.pdf`](powerbi/Sprocket_Central_Dashboard.pdf) for all five pages.**

| Page | What it answers |
|---|---|
| Overview | Headline KPIs, monthly orders (flat), online vs offline, profit by brand |
| Product mix | Brand by product-line matrix, share of orders vs share of profit, volume vs profit per order |
| Customers | RFM segments, profit by wealth segment, age band and industry, and the holdout result |
| New customers | The 1,000 to 960 funnel, shortlist by state, tier and wealth segment, and the ranked list |
| Method | Cleaning log, tests run, star schema and assumptions |

![Overview page](images/dashboard-overview.png)
![Product mix page](images/dashboard-product-mix.png)
![Customers page](images/dashboard-customers.png)
![New customers page](images/dashboard-new-customers.png)
![Method page](images/dashboard-method.png)

All measures count approved orders only. The `.pbix` file points at the Excel files from the Python scripts, so update the data source paths (Home, Transform data, Data source settings) if you open it on another machine.

## SQL

Ten commented queries in `sql/sprocket_queries_duckdb.sql` repeat the main analysis in SQL, using joins, CTEs, window functions and `NTILE`. They cover:

1. Headline numbers and cancel rate
2. Orders and profit by month
3. Profit by brand with share of total
4. Average profit per order, brand by product line
5. Share of orders vs share of profit by product line
6. RFM segments for the full year
7. The holdout test
8. Average profit per customer by wealth segment
9. The new-customer funnel and shortlist by state and tier
10. Integrity checks (every row should return 0)

The headline numbers agree across Python, SQL and Power BI.

## Repository structure

```
sprocket-central-analysis/
├── README.md
├── requirements.txt
├── data/                      six modelled tables as CSV
├── python/
│   ├── clean_sprocket.py      cleaning and transformation, writes the cleaning log
│   ├── build_star_schema.py   fact and dimension tables
│   ├── build_shortlist.py     new-customer shortlist and summaries
│   ├── export_csv.py          writes the tables to data/
│   └── statistical_tests.py   reproduces every p-value in the report
├── sql/
│   ├── load_data.sql          builds the DuckDB database from data/
│   └── sprocket_queries_duckdb.sql
├── powerbi/                   .pbix, theme files and Sprocket_Central_Dashboard.pdf
├── report/                    the written report (PDF)
├── results/                   output of the SQL queries
└── images/                    dashboard screenshots
```

## How to reproduce

Run everything from the repo's top folder. You need Python 3.10 or later and the [DuckDB command-line tool](https://duckdb.org/docs/installation).

```
pip install -r requirements.txt
```

**Option A: start from the modelled data (quickest).** The CSVs are already in `data/`.

```
duckdb sprocket.duckdb -f sql/load_data.sql
duckdb sprocket.duckdb -box -f sql/sprocket_queries_duckdb.sql
```

The loader builds the database on your own DuckDB version, so there is no database file in the repo. It also prints row counts as a check: 20,000, 4,001, 104, 365, 960 and 40.

**Option B: rebuild everything from the source workbook.**

1. Download the workbook from the source link below and save it here as `KPMG_Dataset.xlsx`.
2. Run the scripts in this order:

```
python python/clean_sprocket.py
python python/build_star_schema.py
python python/build_shortlist.py
python python/export_csv.py
python python/statistical_tests.py
```

3. Then run the two DuckDB commands from option A.

## Limitations

- The data covers 2017 only, so a single year cannot show trends or true seasonality.
- Profit is list price minus standard cost for each item. It leaves out quantities, discounts and marketing costs.
- 197 orders have no product details or cost, so they are excluded from profit by product.
- The currency is assumed to be Australian dollars.
- The holdout test is one split of the year. A different split could give slightly different rates.
- RFM segments and shortlist tiers use quartiles, which are conventions and not findings.
- The shortlist ranking rests on past bike purchases, which showed no link to value among existing customers.

## What I would do next

- Run the proposed tier test on a small campaign to see whether the ranking means anything.
- Rebuild the analysis on several years of data to check seasonality and repeat buying properly.
- Add quantities, discounts and marketing cost, so profit reflects real margin.
- Compare the pattern with real customer data to see whether the flat results are a feature of this dataset.

## Source and author

- Dataset: KPMG virtual experience (Sprocket Central), Kaggle copy: https://www.kaggle.com/datasets/emmanuelavogo/kpmg-virtual-internship-project-task-1
- Author: Adewoye Ayomide. Portfolio: https://adewoye-ayomide.vercel.app
