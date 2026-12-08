
# Inventory Reorder Advisor (AI-13)

A Streamlit app that finds low-stock products in an inventory CSV, calculates how much to reorder using pandas, and uses a Groq-hosted OpenAI GPT-OSS model to draft one purchase request email per supplier and a priority summary. Emails are drafts for a store manager to review. Nothing is sent automatically.

**Student:** [Your name]
**Assignment:** AI-13, Generative AI Mini-Project (T.I.M.E. Placement Training)
**Duration:** 3 hours
**Tech stack:** Streamlit · Groq API · Pandas
**Live app:** [Add Streamlit Community Cloud link after deployment]

https://github.com/user-attachments/assets/915137a7-b65e-4d09-b8e5-8527e9b0119d


---

## 1. Problem and Goal

A store manager needs to know which products to reorder, how many units to order, and who to order from. Checking this by hand across many SKUs is slow and error-prone.

This app:

- Reads an inventory CSV and validates it.
- Calculates days of stock left and reorder quantity for each product.
- Flags products that will run out before the supplier can deliver.
- Groups flagged products by supplier.
- Uses the LLM to write a draft purchase request email and a priority summary for each supplier.
- Shows a reorder table with urgency colours and lets the user download it as CSV.

---

## 2. Requirements Checklist

- [ ] Upload the CSV with `st.file_uploader` and preview it with `st.dataframe`.
- [ ] Validate required columns and show a clear error for a wrong or empty file.
- [ ] Compute days of stock left and reorder quantity with pandas.
- [ ] Flag items where days of stock left is less than lead time.
- [ ] Group flagged items by supplier and draft one purchase request email per supplier.
- [ ] Write a priority summary explaining which items are most urgent.
- [ ] Return each email as JSON with `supplier`, `subject` and `body`.
- [ ] Show a reorder table with urgency colours and the drafted emails.
- [ ] Download the reorder list as CSV.
- [ ] Insert all quantities and costs into emails from Python, so they exactly match pandas.
- [ ] Run at least 10 tests, including zero-sales and negative-stock edge cases.
- [ ] Make one prompt change, re-test, and report honestly whether it helped.
- [ ] Deploy to Streamlit Community Cloud with the API key in Secrets.

*Tick each item only after it has been built and verified.*

---

## 3. Dataset

- **File:** `data/inventory.csv`
- **Source:** [Synthetic, generated for this project / or public Kaggle dataset: name and link]
- **Minimum rows:** 70 (actual: [to be filled])
- **Personal or confidential data:** None. All product names and suppliers are invented.

| Column | Description |
|---|---|
| `sku` | Product code |
| `product_name` | Product name |
| `supplier` | Supplier name |
| `stock_on_hand` | Current units in stock |
| `avg_daily_sales` | Average units sold per day |
| `lead_time_days` | Supplier delivery time in days |
| `unit_cost` | Cost per unit in INR |

---

## 4. Calculations and Assumptions

The brief defines the outputs but not the exact formulas. These are the choices made for this project, and all of them are calculated in pandas, not by the LLM.

| Item | Choice made |
|---|---|
| Days of stock left | `stock_on_hand / avg_daily_sales` |
| Flag for reorder | `days_of_stock_left < lead_time_days` (required by the brief) |
| Reorder quantity | `max(0, (lead_time_days + 7) * avg_daily_sales - stock_on_hand)`, meaning lead time plus 7 days of cover |
| Line cost | `reorder_qty * unit_cost` |
| Urgency colours | Red: flagged. Amber: `days_of_stock_left` between lead time and lead time + 7. Green: otherwise. |
| Zero average sales | Days of stock left is shown as "No sales". The item is not flagged and gets no reorder quantity. |
| Negative stock | Treated as a data error. The row is shown in a warning list and excluded from flags and emails. |
| Emails | One per supplier, and each contains only that supplier's flagged items. |

*These formulas are proposed defaults, not verified business rules. Confirm them with your mentor before final submission.*

---

## 5. System Flow

1. The user uploads `inventory.csv` in Streamlit.
2. Streamlit previews the data.
3. Pandas validates the required columns, data types, empty files and negative stock.
4. Pandas calculates days of stock left, reorder quantity and line cost.
5. Pandas flags items where days of stock left is below lead time.
6. Pandas groups flagged items by supplier.
7. For each supplier, the app sends the LLM only that supplier's flagged rows and columns, and asks for a subject, body and placeholder-based text.
8. Python fills the real quantities and costs into the email, then checks that they match the pandas values.
9. The LLM also writes a priority summary from a small table of the most urgent items.
10. The app displays the reorder table, the emails and the summary, with a CSV download.
11. A human reviews every email before it is sent.

```mermaid
flowchart TD
    A[inventory.csv upload] --> B[Streamlit preview]
    B --> C[Pandas validation]
    C --> D[Pandas: days left, reorder qty, flags]
    D --> E[Group by supplier]
    E --> F[Groq: email wording per supplier]
    F --> G[Python: insert exact numbers and validate JSON]
    D --> H[Groq: priority summary]
    G --> I[Streamlit: table, emails, summary]
    H --> I
    I --> J[CSV download]
    J --> K[Human review before sending]
```

---

## 6. AI Workflow and Prompts

