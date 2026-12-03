
import json
from datetime import date
import streamlit as st
import pandas as pd
from engine import ROOT
from workflow import agent
from reports import pdf_report

# -----------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="InvoiceGuard AI",
    page_icon="🛡️",
    layout="wide"
)

# -----------------------------------------
# CUSTOM CSS
# -----------------------------------------

st.markdown("""
<style>

.block-container {
    padding-top: 2.2rem;
    max-width: 1450px;
}

[data-testid="stSidebar"] {
    border-right: 1px solid #263950;
}

[data-testid="stMetric"] {
    background: #142438;
    border: 1px solid #294158;
    padding: 18px;
    border-radius: 12px;
}

[data-testid="stMetricValue"] {
    font-size: 1.8rem;
}

.stButton button {
    border-radius: 8px;
    font-weight: 600;
}

</style>
""", unsafe_allow_html=True)

# -----------------------------------------
# HEADER
# -----------------------------------------

st.caption("INVOICEGUARD / CREDIT INTELLIGENCE")
st.title("🛡️ Underwriting Workspace")

st.caption(
    "SME Invoice Financing · "
    "Synthetic Data · Decision Support Only"
)

demo = json.loads(
    (ROOT / "data/demo.json").read_text()
)

# -----------------------------------------
# SIDEBAR
# -----------------------------------------

with st.sidebar:

    st.title("InvoiceGuard AI")
    st.caption("INTELLIGENT UNDERWRITING PLATFORM")

    st.divider()

    st.subheader("Case Configuration")

    sample = st.selectbox(
        "Sample invoice",
        [
            "valid",
            "duplicate",
            "amount_match",
            "invalid_gst",
            "incomplete"
        ]
    )

    upload = st.file_uploader(
        "Or upload invoice",
        type=["pdf", "txt"]
    )

    debtor = st.text_input(
        "Debtor GSTIN",
        demo["debtor"]
    )

    as_of = st.date_input(
        "Assessment date",
        date(2026, 12, 3)
    )

    st.divider()

    st.subheader("Repayment History")

    total = st.number_input(
        "Past repayments",
        0, 10000, 20
    )

    late = st.number_input(
        "Late (not defaulted)",
        0, 10000, 2
    )

    defaults = st.number_input(
        "Defaults",
        0, 10000, 0
    )

    st.divider()

    st.caption(
        "All records and pricing policies "
        "are fictional."
    )

# -----------------------------------------
# BANK LEDGER
# -----------------------------------------

with st.expander(
    "01 · Six-month Bank Ledger (INR)",
    expanded="result" not in st.session_state
):

    ledger = st.data_editor(
        demo["ledger"],
        num_rows="fixed",
        key="ledger"
    )

# -----------------------------------------
# PREPARE AGENT INPUT
# -----------------------------------------

raw = (
    upload.getvalue()
    if upload is not None
    else (
        ROOT / f"sample_invoices/{sample}.pdf"
    ).read_bytes()
)

filename = (
    upload.name
    if upload is not None
    else sample + ".pdf"
)

inputs = {
    "raw": raw,
    "filename": filename,
    "debtor": debtor,
    "as_of": as_of.isoformat(),
    "history": {
        "total": total,
        "late": late,
        "defaults": defaults
    },
    "ledger": ledger
}

# -----------------------------------------
# EXECUTE UNDERWRITING AGENT
# -----------------------------------------

if st.button(
    "🚀 Run Underwriting Agent",
    type="primary",
    use_container_width=True
):

    st.session_state.pop("result", None)

    try:

        with st.spinner(
            "Executing underwriting workflow..."
        ):

            st.session_state.result = agent.invoke(
                inputs
            )

            st.session_state.evaluated_inputs = inputs

    except Exception:

        st.error(
            "Evaluation unavailable. "
            "Manual review required. "
            "No approval or rate issued."
        )

# -----------------------------------------
# INITIAL STATE
# -----------------------------------------

if "result" not in st.session_state:

    st.info(
        "Select a sample invoice or upload a PDF, "
        "then run the agent to view your assessment."
    )

    st.stop()

# Prevent displaying outdated results

if inputs != st.session_state.evaluated_inputs:

    st.warning(
        "Inputs changed. Run the agent again "
        "to obtain a current decision and reports."
    )

    st.stop()

s = st.session_state.result

# -----------------------------------------
# UNDERWRITING RESULT
# -----------------------------------------

st.divider()

st.subheader("02 · Underwriting Result")

st.caption(
    f"Evaluated file: {filename} "
    f"· Assessment: {as_of}"
)

decision = s["decision"]

if decision == "Approve":

    st.success(
        "APPROVE — Indicative financing eligibility"
    )

elif decision == "Review":

    st.warning(
        "REVIEW — Manual verification required"
    )

else:

    st.error(
        "REJECT — Financing not recommended"
    )

# -----------------------------------------
# METRIC CARDS
# -----------------------------------------

a, b, c, d = st.columns(4)

a.metric(
    "Credit Decision",
    decision
)

