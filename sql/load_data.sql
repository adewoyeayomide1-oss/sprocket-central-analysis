-- Builds the Sprocket Central database from the CSV files in the data folder.
-- Run from the project folder:  duckdb sprocket.duckdb -f load_data.sql

CREATE OR REPLACE TABLE FactSales   AS SELECT * FROM read_csv_auto('data/FactSales.csv');
CREATE OR REPLACE TABLE DimCustomer AS SELECT * FROM read_csv_auto('data/DimCustomer.csv');
CREATE OR REPLACE TABLE DimProduct  AS SELECT * FROM read_csv_auto('data/DimProduct.csv');
CREATE OR REPLACE TABLE DimDate     AS SELECT * FROM read_csv_auto('data/DimDate.csv');
CREATE OR REPLACE TABLE Shortlist   AS SELECT * FROM read_csv_auto('data/Shortlist.csv');
CREATE OR REPLACE TABLE Excluded    AS SELECT * FROM read_csv_auto('data/Excluded.csv');

-- Check the load: expect 20000, 4001, 104, 365, 960 and 40
SELECT 'FactSales' AS table_name, COUNT(*) AS row_count FROM FactSales
UNION ALL SELECT 'DimCustomer', COUNT(*) FROM DimCustomer
UNION ALL SELECT 'DimProduct',  COUNT(*) FROM DimProduct
UNION ALL SELECT 'DimDate',     COUNT(*) FROM DimDate
UNION ALL SELECT 'Shortlist',   COUNT(*) FROM Shortlist
UNION ALL SELECT 'Excluded',    COUNT(*) FROM Excluded;
