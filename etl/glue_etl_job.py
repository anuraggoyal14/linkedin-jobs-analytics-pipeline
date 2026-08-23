import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql.functions import col, trim, when, from_unixtime, lower, year, month, count, avg, round, lit
from pyspark.ml.feature import Tokenizer, HashingTF, IDF

args = getResolvedOptions(sys.argv, ['JOB_NAME'])
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args['JOB_NAME'], args)

s3_raw_path = "s3://your-linkedin-jobs-data-lake/raw"
s3_processed_path = "s3://your-linkedin-jobs-data-lake/processed"

def read_csv(path):
    print(f"Reading {path}...")
    return spark.read.option("header", "true") \
                     .option("inferSchema", "true") \
                     .option("multiLine", "true") \
                     .option("escape", '"') \
                     .csv(f"{s3_raw_path}/{path}")

try:
    # 1. Load DataFrames (11 Tables)
    postings = read_csv("postings.csv")
    companies = read_csv("companies/companies.csv")
    company_industries = read_csv("companies/company_industries.csv")
    company_specialities = read_csv("companies/company_specialities.csv")
    employee_counts = read_csv("companies/employee_counts.csv")
    benefits = read_csv("jobs/benefits.csv")
    job_industries = read_csv("jobs/job_industries.csv")
    job_skills = read_csv("jobs/job_skills.csv")
    salaries = read_csv("jobs/salaries.csv")
    industries = read_csv("mappings/industries.csv")
    skills = read_csv("mappings/skills.csv")

    # 2. Advanced Data Cleaning on Postings
    # Drop strict duplicates
    if "job_id" in postings.columns:
        postings = postings.dropDuplicates(["job_id"])

    # Timestamp casting
    time_cols = ["original_listed_time", "expiry", "closed_time", "listed_time"]
    for tc in time_cols:
        if tc in postings.columns:
            postings = postings.withColumn(tc, from_unixtime(col(tc) / 1000).cast("timestamp"))

    # Extract Year and Month for Partitioning
    if "listed_time" in postings.columns:
        postings = postings.withColumn("posting_year", year(col("listed_time"))) \
                           .withColumn("posting_month", month(col("listed_time")))

    # Standardize Work Type
    if "work_type" in postings.columns:
        postings = postings.withColumn("work_type", 
            when(lower(col("work_type")).like("%remote%"), "Remote")
            .when(lower(col("work_type")).like("%hybrid%"), "Hybrid")
            .otherwise("On-site")
        )

    # Extract Experience Level
    if "formatted_experience_level" in postings.columns:
        postings = postings.withColumn("experience_level", 
            when(col("formatted_experience_level").isNotNull(), col("formatted_experience_level"))
            .when(lower(col("title")).like("%senior%"), "Senior")
            .when(lower(col("title")).like("%lead%"), "Senior")
            .when(lower(col("title")).like("%manager%"), "Mid-Senior level")
            .when(lower(col("title")).like("%junior%"), "Entry level")
            .otherwise("Entry level")
        )

    # Active vs Closed Flag
    if "closed_time" in postings.columns:
        postings = postings.withColumn("is_active", col("closed_time").isNull())

    # Mathematical Models: Salary Normalization
    if "med_salary" in postings.columns and "pay_period" in postings.columns:
        # Calculate med_salary if missing but min/max exist
        postings = postings.withColumn("calc_med_salary",
            when(col("med_salary").isNotNull(), col("med_salary"))
            .when(col("max_salary").isNotNull() & col("min_salary").isNotNull(), (col("max_salary") + col("min_salary")) / 2)
            .otherwise(0.0)
        )
        # Apply normalization formula with Smart Outlier Detection to fix HR typos
        postings = postings.withColumn("normalized_yearly_salary",
            # If HOURLY is listed as > $300, it's a typo. The HR person meant Yearly.
            when((col("pay_period") == "HOURLY") & (col("calc_med_salary") > 300), col("calc_med_salary"))
            .when(col("pay_period") == "HOURLY", col("calc_med_salary") * 2080)
            # If MONTHLY is listed as > $40,000, it's a typo. They meant Yearly.
            .when((col("pay_period") == "MONTHLY") & (col("calc_med_salary") > 40000), col("calc_med_salary"))
            .when(col("pay_period") == "MONTHLY", col("calc_med_salary") * 12)
            .when(col("pay_period") == "YEARLY", col("calc_med_salary"))
            .otherwise(0.0)
        )

    # Mathematical Models: TF-IDF Skill Extraction on Description
    if "description" in postings.columns:
        tokenizer = Tokenizer(inputCol="description", outputCol="words")
        wordsData = tokenizer.transform(postings.fillna({"description": ""}))
        hashingTF = HashingTF(inputCol="words", outputCol="rawFeatures", numFeatures=20)
        featurizedData = hashingTF.transform(wordsData)
        idf = IDF(inputCol="rawFeatures", outputCol="tfidf_features")
        idfModel = idf.fit(featurizedData)
        postings = idfModel.transform(featurizedData).drop("words", "rawFeatures")

    # 3. Multi-Table JOIN (Master Dataset)
    print("Joining tables into master dataset...")
    # Drop overlapping columns from companies to avoid Parquet duplicate column errors
    cols_to_drop = ["name", "zip_code"]
    companies_clean = companies.drop(*[c for c in cols_to_drop if c in companies.columns])
    
    if "description" in companies_clean.columns:
        companies_clean = companies_clean.withColumnRenamed("description", "company_description")
    if "url" in companies_clean.columns:
        companies_clean = companies_clean.withColumnRenamed("url", "company_url")
    
    master = postings.join(companies_clean, on="company_id", how="left")

    # Write Partitioned Master Data
    print("Writing partitioned master Parquet...")
    master.write.mode("overwrite") \
          .partitionBy("posting_year", "posting_month") \
          .parquet(f"{s3_processed_path}/master_postings/")

    # 4. Six Aggregation Tables
    print("Generating and saving 6 aggregation tables...")
    
    # a. skill_demand
    if "skill_abr" in job_skills.columns and "skill_abr" in skills.columns:
        joined_skills = job_skills.join(skills, on="skill_abr", how="left")
        skill_demand = joined_skills.groupBy("skill_name").agg(count("job_id").alias("job_count")) \
                                    .orderBy(col("job_count").desc())
        skill_demand.write.mode("overwrite").parquet(f"{s3_processed_path}/skill_demand/")

    # b. location_stats
    if "location" in postings.columns and "normalized_yearly_salary" in postings.columns:
        location_stats = postings.groupBy("location").agg(
            count("job_id").alias("job_count"),
            round(avg("normalized_yearly_salary"), 2).alias("avg_salary")
        ).orderBy(col("job_count").desc())
        location_stats.write.mode("overwrite").parquet(f"{s3_processed_path}/location_stats/")

    # c. worktype_stats
    if "work_type" in postings.columns:
        worktype_stats = postings.groupBy("work_type").agg(count("job_id").alias("job_count"))
        worktype_stats.write.mode("overwrite").parquet(f"{s3_processed_path}/worktype_stats/")

    # d. monthly_trend
    if "posting_year" in postings.columns:
        monthly_trend = postings.groupBy("posting_year", "posting_month").agg(count("job_id").alias("job_count"))
        monthly_trend.write.mode("overwrite").parquet(f"{s3_processed_path}/monthly_trend/")

    # e. salary_by_experience
    if "experience_level" in postings.columns and "normalized_yearly_salary" in postings.columns:
        salary_exp = postings.filter(col("normalized_yearly_salary") > 0) \
                             .groupBy("experience_level") \
                             .agg(round(avg("normalized_yearly_salary"), 2).alias("avg_salary"))
        salary_exp.write.mode("overwrite").parquet(f"{s3_processed_path}/salary_by_experience/")

    # f. industry_demand
    if "industry_id" in job_industries.columns and "industry_id" in industries.columns:
        joined_industries = job_industries.join(industries, on="industry_id", how="left")
        industry_demand = joined_industries.groupBy("industry_name").agg(count("job_id").alias("job_count")) \
                                           .orderBy(col("job_count").desc())
        industry_demand.write.mode("overwrite").parquet(f"{s3_processed_path}/industry_demand/")

    print("ETL Job Completed Successfully!")

except Exception as e:
    print(f"ETL Failed: {str(e)}")

job.commit()

