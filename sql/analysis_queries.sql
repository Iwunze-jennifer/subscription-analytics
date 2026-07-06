/* ============================================================
   StreamlineHQ - Subscription Customer Analysis
   Dialect: T-SQL (Microsoft SQL Server)
   Table:   dbo.customers (500,000 cleaned customer records)

   This file follows the actual order I worked in, including the
   point where the analysis exposed a data-quality problem that
   sent me back to the Python cleaning stage.
   ============================================================ */


/* ---------- Setup checks & renaming the imported table ---------- */
SELECT COUNT(*) AS total_customers FROM dbo.customers;
SELECT TOP 10 * FROM dbo.customers;

-- The import wizard kept the long filename, so I renamed the table
SELECT name FROM sys.tables;
EXEC sp_rename 'subscription_customers_cleaned', 'customers';

SELECT COUNT(*) AS total_customers FROM dbo.customers;


/* ---------- Which channels bring in customers who stick,
              and which bring churners? ---------- */
SELECT
    Acquisition_Channel,
    COUNT(*) AS total_customers,
    SUM(CASE WHEN Churn_Status = 'Churned' THEN 1 ELSE 0 END) AS churned,
    CAST(100.0 * SUM(CASE WHEN Churn_Status = 'Churned' THEN 1 ELSE 0 END)
         / COUNT(*) AS DECIMAL(5,2)) AS churn_rate_pct
FROM dbo.customers
WHERE Acquisition_Channel IS NOT NULL
    AND Churn_Status IS NOT NULL
GROUP BY Acquisition_Channel
ORDER BY churn_rate_pct DESC;


/* ---------- Where does our revenue come from,
              and what's a customer worth by tier? ---------- */
SELECT
    Subscription_Tier,
    COUNT(*) AS customers,
    CAST(AVG(Monthly_Spend) AS DECIMAL(10,2)) AS avg_monthly_spend,
    CAST(SUM(Monthly_Spend) AS DECIMAL(12,2)) AS total_monthly_revenue,
    CAST(AVG(Tenure_Months) AS DECIMAL(5,1)) AS avg_tenure
FROM dbo.customers
WHERE Monthly_Spend IS NOT NULL
GROUP BY Subscription_Tier
ORDER BY total_monthly_revenue DESC;


/* ---------- Top 5 highest-spending customers in each region.
              The retention team wants a priority list.
              (CTE + ROW_NUMBER window function) ---------- */
WITH RankedCustomers AS (
    SELECT
        Customer_ID,
        Region,
        Subscription_Tier,
        Monthly_Spend,
        Churn_Status,
        ROW_NUMBER() OVER (
            PARTITION BY Region
            ORDER BY Monthly_Spend DESC
        ) AS spend_rank
    FROM dbo.customers
    WHERE Monthly_Spend IS NOT NULL
)
SELECT Region, spend_rank, Customer_ID, Subscription_Tier, Monthly_Spend, Churn_Status
FROM RankedCustomers
WHERE spend_rank <= 5
ORDER BY Region, spend_rank;


/* ---------- I noticed some high-value customers churned, so I
              wanted to see them at a glance and find possible reasons. ---------- */
WITH HighValueChurned AS (
    SELECT
        Customer_ID,
        Region,
        Subscription_Tier,
        Acquisition_Channel,
        Monthly_Spend,
        Tenure_Months,
        Support_Tickets,
        ROW_NUMBER() OVER (ORDER BY Monthly_Spend DESC) AS spend_rank
    FROM dbo.customers
    WHERE Churn_Status = 'Churned'
        AND Monthly_Spend IS NOT NULL
)
SELECT
    spend_rank,
    Customer_ID,
    Region,
    Subscription_Tier,
    Acquisition_Channel,
    Monthly_Spend,
    Tenure_Months,
    Support_Tickets
FROM HighValueChurned
WHERE spend_rank <= 50
ORDER BY spend_rank;

/* On running the query above, I caught a data-entry corruption that
   survived the first cleaning pass by cross-checking spend against
   subscription tier. The 'Basic' plan subscribers were topping the
   list, which doesn't seem right. I dropped my table, went back to
   Python to fix the cleaning, and re-imported. */


/* ---------- Which channel gives us the best customers -
              high spend AND low churn? This decides where the
              marketing budget goes. (channel value score) ---------- */
WITH ChannelStats AS (
    SELECT
        Acquisition_Channel,
        COUNT(*) AS customers,
        AVG(Monthly_Spend) AS avg_spend,
        100.0 * SUM(CASE WHEN Churn_Status = 'Churned' THEN 1 ELSE 0 END)
            / COUNT(*) AS churn_rate
    FROM dbo.customers
    WHERE Acquisition_Channel IS NOT NULL
        AND Churn_Status IS NOT NULL
        AND Monthly_Spend IS NOT NULL
    GROUP BY Acquisition_Channel
)
SELECT
    Acquisition_Channel,
    customers,
    CAST(avg_spend AS DECIMAL(10,2)) AS avg_spend,
    CAST(churn_rate AS DECIMAL(5,2)) AS churn_rate_pct,
    CAST(avg_spend * (1 - churn_rate/100) AS DECIMAL(10,2)) AS value_score
