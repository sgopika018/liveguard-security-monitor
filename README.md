# liveguard-security-monitor
# DocuMind AI - Intelligent Document Processing

DocuMind AI is a document-processing demo for invoices. Upload a PDF, JPG, or PNG to extract invoice fields, validate required information and line totals, flag duplicate invoice numbers, review potential inconsistencies, and export the result as JSON or CSV.

## Run locally

In PowerShell, open two terminals in the `liveguard` project folder.

Backend:

```powershell
cd backend
# If needed, create the environment first: py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Use **Analyze sample** for the included invoice, or upload a PDF, JPG, or PNG (up to 10 MB).

The sidebar navigates to the dashboard, document history, the current document's validation checks, and the manual review queue. Selecting a saved document opens its report; the profile button opens workspace information and a dashboard refresh action.

## Deploy to Render

The repository root contains a Render Blueprint for the FastAPI backend and Vite frontend.

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint**, connect the repository, and apply the `render.yaml` Blueprint.
3. Wait for both `liveguard-api` and `liveguard-ui` to finish deploying. Open the `liveguard-ui` URL.

The Blueprint configures `VITE_API_URL` and `CORS_ORIGINS` for the default Render service URLs. If Render assigns different URLs, update those environment variables to match: `VITE_API_URL` must be the backend URL, and `CORS_ORIGINS` must include the frontend origin. Redeploy after changing either value.

Render's local SQLite files are ephemeral on the default filesystem. Treat this as a demo deployment: uploaded-document history and event data can be lost when the service restarts or redeploys. Use persistent storage or a managed database before relying on stored data in production. Scanned-PDF/image OCR also requires the Tesseract executable, which is not included in this Blueprint.

## Document processing

- Text PDFs are read locally; scanned PDFs and images use Tesseract OCR.
- Install the Tesseract executable separately and make sure it is on `PATH` to enable image/scanned-page OCR.
- Extracted invoice fields and processing history are stored in `backend/documents.db`.
- Required-field checks, invoice-date validation, line-item total checks, and duplicate-number checks are deterministic demo rules.
- The risk indicator is an explainable heuristic for prioritizing manual review. It is not a validated fraud probability and does not establish fraud.
- Sample dashboard metrics are based on documents processed in the local database, not benchmark results.

The original LiveGuard chat-security API remains available in the backend; DocuMind is the primary frontend experience.
