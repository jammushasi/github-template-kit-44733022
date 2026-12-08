import pandas as pd
import streamlit as st
from pathlib import Path

from reorder_logic import (
    DataValidationError,
    build_supplier_groups,
    compute_reorder,
    reorder_list,
    search_rows,
    supplier_summary,
    top_urgent_rows,
    validate_inventory,
)
from inventory_query import execute_query, smart_search
from llm_service import plan_inventory_question, LLMError, draft_priority_summary, draft_supplier_email, get_config, make_client

SAMPLE_PATH = Path(__file__).parent / "data" / "inventory.csv"
URGENCY_COLOURS = {
    "Red": "background-color: #f8d7da",
    "Amber": "background-color: #fff3cd",
    "Green": "background-color: #d4edda",
    "No sales": "background-color: #e2e3e5",
}
LIST_COLUMNS = [
    "supplier", "sku", "product_name", "stock_on_hand", "avg_daily_sales", "lead_time_days",
    "days_of_stock_left", "reorder_qty", "unit_cost", "line_cost", "urgency",
]

st.set_page_config(page_title="Inventory Reorder Advisor", layout="wide")
st.title("Inventory Reorder Advisor")
st.caption(
    "Pandas calculates every number. The AI interprets inventory questions and writes drafts. "
    "All emails are drafts and must be reviewed before sending."
)

# ---------- 1. Load data ----------
source = st.radio("Data source", ["Upload CSV", "Use sample data"], horizontal=True)
raw = None
if source == "Upload CSV":
    uploaded = st.file_uploader("Upload inventory.csv", type=["csv"])
    if uploaded is not None:
        try:
            raw = pd.read_csv(uploaded)
        except pd.errors.EmptyDataError:
            st.error("The file is empty.")
        except Exception as exc:
            st.error(f"Could not read the CSV: {exc}")
else:
    if SAMPLE_PATH.exists():
        raw = pd.read_csv(SAMPLE_PATH)
    else:
        st.error("Sample file not found. Run `python data/generate_sample.py` first.")

if raw is None:
    st.info("Upload a CSV or choose sample data to begin.")
    st.stop()

st.subheader("Data preview")
st.dataframe(raw)

# ---------- 2. Validate ----------
try:
    clean, data_errors = validate_inventory(raw)
except DataValidationError as exc:
    st.error(str(exc))
    st.stop()

if not data_errors.empty:
    st.warning(
        f"{len(data_errors)} row(s) failed data checks and are excluded from all calculations and emails."
    )
    st.dataframe(data_errors)

if clean.empty:
    st.error("No valid rows remain after data checks.")
    st.stop()

# ---------- 3. Calculate (pandas only) ----------
result = compute_reorder(clean)
flagged = reorder_list(result)

c1, c2, c3 = st.columns(3)
c1.metric("Products analysed", len(result))
c2.metric("Flagged for reorder", len(flagged))
c3.metric("Suppliers to contact", flagged["supplier"].nunique())

st.subheader("Reorder table")

# Search state lives in session_state so it survives reruns (e.g. clicking "Draft emails").
st.session_state.setdefault("search_query", "")
st.session_state.setdefault("search_input", st.session_state["search_query"])


def run_search():
    st.session_state["search_query"] = st.session_state["search_input"]


def clear_search():
    st.session_state["search_query"] = ""
    st.session_state["search_input"] = ""


search_field = st.selectbox("Search type", ["All fields"] + list(result.columns))
with st.form("search_form", clear_on_submit=False):
    st.text_input("AI Smart Search", key="search_input", placeholder="Give products with stock_on_hand greater than 200")
    col1, col2 = st.columns(2)
    col1.form_submit_button("Search", on_click=run_search)
    col2.form_submit_button("Clear", on_click=clear_search)

active_query = st.session_state["search_query"]
config = get_config()
def ai_search_plan(question):
    return plan_inventory_question(make_client(config["api_key"]), config["model"], question, result)

signature = (active_query, search_field, result.to_csv(index=False))
if st.session_state.get("smart_signature") != signature:
    try:
        with st.spinner("Searching inventory..."):
            shown = smart_search(result, active_query, search_field, ai_search_plan if config["api_key"] else None)
        st.session_state["smart_result"] = shown
        st.session_state["smart_error"] = None
        st.session_state["smart_signature"] = signature
    except Exception as exc:
        st.session_state["smart_result"] = result.iloc[0:0]
        st.session_state["smart_error"] = str(exc)
shown = st.session_state["smart_result"]
if st.session_state.get("smart_error"):
    st.error(st.session_state["smart_error"])
else:
    st.caption(f"Showing {len(shown)} matching rows")
    if shown.empty:
        st.info("No matching records in this CSV. Try another value or a comparison such as stock_on_hand greater than 200.")
    else:
        st.dataframe(shown, use_container_width=True, height=600, hide_index=True)