FROM ChannelStats
ORDER BY value_score DESC;

/* Result: Email wins on value score (avg_spend 31.71, churn 23.07%,
   value_score 24.39) - steady spend plus decent retention. */


/* ---------- Dropped and re-imported the cleaned table after the
              Python fix, then re-ran the high-value churners check ---------- */
-- DROP TABLE dbo.customers;   -- (run before re-importing)

WITH HighValueChurned AS (
    SELECT
        Customer_ID, Region, Subscription_Tier, Acquisition_Channel,
        Monthly_Spend, Tenure_Months, Support_Tickets,
        ROW_NUMBER() OVER (ORDER BY Monthly_Spend DESC) AS spend_rank
    FROM dbo.customers
    WHERE Churn_Status = 'Churned'
        AND Monthly_Spend IS NOT NULL
)
SELECT spend_rank, Customer_ID, Region, Subscription_Tier,
       Acquisition_Channel, Monthly_Spend, Tenure_Months, Support_Tickets
FROM HighValueChurned
WHERE spend_rank <= 20
ORDER BY spend_rank;
-- After the fix, the top spenders are all Premium - as they should be.


/* ---------- Query optimisation through indexing ----------
   Measure before, add a covering index, measure after.
   Result: logical reads dropped from ~7,800 to 180,
   and query time fell by over 90%. */
SET STATISTICS TIME ON;
SET STATISTICS IO ON;

-- BEFORE (full table scan):
SELECT
    Acquisition_Channel,
    COUNT(*) AS customers,
    AVG(Monthly_Spend) AS avg_spend
FROM dbo.customers
WHERE Acquisition_Channel = 'Paid Search'
    AND Churn_Status = 'Churned'
GROUP BY Acquisition_Channel;

-- Create a covering index on the filter columns:
CREATE INDEX idx_channel_churn
ON dbo.customers (Acquisition_Channel, Churn_Status)
INCLUDE (Monthly_Spend);

-- AFTER (same query, now uses the index):
SELECT
    Acquisition_Channel,
    COUNT(*) AS customers,
    AVG(Monthly_Spend) AS avg_spend
FROM dbo.customers
WHERE Acquisition_Channel = 'Paid Search'
    AND Churn_Status = 'Churned'
GROUP BY Acquisition_Channel;

SET STATISTICS TIME OFF;
SET STATISTICS IO OFF;


/* ============================================================
   SUMMARY EXTRACTS FOR THE EXCEL DASHBOARD
   ============================================================ */

/* Extract 1 - channel summary */
SELECT
    Acquisition_Channel,
    COUNT(*) AS customers,
    SUM(CASE WHEN Churn_Status='Churned' THEN 1 ELSE 0 END) AS churned,
    CAST(100.0*SUM(CASE WHEN Churn_Status='Churned' THEN 1 ELSE 0 END)/COUNT(*) AS DECIMAL(5,2)) AS churn_rate_pct,
    CAST(AVG(Monthly_Spend) AS DECIMAL(10,2)) AS avg_spend
FROM dbo.customers
WHERE Acquisition_Channel IS NOT NULL AND Churn_Status IS NOT NULL
GROUP BY Acquisition_Channel
ORDER BY churn_rate_pct DESC;

/* Extract 2 - tier summary */
SELECT
    Subscription_Tier,
    COUNT(*) AS customers,
    CAST(AVG(Monthly_Spend) AS DECIMAL(10,2)) AS avg_spend,
    CAST(SUM(Monthly_Spend) AS DECIMAL(12,2)) AS total_revenue,
    CAST(AVG(Tenure_Months) AS DECIMAL(5,1)) AS avg_tenure
FROM dbo.customers
WHERE Monthly_Spend IS NOT NULL
GROUP BY Subscription_Tier
ORDER BY total_revenue DESC;

/* Extract 3 - monthly signups & revenue trend */
SELECT
    FORMAT(Signup_Date, 'yyyy-MM') AS signup_month,
    COUNT(*) AS new_customers,
    CAST(SUM(Monthly_Spend) AS DECIMAL(12,2)) AS revenue_added
FROM dbo.customers
WHERE Signup_Date IS NOT NULL AND Monthly_Spend IS NOT NULL
GROUP BY FORMAT(Signup_Date, 'yyyy-MM')
ORDER BY signup_month;

/* Sample extract (random 100 rows) for the dashboard slicers.
   ORDER BY NEWID() gives a random sample. */
SELECT TOP 100
    Customer_ID,
    Region,
    Acquisition_Channel,
    Subscription_Tier,
    Monthly_Spend,
    Tenure_Months,
    Support_Tickets,
    Churn_Status,
    FORMAT(Signup_Date, 'yyyy-MM') AS Signup_Month
FROM dbo.customers
WHERE Monthly_Spend IS NOT NULL
    AND Acquisition_Channel IS NOT NULL
    AND Churn_Status IS NOT NULL
    AND Signup_Date IS NOT NULL
ORDER BY NEWID();
