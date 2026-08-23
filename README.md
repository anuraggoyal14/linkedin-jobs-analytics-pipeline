# LinkedIn Jobs Analytics Pipeline

## Overview
A serverless AWS data engineering pipeline for LinkedIn job-posting analytics using PySpark, Glue, Lambda, Athena, and Streamlit.

## Problem Statement
The raw dataset consists of scattered, unstructured, and noisy information across multiple fragmented files. This pipeline addresses the need for a cohesive, scalable, and automated approach to ingest, clean, and transform these disparate files into a unified core analytical dataset, allowing users to extract insights regarding skills, salaries, and remote work trends.

## Architecture

```mermaid
flowchart TD
    A["Raw CSV files"] --> B["Amazon S3"]
    B --> C["S3 event"]
    C --> D["AWS Lambda"]
    D --> E["AWS Glue and PySpark"]
    E --> F["Partitioned Parquet"]
    F --> G["Glue Catalog and Athena"]
    G --> H["Streamlit and Plotly dashboard"]
```

## Technology Stack
- **Data Lake & Storage**: Amazon S3
- **ETL & Processing**: AWS Glue, Apache Spark (PySpark)
- **Event Automation**: AWS Lambda, S3 Event Notifications
- **Data Cataloging & Querying**: AWS Glue Data Catalog, Amazon Athena
- **Visualization**: Python, Streamlit, Plotly
- **Infrastructure Scripting**: PowerShell, AWS CLI

## Repository Structure

```text
linkedin-jobs-analytics-pipeline/
├── app/
│   └── dashboard.py
├── etl/
│   └── glue_etl_job.py
├── lambda/
│   └── lambda_function.py
├── sql/
│   └── analytical_queries.sql
├── infrastructure/
│   ├── scripts/
│   └── policies/
├── docs/
│   └── project-presentation.pdf
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

## Dataset Source and Setup
The pipeline processes the LinkedIn Job Postings (2023-2024) dataset from Kaggle.
- **Source count**: The dataset contains approximately 533 MB of data and 123,849 job postings across 11 CSV files.
- **Note on Dataset**: The raw dataset is not included in this repository due to size constraints. You can download it directly from Kaggle and upload the CSVs to the `raw/` prefix of your configured S3 bucket.

## Local Dashboard Instructions
To run the analytics dashboard locally:
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure AWS credentials (`~/.aws/credentials`).
3. Run the application:
   ```bash
   streamlit run app/dashboard.py
   ```

## AWS Deployment Overview
1. Create your Amazon S3 data lake bucket.
2. Edit the `.example.json` IAM policies in `infrastructure/policies/` with your `<AWS_ACCOUNT_ID>` and deploy them.
3. Use the scripts in `infrastructure/scripts/` to provision the AWS Lambda function and the AWS Glue job.
4. Upload the dataset to your S3 bucket to trigger the pipeline automatically via S3 object created events.

## Analytics Produced
The pipeline reads 11 data sources and creates core and aggregated analytical datasets covering:
- **Work Setup Distribution** (Remote vs. On-site)
- **In-Demand Skills & Top Job Titles**
- **Hiring Company Volumes**
- **Salary by Experience Level**

## NLP Feature Engineering
PySpark MLlib TF-IDF vectorization converts job descriptions into numerical features for downstream salary prediction, role clustering, and recommendation experiments.

## Current Limitations
- Parquet partitioning is partitioned by Year/Month. Depending on the query volume, further granular partitioning might be needed.
- No predictive model is currently deployed; the TF-IDF vectors are prepared for future usage.
- Error handling in Lambda relies on basic standard logging without an advanced Dead Letter Queue mechanism.

## Future Enhancements
- Expand downstream machine-learning capabilities using the TF-IDF features.
- Incorporate comprehensive IaC templates (e.g., Terraform or AWS CDK) for one-click deployment.
- Integrate automated testing for PySpark logic and data quality checks before the Athena catalog update.

## Project History
Originally developed as an academic data engineering project in early 2026 and first published to GitHub in August 2026. The repository is being incrementally improved with better configuration, testing and downstream machine-learning capabilities.

## Presentation
For a high-level overview of this project, please view the [Project Presentation](docs/project-presentation.pdf) included in the `docs/` folder.
