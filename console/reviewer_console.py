"""Streamlit Reviewer Console for inspecting masked call transcripts, witnesses, and TP/FP labels.

Run with:
    PYTHONPATH=src streamlit run console/reviewer_console.py
"""

from __future__ import annotations

import os

import streamlit as st

from voxaudit.api.storage import AuditStorage

st.set_page_config(page_title="VoxAudit Reviewer Console", layout="wide")
st.title("VoxAudit — Compliance & Safety Reviewer Console")

db_path = os.getenv("VOXAUDIT_SQLITE_PATH", "./data/voxaudit.db")
storage = AuditStorage(db_path)

severity_filter = st.sidebar.selectbox("Filter by Severity", ["all", "critical", "high", "medium", "low"])
violations = storage.list_violations(
    severity=None if severity_filter == "all" else severity_filter,
    limit=200,
)

st.subheader(f"Detected Violations ({len(violations)})")
if not violations:
    st.info("No violations recorded yet. Ingest traces via the FastAPI server or CLI demo.")
else:
    selected_idx = st.selectbox(
        "Select a violation to inspect",
        range(len(violations)),
        format_func=lambda i: (
            f"#{violations[i]['id']} | {violations[i]['call_id']} | "
            f"{violations[i]['invariant_id']} ({violations[i]['severity'].upper()}) | "
            f"status={violations[i]['review_status']}"
        ),
    )
    viol = violations[selected_idx]
    witness_seqs = set(viol["witness"].get("events", []))

    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"### Masked Call Transcript — `{viol['call_id']}`")
        events = storage.get_call_events(viol["call_id"])
        for ev in events:
            seq = ev["seq"]
            is_witness = seq in witness_seqs
            prefix = "🔴 **[WITNESS]** " if is_witness else ""
            if ev["type"] == "utterance":
                st.markdown(f"{prefix}`seq {seq}` **{ev['speaker'].upper()}**: {ev['text']}")
            elif ev["type"] == "tool_call":
                st.markdown(f"{prefix}`seq {seq}` 🛠 **TOOL_CALL**: `{ev['tool']['name']}({ev['tool'].get('args', {})})`")
            elif ev["type"] == "state_change":
                st.markdown(f"{prefix}`seq {seq}` 🔖 **STATE**: `{ev['state']['name']}={ev['state']['value']}`")

    with col2:
        st.markdown("### Violation Details")
        st.write(f"**Invariant:** `{viol['invariant_id']}` (v{viol['invariant_version']})")
        st.write(f"**Severity:** `{viol['severity'].upper()}` | **Tier:** `{viol['tier']}`")
        st.write(f"**Explanation:** {viol['witness'].get('explanation', '')}")
        st.write(f"**Witness Event Seqs:** {list(witness_seqs)}")

        st.markdown("### Submit Review Label")
        reviewer = st.text_input("Reviewer Name", value="auditor_1")
        label = st.radio("Verdict Label", ["true_positive", "false_positive"])
        note = st.text_area("Notes", value="")
        if st.button("Save Review"):
            storage.add_review(viol["id"], reviewer, label, note)
            st.success(f"Saved label '{label}' for violation #{viol['id']}")