st.caption("Red: days of stock left is below lead time (flagged). Amber: within lead time + 7 days. "
           "Green: enough stock. Grey: no sales.")

st.download_button("Download matching search results (CSV)", shown.to_csv(index=False).encode("utf-8"), "search_results.csv", "text/csv")

st.subheader("Ask AI About Inventory")
st.caption("Ask for any CSV field, comparisons, totals, or top products. Python retrieves the actual values.")
examples = ["", "Show stock on hand for SKU-0001", "Show all details for SKU-0001", "Show products with stock below 50", "Show Red urgency products", "Which product has the highest unit cost?", "Count products by supplier", "Show total reorder quantity", "Show average daily sales for SKU-0001", "Show lead time for SKU-0001", "Show days of stock left for SKU-0001", "Show line cost for SKU-0001", "Show supplier for SKU-0001", "Show product name for SKU-0001", "Show reorder quantity for SKU-0001"]
example = st.selectbox("Example questions", examples)
question = st.text_input("Ask a specific question", value=example, key="question_" + str(examples.index(example)))
if st.button("Ask AI", type="primary"):
    st.session_state.pop("inventory_answer", None)
    config = get_config()
    if not question.strip():
        st.warning("Enter an inventory question.")
    elif not config["api_key"]:
        st.error("Configure GROQ_API_KEY in .env to use AI questions. Manual search works without a key.")
    else:
        try:
            with st.spinner("Finding matching inventory data..."):
                plan = plan_inventory_question(make_client(config["api_key"]), config["model"], question, result)
                answer = execute_query(result, plan)
            st.session_state["inventory_answer"] = (question, answer, plan, result.to_csv(index=False))
        except (LLMError, ValueError, KeyError, TypeError) as exc:
            st.error(f"Could not answer: {exc}")
if "inventory_answer" in st.session_state:
    q, answer, plan, signature = st.session_state["inventory_answer"]
    if signature == result.to_csv(index=False):
        st.markdown("**Question:** " + q)
        if answer.empty:
            st.info("No matching inventory records found.")
        else:
            st.success(f"Returned {len(answer)} result row(s) from the inventory data.")
            st.dataframe(answer, hide_index=True, use_container_width=True)
            st.download_button("Download AI answer (CSV)", answer.to_csv(index=False).encode("utf-8"), "ai_inventory_answer.csv", "text/csv")
        with st.expander("How this answer was retrieved"):
            st.json(plan)

if flagged.empty:
    st.success("No products need reordering right now.")
    st.stop()

st.subheader("Flagged items by supplier")
st.dataframe(supplier_summary(flagged))

st.download_button(
    "Download reorder list (CSV)",
    data=flagged[LIST_COLUMNS].to_csv(index=False).encode("utf-8"),
    file_name="reorder_list.csv",
    mime="text/csv",
)

# ---------- 4. AI drafts (wording only) ----------
st.subheader("AI drafts (review before sending)")
config = get_config()

if st.button("Draft supplier emails and priority summary", type="primary"):
    if not config["api_key"]:
        st.error("GROQ_API_KEY is missing. Add it to .env locally or to Streamlit Secrets when deployed.")
        st.stop()

    client = make_client(config["api_key"])
    groups = build_supplier_groups(flagged)
    all_suppliers = sorted(result["supplier"].unique())
    emails, failures, summary = [], [], None

    with st.spinner("Drafting emails and summary..."):
        for supplier, group in groups.items():
            try:
                emails.append(draft_supplier_email(client, config["model"], supplier, group, all_suppliers))
            except LLMError as exc:
                failures.append(str(exc))
        try:
            summary = draft_priority_summary(client, config["model"], top_urgent_rows(flagged))
        except LLMError as exc:
            failures.append(f"Priority summary: {exc}")

    st.session_state["emails"] = emails
    st.session_state["failures"] = failures
    st.session_state["summary"] = summary

if "emails" in st.session_state:
    for message in st.session_state.get("failures", []):
        st.error(message)

    if st.session_state.get("summary"):
        st.markdown("**Priority summary**")
        st.write(st.session_state["summary"])
        st.caption("Most urgent items by pandas ranking:")
        st.dataframe(flagged.head(5)[["product_name", "supplier", "days_of_stock_left", "lead_time_days"]])

    for i, email in enumerate(st.session_state["emails"]):
        with st.expander(f"{email['supplier']}: {email['subject']}", expanded=False):
            st.text_area("Email body (editable draft)", value=email["body"], height=260, key=f"body_{i}")
            st.caption("Draft only. Review and approve before sending.")

    st.markdown("**Raw JSON output**")
    st.json(st.session_state["emails"])
