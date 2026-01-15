import streamlit as st
import pandas as pd
import time
import plotly.express as px
import os
import csv
import glob

st.set_page_config(layout="wide", page_title="TelcoGrid Monitor")
st.title("📡 Carrier-Grade Network Dashboard")

# --- INITIALIZE FILES ---
def init_file(filename, headers):
    if not os.path.exists(filename):
        with open(filename, 'w', newline='') as f:
            csv.writer(f).writerow(headers)

init_file('system_metrics.csv', ["Timestamp", "Node", "Role", "CPU", "RAM"])
init_file('latency_log.csv', ["Timestamp", "User_ID", "Status", "Latency_ms"])
init_file('core_usage.csv', ["Timestamp", "Core", "Action"]) 

# --- LAYOUT: HEADLINE KPIs ---
kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
kpi_slot1 = kpi_col1.empty()
kpi_slot2 = kpi_col2.empty()
kpi_slot3 = kpi_col3.empty()
kpi_slot4 = kpi_col4.empty()

st.markdown("---")

# --- LAYOUT: CHARTS ---
# We use 3 columns: CPU, LOAD BALANCING (Split), LATENCY
chart_col1, chart_col2, chart_col3 = st.columns(3)

with chart_col1:
    st.subheader("1. Resource Load")
    cpu_chart_slot = st.empty()

with chart_col2:
    st.subheader("2. Load Balancer (Core Split)")
    # Create two columns INSIDE this column: One for Stats, One for Pie
    lb_col1, lb_col2 = st.columns([1, 2])
    with lb_col1:
        core_a_stat = st.empty()
        core_b_stat = st.empty()
    with lb_col2:
        pie_chart_slot = st.empty()

with chart_col3:
    st.subheader("3. Latency & Failures")
    latency_chart_slot = st.empty()

st.markdown("---")
st.subheader("📝 Live Distributed Logs")
tab1, tab2, tab3, tab4 = st.tabs(["🌎 ALL LOGS", "⚡ EDGE", "🧠 CORE", "☁️ CLOUD"])
with tab1: slot_all = st.empty()
with tab2: slot_edge = st.empty()
with tab3: slot_core = st.empty()
with tab4: slot_cloud = st.empty()

# --- MAIN LOOP ---
while True:
    try:
        # READ DATA
        try:
            df_metrics = pd.read_csv('system_metrics.csv').tail(100)
            df_latency = pd.read_csv('latency_log.csv').tail(100)
            # Read core usage for the pie chart
            df_core_usage = pd.read_csv('core_usage.csv')
        except:
            df_metrics, df_latency, df_core_usage = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

        # READ DISTRIBUTED LOGS
        all_log_files = glob.glob("logs_*.csv")
        df_logs = pd.DataFrame()
        if all_log_files:
            dfs = []
            for f in all_log_files:
                try: dfs.append(pd.read_csv(f))
                except: pass
            if dfs:
                df_logs = pd.concat(dfs, ignore_index=True)
                try: df_logs = df_logs.sort_values(by="Timestamp", ascending=False)
                except: pass

        # CALCULATE GLOBAL KPIs
        if not df_latency.empty:
            avg_lat = df_latency['Latency_ms'].mean()
            total_tx = len(df_latency)
            failed = len(df_latency[df_latency['Status'] != 'SUCCESS'])
            error_rate = (failed / total_tx * 100) if total_tx > 0 else 0
        else: avg_lat, total_tx, error_rate = 0, 0, 0
        active_nodes = df_metrics['Node'].nunique() if not df_metrics.empty else 0

        # UPDATE HEADLINE METRICS
        kpi_slot1.metric("Avg Latency", f"{avg_lat:.1f} ms")
        kpi_slot2.metric("Total Transactions", f"{total_tx}")
        kpi_slot3.metric("Active Nodes", f"{active_nodes}")
        kpi_slot4.metric("Error Rate", f"{error_rate:.1f}%", delta_color="inverse")

        # --- UPDATE CHARTS ---

        # 1. CPU CHART
        if not df_metrics.empty:
            fig_cpu = px.line(df_metrics, x="Timestamp", y="CPU", color="Node", 
                              title="CPU % Over Time", height=300)
            # Clean up the chart look
            fig_cpu.update_layout(margin=dict(l=20, r=20, t=40, b=20))
            cpu_chart_slot.write(fig_cpu)

        # 2. LOAD BALANCING (STATS + PIE)
        if not df_core_usage.empty:
            # Count transactions per Core
            counts = df_core_usage['Core'].value_counts()
            
            # Get safe values (handle case where a node has 0 tasks)
            count_a = counts.get('Core_A', 0)
            count_b = counts.get('Core_B', 0)
            
            # Show the explicit numbers (The "Which requests were done by 1 vs 2" part)
            core_a_stat.metric("Core A Jobs", count_a)
            core_b_stat.metric("Core B Jobs", count_b)
            
            # Show the Pie Chart (The Visual Representation)
            usage_counts_df = counts.reset_index()
            usage_counts_df.columns = ['Core Node', 'Transactions']
            
            fig_pie = px.pie(usage_counts_df, values='Transactions', names='Core Node', 
                             title="Workload Split",
                             color_discrete_sequence=px.colors.qualitative.Set2,
                             height=300)
            fig_pie.update_layout(margin=dict(l=20, r=20, t=40, b=20))
            pie_chart_slot.write(fig_pie)
        else:
            core_a_stat.metric("Core A", "0")
            core_b_stat.metric("Core B", "0")
            pie_chart_slot.info("Waiting for data...")

        # 3. LATENCY CHART
        if not df_latency.empty:
            fig_lat = px.scatter(df_latency, x="Timestamp", y="Latency_ms", color="Status", 
                                 title="Response Times", height=300)
            fig_lat.update_layout(margin=dict(l=20, r=20, t=40, b=20))
            latency_chart_slot.write(fig_lat)

        # --- UPDATE LOG TABLES ---
        if not df_logs.empty:
            slot_all.dataframe(df_logs, use_container_width=True)
            
            df_edge = df_logs[df_logs['Node'].str.contains("Edge", na=False)]
            if not df_edge.empty: slot_edge.dataframe(df_edge, use_container_width=True)

            df_core = df_logs[df_logs['Node'].str.contains("Core", na=False)]
            if not df_core.empty: slot_core.dataframe(df_core, use_container_width=True)

            df_cloud = df_logs[df_logs['Node'].str.contains("Cloud", na=False)]
            if not df_cloud.empty: slot_cloud.dataframe(df_cloud, use_container_width=True)

        time.sleep(1)
    except Exception as e:
        time.sleep(1)