# Loan Origination & Idempotent Repayment Ledger API

A backend REST API built with **FastAPI, Pydantic, and SQLite**, simulating a core lending ledger.

The application handles reducing-balance EMI amortization, relational schedule persistence, atomic installment repayments, and idempotency-key deduplication to prevent duplicate charges during network retries.

## Key Features

- **Reducing-Balance EMI Engine:** Converts annual interest rates into monthly cycles, calculates fixed monthly EMIs, supports 0% interest (No-Cost EMI) loans, and splits each installment into principal and interest components.
- **Relational SQL Persistence:** Normalizes loan data across four SQLite tables (`Loans`, `Installments`, `Payments`, and `IdempotencyKeys`) using foreign keys and atomic transactions.
- **Idempotent Repayments:** Enforces `Idempotency-Key` HTTP headers on repayment requests. Duplicate requests safely return cached payment receipts without processing the same installment twice.
- **Automated Loan Lifecycle:** Tracks installment states (`Pending` → `Paid`) and automatically closes the parent loan (`ACTIVE` → `CLOSED`) once the final installment is paid.

## Tech Stack

| Component | Technology |
|---|---|
| Language | Python 3 |
| Framework | FastAPI |
| ASGI Server | Uvicorn |
| Validation | Pydantic v2 |
| Database | SQLite (`sqlite3`) |

**Pydantic Features Used:** `BaseModel`, `Field`, and `@model_validator`.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/Request_Loan` | Validates loan parameters, generates the monthly amortization schedule, and persists the loan contract and installments. |
| `GET` | `/loan/{iD}` | Retrieves master loan details alongside its ordered monthly installment schedule. |
| `POST` | `/loan/repay/{iD}` | Processes an EMI payment, updates installment and loan states atomically, and logs the payment receipt. Requires an `Idempotency-Key` header. |

## Database Schema

The application uses four relational SQLite tables.

### 1. Loans

Stores the master loan contract.

- `id` (Primary Key)
- `term`
- `principal`
- `interestRate`
- `status`

### 2. Installments

Stores the monthly amortization schedule.

- `id` (Primary Key)
- `loan_id` (Foreign Key)
- `month_number`
- `EMI`
- `principal_part`
- `interest_part`
- `status`

### 3. Payments

Records successfully processed installment payments.

- `loan_id` (Foreign Key)
- `installment_id` (Foreign Key)
- `amount`
- `paid_at`

### 4. IdempotencyKeys

Stores request keys and their corresponding cached responses.

- `idempotency-key` (Primary Key)
- `installment-id` (Foreign Key)
- `response-json`

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/Gaganbv23/loan-ledger-api.git
cd loan-ledger-api
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Start the development server

```bash
uvicorn main:app --reload
```

### 4. Explore the API documentation

Open the interactive Swagger UI in your browser:

[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

Use the interface to create loan contracts, retrieve amortization schedules, and test idempotent repayment requests.

---

*Built with Python, FastAPI, and SQLite.*
