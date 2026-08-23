# Complete Project Details: Automated LinkedIn Data Engineering Pipeline

## 1. Project Overview
This project is an enterprise-grade, fully automated, event-driven Data Engineering Pipeline built natively on AWS. It processes over 500MB of raw, fragmented LinkedIn job posting data (11 CSV files) from Kaggle, cleans it, transforms it using machine learning and mathematical models, and serves it into an interactive data visualization dashboard.

**Technologies Used:**
- **Storage:** Amazon S3 (Data Lake)
- **Automation:** AWS Lambda, AWS IAM, S3 Event Notifications
- **ETL Processing:** AWS Glue, Apache Spark (PySpark), PySpark MLlib
- **Data Warehouse/Querying:** AWS Athena, AWS Glue Data Catalog (Crawlers)
- **Visualization:** Python, Streamlit, Plotly, Boto3 SDK

---

## 2. System Architecture Workflow
The pipeline operates on a **Zero-Touch** principle. Once deployed, no human intervention is required to process new data.
1. **Trigger:** A new raw CSV file is dropped into `s3://your-linkedin-jobs-data-lake/raw/`.
2. **Event:** S3 instantly fires an `ObjectCreated` event to AWS Lambda.
3. **Execution:** The Lambda function (`linkedin-jobs-trigger-glue`) uses the Boto3 SDK to automatically start the AWS Glue ETL Job.
4. **Processing:** The PySpark Glue script reads all 11 tables, cleans the data, joins them, and writes the output as partitioned Parquet files back to S3.
5. **Cataloging:** The AWS Glue Crawler updates the Athena Data Catalog with the new schemas.
6. **Visualization:** The Streamlit Dashboard queries Athena live and updates its interactive charts.

---

## 3. Phase 1: Data Ingestion (Amazon S3)
The foundation of the architecture is an Amazon S3 Data Lake. 
- A designated S3 bucket (`your-linkedin-jobs-data-lake`) was created.
- The raw dataset, consisting of the massive `postings.csv` fact table and 10 mapping tables (e.g., `companies.csv`, `skills.csv`, `benefits.csv`), is uploaded into the `/raw` prefix.

---

## 4. Phase 2: Data Transformation & Feature Engineering (AWS Glue)
The core computational engine of this project is a PySpark script running on a serverless AWS Glue cluster. It reads the raw CSVs and performs 8 critical data engineering transformations:

1. **Strict Deduplication:** Enforces a `dropDuplicates` rule on the `job_id` column to guarantee data integrity.
2. **Timestamp Type Casting:** Converts messy UNIX epoch milliseconds (e.g., `16446937000`) into human-readable SQL `TIMESTAMP` objects.
3. **Dynamic Partition Extraction:** Extracts the `posting_year` and `posting_month` to physically partition the Parquet files in S3. This cloud optimization technique makes Athena queries 10x faster and significantly cheaper.
4. **Data Imputation (Experience Level):** Uses string matching to extract missing experience levels directly out of the job `title` (e.g., classifying titles with "Senior" as Senior level).
5. **Feature Engineering (Active Status):** Dynamically generates a boolean `is_active` column by checking if the `closed_time` field is null.
6. **Salary Normalization (Mathematical Model):** Unifies all salary numbers to a yearly standard. It calculates the median, multiplying `HOURLY` pay by 2080 hours, and `MONTHLY` pay by 12 months to allow true averaging.
7. **NLP Vectorization (TF-IDF):** Utilizes PySpark's Machine Learning library (`MLlib`) to tokenize the text `description` column, run `HashingTF`, and apply an Inverse Document Frequency (`IDF`) model to generate mathematical text vectors.
8. **Schema Conflict Resolution & 11-Table JOIN:** Dynamically identifies overlapping column names (like `zip_code`) across the 11 tables, drops the duplicates, and performs massive `LEFT JOIN` operations to create a single `master_postings` dataset.

*Final Output:* Exactly **123,849 clean, unique job records** are converted from slow CSV format into blazing-fast, columnar Parquet format in the `/processed` S3 folder.

---

## 5. Phase 3: Data Cataloging & Analytics (AWS Athena)
To make the Parquet files queryable via standard SQL, an **AWS Glue Crawler** (`linkedin-jobs-processed-crawler`) is utilized. It automatically infers the schema of the Parquet files and registers them in the `linkedin_jobs_db` database.

Serverless SQL queries are executed in **Amazon Athena**. Six core analytical queries were written to extract business intelligence:
1. **Remote vs On-site Breakdown:** Using the strict `remote_allowed` Boolean flag.
2. **Top 15 Most In-Demand Job Titles:** Ranking the highest volume roles.
3. **Top 10 Companies Actively Hiring:** Aggregating total open roles per enterprise.
4. **Salary by Experience Level:** Tracking the exact salary bumps from Entry Level to Senior.
5. **Top 10 Highest Paying Roles:** Filtered for statistical significance (minimum 20 postings).
6. **Top 15 Most Requested Skills:** Calculating the penetration percentage of specific tech skills across the entire job market.

---

## 6. Phase 4: Interactive Dashboard (Python Streamlit)
Because Amazon QuickSight requires a restrictive paid subscription, a custom Business Intelligence (BI) dashboard was engineered using Python.
- **Framework:** Streamlit for the web interface, Plotly for interactive graphing (using sleek dark-mode templates).
- **Backend Connection:** Uses the AWS `boto3` SDK to natively send SQL queries to Amazon Athena and retrieve data into Pandas DataFrames.
- **Performance Optimization:** Includes a `@st.cache_data(ttl=3600)` decorator. This caches Athena results for exactly 1 hour, providing instant page loads for the user while preventing massive AWS querying costs.

---