| Python / Pandas (deterministic) | Groq LLM (language only) |
|---|---|
| Validate CSV, columns and values | Write the subject and body wording of each email |
| Calculate days left, reorder quantity, costs | Write the priority summary in plain language |
| Flag items and group by supplier | Return output as JSON |
| Insert all numbers into emails | Never calculate, count, sum or filter |
| Check JSON and that each supplier gets only its own items | |

**Prompts** (stored in `prompts/`):

- `prompts/email_drafting.txt`: Asks for a subject and body for one supplier. Numbers are written as placeholders such as `{total_units}` and `{total_cost}`, which Python replaces.
- `prompts/priority_summary.txt`: Asks for a short summary of the most urgent items, using only the rows supplied.

The prompt input contains only the supplier's flagged rows and the needed columns. The full CSV is never sent.

---

## 7. Model

- **Provider:** Groq API
- **Model:** `openai/gpt-oss-20b` (OpenAI GPT-OSS 20B hosted by Groq)

---

## 8. Error Handling

| Situation | Handling |
|---|---|
| Empty or unreadable file | Error message in the UI |
| Missing required column | Error that names the missing column |
| Missing or invalid API key | Message asking the user to set `GROQ_API_KEY` |
| Groq API failure | Error message; the reorder table still shows |
| Invalid JSON from the LLM | Email excluded and failure reported |
| No flagged items | Info message; no emails are drafted |
| Zero average sales | Shown as "No sales", not flagged |
| Negative stock | Warning, row excluded from calculations |

---

## 9. Testing

Test results are recorded in `test-log.md`.

| # | Test input | Expected result | Status |
|---|---|---|---|
| 1 | Valid sample CSV (70+ rows) | Preview and reorder table shown | Not yet run |
| 2 | Empty CSV | Error message | Not yet run |
| 3 | CSV missing `lead_time_days` | Error naming the column | Not yet run |
| 4 | Non-numeric `stock_on_hand` | Error message | Not yet run |
| 5 | Product with zero average sales | "No sales", not flagged | Not yet run |
| 6 | Product with negative stock | Warning, row excluded | Not yet run |
| 7 | Product with stock well above lead-time need | Not flagged, green | Not yet run |
| 8 | Product just below lead time | Flagged, red | Not yet run |
| 9 | Supplier with several flagged items | One email with all of that supplier's items | Not yet run |
| 10 | Email numbers vs pandas values | Exact match | Not yet run |
| 11 | No suppliers flagged | Info message, no emails | Not yet run |
| 12 | Invalid API key | Clear error, table still shown | Not yet run |
| 13 | Invalid AI JSON | Email excluded, failure reported | Not yet run |
| 14 | Supplier isolation check | No supplier's items appear in another's email | Not yet run |

**Prompt improvement (one change):** [Describe the change once made, e.g. adding an instruction to keep emails under 120 words and to use only the supplied numbers.]

**Before/after result:** [Record honestly whether it helped, with the test numbers before and after.]

**Current status:** No end-to-end tests have been run yet.

---

## 10. Responsible AI

- Emails are drafts. A store manager must review and approve each one before sending.
- Each supplier receives only its own items. This is checked by test 14.
- The LLM never calculates quantities, costs, totals or filters. Python fills in all numbers and checks them.
- Only synthetic or public product data is used. No real personal or confidential data is uploaded.
- The API key is stored in `.env` locally or in Streamlit Secrets. It is never committed.
- The LLM output is validated as JSON before it is shown, and anything invalid is excluded.

---

## 11. Setup and Run

**Local**

```bash
pip install -r requirements.txt
cp .env.example .env        # then add your own key
streamlit run app.py
```

**.env**

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

**Streamlit Community Cloud**

Connect the GitHub repository, select `app.py` on the main branch, and add this in the app's Secrets:

```toml
GROQ_API_KEY = "your_groq_api_key"
```

---

## 12. Project Structure

```text
inventory-reorder-advisor/
├── app.py
├── requirements.txt
├── README.md
├── test-log.md
├── .env.example
├── .gitignore
├── data/
│   └── inventory.csv
└── prompts/
    ├── email_drafting.txt
    └── priority_summary.txt
```

---

## 13. Tools and Libraries

| Tool | Purpose |
|---|---|
| Python | Application logic |
| Streamlit | File upload, preview, table, emails and download |
| Pandas | Validation, calculations, flags, grouping and CSV export |
| Groq SDK | Calls the LLM |
| python-dotenv | Loads `.env` for local runs |
| json (standard library) | Parses and checks the LLM output |
| Git / GitHub | Version control and commit history |
| Streamlit Community Cloud | Live deployment |

---

## 14. Limitations

- Formulas and urgency rules are simple proposals and do not account for demand variation, minimum order quantities or supplier pricing changes.
- The LLM can still write poor wording or miss context, so every email must be reviewed.
- The app runs on a small sample CSV and has not been tested on large real datasets.

## Inventory search and AI questions

Search all seven CSV fields and four calculated fields using the search type dropdown. Download matching search results as CSV. The Ask AI About Inventory section accepts natural-language questions and uses Groq to produce a restricted JSON query plan. Pandas executes the plan and displays only the requested matching data, with a separate CSV download. No model-generated code is executed. Supports AND filters, numeric comparisons, sorting, limits and count/sum/mean/min/max (optionally grouped). OR queries and ambiguous questions are unsupported. Review the query plan for correctness. Requires the existing GROQ_API_KEY for AI questions; ordinary search does not require a key.
