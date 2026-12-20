Loan Origination & Idempotent Repayment Ledger API

A backend REST API built with FastAPI, Pydantic, and SQLite simulating a core lending ledger. It handles reducing-balance EMI amortization, relational schedule persistence, atomic installment repayments, and idempotency-key deduplication to prevent double charges on network retries.

Key Features

• Reducing-Balance EMI Engine: Converts annual interest rates into monthly cycles, computes fixed monthly EMIs, supports 0% interest (No-Cost EMI) loans, and splits each installment into principal and interest components.
• Relational SQL Persistence: Normalizes loan data across four SQLite tables (Loans, Installments, Payments, and IdempotencyKeys) using foreign keys and atomic transactions.
• Idempotent Repayments: Enforces Idempotency-Key HTTP headers on repayment requests to safely return cached receipts on duplicate retries without double-deducting installments.
• Automated Loan Lifecycle: Tracks installment states (Pending → Paid) and automatically closes the parent loan (ACTIVE → closed) once the final installment clears.

Tech Stack

• Framework: Python 3, FastAPI, Uvicorn
• Validation: Pydantic v2 (BaseModel, Field, @model_validator)
• Database: SQLite (sqlite3)

API Endpoints


Method	Endpoint	Description
POST
	/Request_Loan	Validates loan parameters, generates the monthly amortization schedule, and persists the contract and installments.
GET
	/loan/{iD}	Retrieves the master loan details alongside its ordered monthly installment schedule.
POST
	/loan/repay/{iD}	Processes an EMI payment (requires Idempotency-Key header), updates installment/loan state atomically, and logs the payment receipt.

API EndpointsExport to Sheets

Database Schema

• Loans: id (PK), term, principal, interestRate, status
• Installments: id (PK), loan_id (FK), month_number, EMI, principal_part, interest_part, status
• Payments: loan_id (FK), installment_id (FK), amount, paid_at
• IdempotencyKeys: "idempotency-key" (PK), "installment-id" (FK), "response-json"

Quick Start

1. Clone the repositorybash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
Use code with caution.
2. Install dependenciesbash
pip install -r requirements.txt
Use code with caution.
3. Run the serverbash
uvicorn main:app --reload
Use code with caution.
4. Explore interactive API docs
Open http://127.0.0.1:8000/docs in your browser to test creating loans and sending idempotent repayments.