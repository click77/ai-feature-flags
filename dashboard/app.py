"""
Phase 4: Flag management + analytics dashboard (Streamlit).

Shows:
  - all flags with status, rollout %, and a one-click rollback button
  - real-time quality metrics for the selected flag (experimental vs baseline)
  - rollout stage progress
  - historical rollback events
"""
import os
import requests
import streamlit as st
import pandas as pd

API_URL = os.getenv("FLAG_SERVICE_URL", "http://localhost:8000")

st.set_page_config(page_title="AI Feature Flags", layout="wide")
st.title("AI Feature Flag Dashboard")


@st.cache_data(ttl=5)
def fetch_flags():
    return requests.get(f"{API_URL}/flags", timeout=3).json()


flags = fetch_flags()
if not flags:
    st.info("No flags yet. Create one via POST /flags.")
    st.stop()

names = [f["name"] for f in flags]
selected_name = st.sidebar.selectbox("Flag", names)
flag = next(f for f in flags if f["name"] == selected_name)

col1, col2, col3 = st.columns(3)
col1.metric("Status", flag["status"])
col2.metric("Rollout %", f"{flag['rollout_percentage']:.1f}%")
col3.metric("Quality Threshold", flag["quality_threshold"])

st.subheader("Flag management")
mgmt_col1, mgmt_col2, mgmt_col3 = st.columns(3)

with mgmt_col1:
    new_pct = st.number_input("Set rollout %", 0.0, 100.0, float(flag["rollout_percentage"]))
    if st.button("Update rollout"):
        requests.post(f"{API_URL}/flags/{flag['id']}/rollout",
                      json={"percentage": new_pct, "actor": "dashboard-user"})
        st.rerun()

with mgmt_col2:
    if st.button("Pause"):
        requests.post(f"{API_URL}/flags/{flag['id']}/pause",
                      json={"actor": "dashboard-user", "reason": "manual pause from dashboard"})
        st.rerun()

with mgmt_col3:
    st.write("")
    if st.button("🔴 ROLLBACK", type="primary"):
        if st.session_state.get("confirm_rollback") != flag["id"]:
            st.session_state["confirm_rollback"] = flag["id"]
            st.warning("Click ROLLBACK again to confirm.")
        else:
            requests.post(f"{API_URL}/flags/{flag['id']}/rollback",
                          json={"actor": "dashboard-user", "reason": "manual rollback from dashboard"})
            st.session_state["confirm_rollback"] = None
            st.rerun()

st.subheader("Quality: experimental vs baseline")

@st.cache_data(ttl=5)
def fetch_quality_report(flag_id):
    resp = requests.get(f"{API_URL}/flags/{flag_id}/quality_report", timeout=3)
    return resp.json() if resp.ok else {}

report = fetch_quality_report(flag["id"])
if report:
    rows = []
    for variant in ("experimental", "baseline"):
        for window in ("last_100", "last_1h", "last_24h"):
            stats = report.get(variant, {}).get(window, {})
            rows.append({
                "variant": variant, "window": window,
                "mean": stats.get("mean"), "stddev": stats.get("stddev"),
                "p10": stats.get("p10"), "n": stats.get("n"),
            })
    st.dataframe(pd.DataFrame(rows), use_container_width=True)
    st.caption(
        f"Experimental trend: **{report['experimental']['trend']}**  |  "
        f"Baseline trend: **{report['baseline']['trend']}**"
    )
else:
    st.info("No quality data yet for this flag.")

st.subheader("All flags")
st.dataframe(pd.DataFrame(flags)[["name", "status", "rollout_percentage", "quality_threshold"]],
             use_container_width=True)
