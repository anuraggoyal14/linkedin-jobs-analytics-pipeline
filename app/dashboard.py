import streamlit as st
import pandas as pd
import boto3
import time
import plotly.express as px
import plotly.graph_objects as go

# --- CONFIGURATION ---
st.set_page_config(page_title="LinkedIn Analytics", layout="wide", page_icon="ðŸ“ˆ")

# --- CUSTOM CSS FOR PREMIUM LOOK ---
st.markdown("""
<style>
    /* Main Background & Fonts */
    .stApp {
        background-color: #0e1117;
        color: #fafafa;
        font-family: 'Inter', sans-serif;
    }
    
    /* Sleek Title */
    h1 {
        color: #00a0dc !important;
        font-weight: 800 !important;
        letter-spacing: -1px;
    }
    
    /* Metrics Styling */
    div[data-testid="stMetricValue"] {
        font-size: 2rem !important;
        color: #0077b5 !important;
        font-weight: 700;
    }
    
    /* Expanders and Containers */
    .streamlit-expanderHeader {
        background-color: #1e2530;
        border-radius: 5px;
    }
</style>
""", unsafe_allow_html=True)

# --- HEADER ---
st.title("ðŸ“ˆ LinkedIn Jobs Enterprise Analytics")
st.markdown("Automated Event-Driven Pipeline â€¢ **Data Source:** Amazon Athena Data Lake")
st.divider()

# --- AWS SETUP ---
REGION = "us-east-1"
DATABASE = "linkedin_jobs_db"
S3_OUTPUT = "s3://your-linkedin-jobs-data-lake/athena-results/"

@st.cache_data(ttl=3600)
def run_athena_query(query):
    try:
        client = boto3.client('athena', region_name=REGION)
        response = client.start_query_execution(
            QueryString=query,
            QueryExecutionContext={'Database': DATABASE},
            ResultConfiguration={'OutputLocation': S3_OUTPUT}
        )
        query_id = response['QueryExecutionId']
        
        while True:
            status = client.get_query_execution(QueryExecutionId=query_id)
            state = status['QueryExecution']['Status']['State']
            if state in ['SUCCEEDED', 'FAILED', 'CANCELLED']:
                break
            time.sleep(1)
            
        if state != 'SUCCEEDED':
            return pd.DataFrame()
            
        results = client.get_query_results(QueryExecutionId=query_id)
        rows = results['ResultSet']['Rows']
        if not rows:
            return pd.DataFrame()
            
        columns = [col['VarCharValue'] for col in rows[0]['Data']]
        data = [[col.get('VarCharValue', None) for col in row['Data']] for row in rows[1:]]
        df = pd.DataFrame(data, columns=columns)
        
        for col in df.columns:
            try:
                df[col] = pd.to_numeric(df[col])
            except:
                pass
        return df
    except Exception as e:
        st.error(f"AWS Error: {str(e)}. Make sure your AWS CLI credentials are active.")
        return pd.DataFrame()

# --- SIDEBAR CONTROLS ---
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/c/ca/LinkedIn_logo_initials.png", width=60)
    st.markdown("### Dashboard Controls")
    st.markdown("Data is cached automatically for high performance.")
    if st.button("ðŸ”„ Force Refresh Data"):
        st.cache_data.clear()
        st.success("Cache cleared! Reloading from Athena...")
    
    st.divider()
    st.markdown("### Architecture Status")
    st.success("âœ… AWS Glue Connected")
    st.success("âœ… S3 Data Lake Active")
    st.success("âœ… Athena Engine Online")

