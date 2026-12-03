# InvoiceGuard AI
Synthetic SME invoice financing risk evaluator for the Ziro agent development assignment.

## Run locally (Windows PowerShell)
Use Python 3.11 or 3.12 recommended. Open this folder in VS Code.
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m streamlit run app.py
```
Open http://localhost:8501. No API keys needed. On macOS/Linux use `.venv/bin/python` instead.

## Demo
Select valid, duplicate, amount_match, invalid_gst or incomplete in the sidebar. Keep the default debtor and ledger for the baseline. Click Run underwriting agent. Expected decisions: Approve, Reject, Review, Review, Review respectively. Download audit PDF; approved cases also expose an indicative term sheet. Try changing debtor GSTIN or repayment counts. Assessment date defaults to the fictional December 3, 2026 snapshot.

## Architecture
LangGraph StateGraph: extract -> conditional routing (failure goes directly to decision) -> GST -> duplicate -> finance -> consistency -> decision. Each node updates shared state, risk contributions, flags and trace. This is a deterministic tool-based agent, not an LLM or trained model. `engine.py` contains the tools; `workflow.py` orchestrates them; `reports.py` produces PDFs; `app.py` is the UI. `generate_data.py` recreates all fixtures. SQLite is seeded in memory from historical CSV on every run, so demo users cannot modify each other's funded records. It is a historical screening tool, not a transactional loan origination system.

## Input format
PDFs must contain selectable text, or upload UTF-8 TXT. Use the supplied mock invoice format: one field per line, `Invoice Number: ...`, `Seller GSTIN: ...`, `Buyer GSTIN: ...`, `Invoice Date: YYYY-MM-DD`, `Due Date: YYYY-MM-DD`, `Item: description | quantity | unit price`, `Total INR: amount`. Repeat Item lines as needed. Prices are gross inclusive amounts for this demo. No OCR or arbitrary layout support. GST data is fictional, not connected to the government. Repayment counts and ledger are manually supplied, not independently verified.

## Policy
GST format/checksum and mock compliance: 20 points; duplicates: 30; repayment: 20; cash flow: 20; invoice consistency: 10. Score <=30 approve, 31–60 review, >60 reject. Confirmed seller/invoice number duplicate overrides score and rejects; amount-only match or missing/invalid evidence blocks approval and routes to review. Extraction failure yields conservative score 100 and review, not a fraud allegation. Annual illustrative rate = 11 + 0.08 * score for approvals only. Advance 80%; simple interest on advance for invoice tenor (not remaining days). Cash flow default probability is a synthetic logistic heuristic using negative months and coverage, not calibrated or validated. No real lending decisions should use this demo.

## Testing and safe failure
`python -m pytest -q` runs fixture, mismatch, invalid repayment, corrupt PDF, checksum and graph parity tests. Incomplete PDF stops extraction, reports Review, leaves duplicate status Not run, and blocks pricing and term sheet. Core tests were executed in the packaging environment: 9 passed, 1 skipped (LangGraph unavailable). Streamlit and LangGraph integration must be tested locally after installing dependencies.

## Deploy
Create a public GitHub repository, then run:
```powershell
git init
git add .
git commit -m "Build InvoiceGuard AI"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/invoiceguard-ai.git
git push -u origin main
```
Sign in to https://share.streamlit.io/ with GitHub, create an app from the repository, select main branch and app.py, deploy. Verify the public link in an incognito window. Do not upload real invoices or secrets. Submit repository, live link, video and testing note to Ziro. Deployment and video are not included as completed actions.
