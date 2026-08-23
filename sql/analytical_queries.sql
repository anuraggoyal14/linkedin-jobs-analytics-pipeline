-- 1. Remote vs On-site Breakdown (Using actual remote_allowed flag)
-- This query accurately calculates the percentage of remote jobs vs on-site jobs.
SELECT 
    CASE WHEN remote_allowed = 1.0 THEN 'Remote' ELSE 'On-site' END as work_setup,
    COUNT(*) as job_count,
    ROUND((COUNT(*) * 100.0) / SUM(COUNT(*)) OVER (), 2) as pct_of_total
FROM linkedin_jobs_db.master_postings
GROUP BY CASE WHEN remote_allowed = 1.0 THEN 'Remote' ELSE 'On-site' END;

-- 2. Top 15 Most In-Demand Job Titles
-- Shows which specific roles are hiring the most right now.
SELECT 
    title as job_title,
    COUNT(*) as total_postings,
    ROUND(AVG(normalized_yearly_salary), 0) as avg_yearly_salary
FROM linkedin_jobs_db.master_postings
GROUP BY title
ORDER BY total_postings DESC
LIMIT 15;

-- 3. Top 10 Companies Actively Hiring
-- Finds the companies with the highest volume of open positions.
SELECT 
    company_name,
    COUNT(job_id) as total_open_roles,
    ROUND(AVG(normalized_yearly_salary), 0) as avg_offered_salary
FROM linkedin_jobs_db.master_postings
WHERE company_name IS NOT NULL
GROUP BY company_name
ORDER BY total_open_roles DESC
LIMIT 10;

-- 4. Average Salary by Experience Level
-- Analyzes how much salary increases as experience level goes up.
SELECT 
    experience_level,
    COUNT(*) as job_count,
    ROUND(AVG(normalized_yearly_salary), 0) as average_yearly_salary,
    ROUND(MIN(normalized_yearly_salary), 0) as min_yearly_salary,
    ROUND(MAX(normalized_yearly_salary), 0) as max_yearly_salary
FROM linkedin_jobs_db.master_postings
WHERE normalized_yearly_salary > 0 
  AND experience_level IS NOT NULL
GROUP BY experience_level
ORDER BY average_yearly_salary DESC;

-- 5. Top 10 Highest Paying Roles (Minimum 20 Postings)
-- Finds the most lucrative jobs that actually have consistent hiring volume.
SELECT 
    title as job_title,
    COUNT(*) as total_postings,
    ROUND(AVG(normalized_yearly_salary), 0) as avg_yearly_salary
FROM linkedin_jobs_db.master_postings
WHERE normalized_yearly_salary > 0
GROUP BY title
HAVING COUNT(*) >= 20
ORDER BY avg_yearly_salary DESC
LIMIT 10;

-- 6. Top 15 Most Requested Skills (From Aggregation Table)
-- Shows the penetration percentage of the most desired skills.
WITH total_jobs AS (
    SELECT COUNT(DISTINCT job_id) as total_count FROM linkedin_jobs_db.master_postings
)
SELECT 
    s.skill_name,
    s.job_count,
    ROUND((CAST(s.job_count AS DOUBLE) / t.total_count) * 100, 2) as penetration_pct
FROM linkedin_jobs_db.skill_demand s
CROSS JOIN total_jobs t
ORDER BY s.job_count DESC
LIMIT 15;