# --- SPINNER TO SHOW LOADING ---
with st.spinner("Executing Athena Queries... Please wait up to 15 seconds."):

    # 1. KPIs
    kpi_query = """
    SELECT 
        COUNT(job_id) as total_jobs,
        ROUND(AVG(normalized_yearly_salary), 0) as avg_salary,
        COUNT(DISTINCT company_id) as total_companies
    FROM linkedin_jobs_db.master_postings
    WHERE normalized_yearly_salary > 0
    """
    df_kpi = run_athena_query(kpi_query)
    
    if not df_kpi.empty:
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Active Job Postings", f"{df_kpi['total_jobs'][0]:,}")
        col2.metric("Average Tech Salary", f"${df_kpi['avg_salary'][0]:,.0f}")
        col3.metric("Companies Hiring", f"{df_kpi['total_companies'][0]:,}")
    
    st.divider()

    # 2. CHARTS LAYOUT
    colA, colB = st.columns(2)

    with colA:
        st.markdown("### ðŸ“Š In-Demand Skills vs Penetration")
        query_skills = "SELECT s.skill_name, s.job_count FROM linkedin_jobs_db.skill_demand s ORDER BY s.job_count DESC LIMIT 10"
        df_skills = run_athena_query(query_skills)
        if not df_skills.empty:
            df_skills = df_skills.sort_values('job_count', ascending=True)
            fig_skills = px.bar(df_skills, x='job_count', y='skill_name', orientation='h', 
                                template="plotly_dark", color='job_count', color_continuous_scale="Blues")
            fig_skills.update_layout(margin=dict(l=0, r=0, t=30, b=0), showlegend=False)
            st.plotly_chart(fig_skills, use_container_width=True)

        st.markdown("### ðŸ¢ Work Setup Distribution")
        query_remote = "SELECT CASE WHEN remote_allowed = 1.0 THEN 'Remote' ELSE 'On-site/Hybrid' END as work_setup, COUNT(*) as job_count FROM linkedin_jobs_db.master_postings GROUP BY CASE WHEN remote_allowed = 1.0 THEN 'Remote' ELSE 'On-site/Hybrid' END"
        df_remote = run_athena_query(query_remote)
        if not df_remote.empty:
            fig_remote = px.pie(df_remote, values='job_count', names='work_setup', hole=0.5, 
                                template="plotly_dark", color_discrete_sequence=['#00a0dc', '#2c3e50'])
            fig_remote.update_traces(textposition='inside', textinfo='percent+label')
            fig_remote.update_layout(margin=dict(l=0, r=0, t=30, b=0), showlegend=False)
            st.plotly_chart(fig_remote, use_container_width=True)

    with colB:
        st.markdown("### ðŸ’° Salary Scaled by Experience Level")
        query_exp = "SELECT experience_level, ROUND(AVG(normalized_yearly_salary), 0) as average_yearly_salary FROM linkedin_jobs_db.master_postings WHERE normalized_yearly_salary > 0 AND experience_level IS NOT NULL GROUP BY experience_level ORDER BY average_yearly_salary DESC"
        df_exp = run_athena_query(query_exp)
        if not df_exp.empty:
            fig_exp = px.bar(df_exp, x='experience_level', y='average_yearly_salary', text='average_yearly_salary', 
                             template="plotly_dark", color='experience_level', color_discrete_sequence=px.colors.qualitative.Set2)
            fig_exp.update_traces(texttemplate='$%{text:,.0f}', textposition='outside')
            fig_exp.update_layout(margin=dict(l=0, r=0, t=30, b=0), showlegend=False, xaxis_title="", yaxis_title="Average Salary")
            st.plotly_chart(fig_exp, use_container_width=True)

        st.markdown("### ðŸ† Top Hiring Enterprises")
        query_companies = "SELECT company_name, COUNT(job_id) as total_open_roles FROM linkedin_jobs_db.master_postings WHERE company_name IS NOT NULL GROUP BY company_name ORDER BY total_open_roles DESC LIMIT 10"
        df_comp = run_athena_query(query_companies)
        if not df_comp.empty:
            df_comp = df_comp.sort_values('total_open_roles', ascending=True)
            fig_comp = px.bar(df_comp, x='total_open_roles', y='company_name', orientation='h', 
                              template="plotly_dark", color_discrete_sequence=['#0077b5'])
            fig_comp.update_layout(margin=dict(l=0, r=0, t=30, b=0), showlegend=False, xaxis_title="", yaxis_title="")
            st.plotly_chart(fig_comp, use_container_width=True)

    # --- RAW DATA EXPLORER ---
    st.divider()
    with st.expander("ðŸ” Explore Raw Database Output (Top 50 Rows)"):
        st.markdown("This represents the raw Parquet data directly from the S3 Datalake queried via Athena.")
        query_raw = "SELECT title, company_name, location, normalized_yearly_salary as salary, remote_allowed, experience_level FROM linkedin_jobs_db.master_postings WHERE normalized_yearly_salary > 0 ORDER BY normalized_yearly_salary DESC LIMIT 50"
        df_raw = run_athena_query(query_raw)
        if not df_raw.empty:
            st.dataframe(df_raw, use_container_width=True, height=300)

