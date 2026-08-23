# Comprehensive Project Study Guide
**Automated Event-Driven LinkedIn Data Engineering Pipeline**

This document is designed to help you fully understand every aspect of the project so you can easily explain it to your professor, answer questions, and defend your architectural choices.

---

## 1. What is the Dataset About?
The raw dataset is the **LinkedIn Job Postings (2023-2024)** dataset sourced from Kaggle (author: arshkon). 
- **Size & Complexity:** It contains over 500MB of data distributed across **11 fragmented CSV files**.
- **The Data:** The core file is `postings.csv` (the "fact" table), which contains the job titles, descriptions, and salary numbers. The other 10 files are "mapping" tables (dimensions) that contain metadata about the companies hiring, the skills required, the benefits offered, and the industries involved.
- **The Challenge:** In its raw form, the data is entirely relational but disconnected. You cannot see what skills a company wants without writing complex multi-file joins.

---

## 2. What Problem Did We Solve?
We solved three massive enterprise problems:
1. **Raw Data Chaos:** The 11 raw CSV files were messy, full of duplicates, missing values, and incompatible date formats. They were impossible to query directly for business intelligence.
2. **Manual ETL Bottleneck:** Traditional data processing requires a human to manually run a script every time new data arrives. We solved this by building a **Zero-Touch Automated Pipeline**.
3. **Lack of Business Insight:** Raw text files don't tell a story. We needed to transform this text into mathematical insights (like average salary, skill penetration, and remote work trends) and present it on a live dashboard.

---

## 3. Why Did We Use This Specific Architecture?
We built a **Serverless, Event-Driven Data Lakehouse** on AWS. Here is how it works and *why* we chose it:
- **Amazon S3 (Data Lake):** S3 is cheap, infinite storage. We use it to hold both the raw messy CSVs and the clean processed Parquet files.
- **AWS Lambda (Event-Driven Automation):** Instead of manually clicking "run", we programmed S3 to instantly trigger a Lambda function whenever a new file is uploaded. This makes the pipeline "Event-Driven" and fully automated.
- **AWS Glue & PySpark (Serverless ETL):** We used PySpark because it handles massive datasets via distributed computing. We ran it on AWS Glue because it is "serverless"â€”meaning we don't have to maintain or pay for idle servers.
- **AWS Athena (Data Warehouse):** Instead of loading the data into an expensive traditional SQL database, Athena allows us to run standard SQL queries *directly* on the files sitting in S3. 

---

## 4. Deep Dive: The 8 Transformations (What we did & Why)
When explaining the PySpark script (`glue_etl_job.py`) to your professor, focus on these 8 transformations:

1. **Strict Deduplication**
   - *What:* Used `dropDuplicates()` on the `job_id` column.
   - *Why:* To guarantee data integrity. If the same job is in the dataset twice, it will artificially inflate the average salary and job counts.
2. **Timestamp Casting**
   - *What:* Converted raw UNIX epoch milliseconds (e.g., `16446937000`) into SQL `TIMESTAMP` objects.
   - *Why:* Epoch numbers are unreadable to humans and BI tools. 
3. **Dynamic Partition Extraction**
   - *What:* Extracted the `posting_year` and `posting_month` to physically partition the Parquet files into separate folders in S3.
   - *Why:* **Cost Optimization.** Athena charges by the amount of data scanned. By partitioning by month, Athena only scans the specific folder for that month, making queries 10x faster and cheaper.
4. **Experience Level Imputation**
   - *What:* Used Regex (string matching) to extract missing experience levels from the job `title`.
   - *Why:* Over 40% of the raw data was missing the `experience_level`. We salvaged this data by programming the script to read the job title (e.g., if it says "Senior Software Engineer", the script fills in "Senior").
5. **Active Status Flag (Feature Engineering)**
   - *What:* Created a boolean `is_active` column.
   - *Why:* To easily filter out jobs that are no longer hiring by checking if the `closed_time` column is null.
6. **Salary Normalization & Outlier Detection (Mathematical Model)**
   - *What:* Multiplied `HOURLY` pay by 2080 hours, and `MONTHLY` pay by 12 months. **Crucially, we implemented a Smart Outlier Detection algorithm** to catch human HR typos (e.g., if an HR person typed $50,000 but selected HOURLY, the algorithm catches that $50,000 > $300/hr and automatically treats it as YEARLY).
   - *Why:* You cannot calculate an "Average Salary" if some jobs pay $50 an hour and others pay $100,000 a year. We mathematically unified all pay into a yearly standard. The outlier detection was required because without it, HR typos were creating massive anomalies (like Internships mathematically averaging $968,000/year) which completely skewed the dashboard visualizations.
7. **NLP Vectorization (TF-IDF)**
   - *What:* Used PySpark Machine Learning (`MLlib`) to apply HashingTF and IDF to the `description` column.
   - *Why:* This converts unstructured text (job descriptions) into mathematical vectors, allowing future Machine Learning models to analyze which hidden keywords lead to higher salaries.
8. **11-Table Mega JOIN & Schema Resolution**
   - *What:* Dropped colliding columns (like `zip_code` which existed in both the companies and postings files) and executed a `LEFT JOIN`.
   - *Why:* Parquet crashes if it detects two columns with the exact same name. We had to programmatically resolve this schema conflict to merge all 11 tables into a single `master_postings` dataset.

---

## 5. What is the Dashboard Explaining to Us?
Because Amazon QuickSight required a paid subscription, we engineered a **Python Streamlit Dashboard** (`dashboard.py`). It uses the `boto3` SDK to send SQL queries to Athena live.

**Key Insights the Dashboard Reveals:**
- **Work Setup Distribution:** It exposes the reality of the post-pandemic job market. It shows that 87.7% of jobs are On-site/Hybrid, and only a tiny 12.3% are truly Remote.
- **Top Hiring Enterprises:** It aggregates data to show which specific companies (e.g., Liberty Healthcare) have the highest volume of open roles.
- **Salary by Experience Level:** It proves the monetary value of seniority, showing exact average salary jumps from Entry-Level up to Senior/Lead roles.
- **In-Demand Skills:** It ranks the exact tech skills the market is asking for, allowing students or job-seekers to know exactly what to learn.

**Dashboard Optimization:** We added `@st.cache_data(ttl=3600)` to the dashboard. This caches the Athena query results for 1 hour. *Why?* Because querying AWS Athena costs money every single time a chart loads. Caching makes the dashboard instant and practically free to run.

---
*Final Result:* You successfully took 500MB of messy CSVs, built a cloud-native automated infrastructure, cleaned it using advanced PySpark rules, and served it to a beautiful BI dashboard. Exactly **123,849** records survived the strict cleaning process.