b.metric(
    "Risk Score",
    f"{s['score']}/100"
)

c.metric(
    "Annual Interest Rate",
    f"{s['rate']}%"
    if s["rate"] is not None
    else "Not offered"
)

d.metric(
    "Simulated Default Risk",
    f"{s['default_probability']}%"
    if s.get("default_probability") is not None
    else "Unavailable"
)

st.progress(
    s["score"] / 100,
    text="Risk points · 0–100"
)

# -----------------------------------------
# DUPLICATE DETECTION
# -----------------------------------------

status = s.get(
    "duplicate_status",
    "Not run"
)

st.write(
    "**Duplicate Screening:**",
    status
)

# -----------------------------------------
# RISK FLAGS
# -----------------------------------------

st.subheader("Risk Flags")

for flag in s["flags"]:
    st.warning(flag)

if not s["flags"]:
    st.success(
        "No risk flags reported by the workflow."
    )

# -----------------------------------------
# DASHBOARD TABS
# -----------------------------------------

summary, invoice, audit = st.tabs([
    "📊 Risk & Cash Flow",
    "📄 Invoice Details",
    "📋 Agent Audit & Reports"
])

# -----------------------------------------
# TAB 1: RISK AND CASH FLOW
# -----------------------------------------

with summary:

    left, right = st.columns(2)

    with left:

        st.subheader("Risk Contributions")

        points = pd.DataFrame(
            list(s["points"].items()),
            columns=["Factor", "Points"]
        )

        st.bar_chart(
            points,
            x="Factor",
            y="Points",
            color="#2DD4BF"
        )

        st.dataframe(
            points,
            hide_index=True,
            use_container_width=True
        )

    with right:

        st.subheader("Six-month Cash Flow")

        df = pd.DataFrame(
            st.session_state.evaluated_inputs["ledger"]
        )

        if {
            "month", "inflow", "outflow"
        }.issubset(df.columns):

            df["inflow"] = pd.to_numeric(
                df["inflow"],
                errors="coerce"
            )

            df["outflow"] = pd.to_numeric(
                df["outflow"],
                errors="coerce"
            )

            st.bar_chart(
                df,
                x="month",
                y=["inflow", "outflow"],
                color=["#2DD4BF", "#64748B"]
            )

            if not df[
                ["inflow", "outflow"]
            ].isna().any().any():

                net_cashflow = sum(
                    df["inflow"] - df["outflow"]
                )

                st.metric(
                    "Total Net Cash Flow",
                    f"INR {net_cashflow:,.2f}"
                )

        st.caption(
            "Default probability and pricing "
            "are illustrative, not calibrated "
            "lending models."
        )

# -----------------------------------------
# TAB 2: INVOICE DETAILS
# -----------------------------------------

with invoice:

    st.subheader("Extracted Invoice Details")

    if not s["invoice"]:

        st.warning(
            "Invoice extraction failed. "
            "No invoice details available."
        )

    else:

        i = s["invoice"]

        x, y, z = st.columns(3)

        x.metric(
            "Invoice Number",
            i["number"]
        )

        y.metric(
            "Invoice Value",
            f"INR {i['total']:,.2f}"
        )

        z.metric(
            "Payment Term",
            f"{i['days']} days"
        )

        st.divider()

        st.subheader("GSTIN Details")

        st.write(
            "**Seller GSTIN:**",
            i["seller"]
        )

        st.write(
            "**Buyer GSTIN:**",
            i["buyer"]
        )

        st.write(
            "**Invoice Date:**",
            i["issued"]
        )

        st.write(
            "**Payment Due Date:**",
            i["due"]
        )

        st.write(
            "**Invoice Consistency:**",
            "Passed"
            if i["consistent"]
            else "Failed"
        )

        st.divider()

        st.subheader("Invoice Line Items")

        st.dataframe(
            i.get("items", []),
            hide_index=True,
            use_container_width=True
        )

        st.caption(
            "GST compliance is checked against "
            "mock records. See risk flags and "
            "audit trail for exceptions."
        )

# -----------------------------------------
# TAB 3: AGENT AUDIT AND REPORTS
# -----------------------------------------

with audit:

    st.subheader("Agent Execution Timeline")

    for n, step in enumerate(s["trace"], 1):

        st.markdown(
            f"**{n:02d}.** {step}"
        )

    st.divider()

    st.subheader("Download Documents")

    st.download_button(
        "📥 Download Underwriting Audit Report",
        pdf_report(s),
        "audit.pdf",
        "application/pdf"
    )

    if decision == "Approve":

        st.download_button(
            "📥 Download Financing Term Sheet",
            pdf_report(s, True),
            "term_sheet.pdf",
            "application/pdf"
        )

    else:

        st.caption(
            "Term sheet withheld for "
            "non-approved cases."
        )

# -----------------------------------------
# FOOTER
# -----------------------------------------

st.divider()

st.caption(
    "InvoiceGuard AI | SME Invoice Financing "
    "Risk Evaluator | Ziro AI Agent Assessment 2026"
)
