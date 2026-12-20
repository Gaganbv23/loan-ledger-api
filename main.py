from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, model_validator, Field
import sqlite3 as sq
import json

app = FastAPI()
db_path = "loans.db"

class PaymentInfo(BaseModel):
    currentMonth: int
    emi: float
    currentInstallment: float
    currentInterest: float
    totalDue: float

class LoanRequest(BaseModel):
    principal: int = Field(gt = 0)
    term: int = Field(gt = 0)
    interestRate: float = Field(ge = 0)

class LoanContract(LoanRequest):
    loanID : int = 0
    dueQuantities: list[PaymentInfo] = Field(default_factory=list)
    @model_validator(mode = "after")
    def createContract(self) -> "LoanContract":
        self.dueQuantities.clear()
        p = self.principal
        n = self.term
        r = self.interestRate / 12 / 100

        if r == 0:
            e = float(p / n)
        else:
            e = round(p * (r * ((1 + r) ** n) / (((1 + r) ** n) - 1)), 2)  #EMI calculation
        duePayable = float(p)
        for i in range(1, n + 1):
            interest = round(duePayable * r, 2)
            installment = round(e - interest, 2)
            newPayment = PaymentInfo(currentMonth = i, emi = e, currentInstallment = installment, currentInterest = interest, totalDue = duePayable)
            self.dueQuantities.append(newPayment)
            if i == n: 
                duePayable = 0
            else: 
                duePayable = round(duePayable - installment, 2)
        return self

class RepaymentRequest(BaseModel):
    amount: float = Field(gt = 0)

class IdempotencyResponse(BaseModel):
    month: int
    status: str = "paid"
    remaining_installment: int


@app.post("/Request_Loan", response_model=LoanContract)
def new_contract(req: LoanRequest):
    newLoan = LoanContract(**req.model_dump())
    with sq.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS Loans(
            id INTEGER PRIMARY KEY, 
            term INTEGER,
            principal FLOAT,
            interestRate FLOAT,
            status TEXT DEFAULT "ACTIVE"
            )
        """)
        cursor.execute("INSERT INTO Loans (term, principal, interestRate) values (?,?,?)", (newLoan.term, newLoan.principal, newLoan.interestRate))
        loan_id = cursor.lastrowid
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Installments(
            id INTEGER PRIMARY KEY,
            loan_id INTEGER,
            month_number INTEGER,
            EMI FLOAT,
            principal_part FLOAT,
            interest_part FLOAT,
            status TEXT DEFAULT "Pending",
            CONSTRAINT fk_loanid FOREIGN KEY(loan_id) REFERENCES Loans(id)
            )
        """)
        for item in newLoan.dueQuantities:
            cursor.execute("""
                INSERT INTO Installments (loan_id, month_number, EMI, principal_part, interest_part)
                VALUES (?,?,?,?,?)
                """, (loan_id, item.currentMonth, item.emi, item.currentInstallment, item.currentInterest))
        newLoan.loanID = loan_id
        conn.commit() 
    return newLoan


@app.post("/loan/repay/{iD}")
def repayLoan(iD: int, req: RepaymentRequest, idempotency_key: str = Header(...)):
    with sq.connect(db_path) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS IdempotencyKeys(
            "idempotency-key" TEXT PRIMARY KEY,
            "installment-id" INTEGER,
            "response-json" TEXT,
            CONSTRAINT fk_installment_id FOREIGN KEY("installment-id") REFERENCES Installments(id)
            )
        """)

        cursor.execute ("""
        SELECT "response-json" FROM IdempotencyKeys WHERE "idempotency-key" = ?
        """, (idempotency_key,))
        is_present = cursor.fetchone()

        if is_present:
            return json.loads(is_present[0])
        
        cursor.execute("SELECT status FROM Loans WHERE id = ?", (iD,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code = 404, detail = "Loan not found")
        status = row[0]

        if status == "closed":
            raise HTTPException(status_code = 400, detail = "Loan is already closed")
        else:
            cursor.execute("SELECT EMI FROM Installments WHERE loan_id = ? LIMIT 1", (iD,));
            row_emi = cursor.fetchone()
            if not row_emi:
                raise HTTPException(status_code= 400, detail= "No pending Installments Found")
            curr_emi = row_emi[0]
            if abs(req.amount - curr_emi) > 0.01:
                raise HTTPException(status_code = 400, detail = "Repaid amount is distinct to the Fixed EMI")
            cursor.execute("""
                SELECT id 
                FROM Installments
                WHERE loan_id = ? AND status == "Pending" ORDER BY month_number LIMIT 1
                """, (iD,))
            curr_installment_id = cursor.fetchone()[0]
            cursor.execute("""
                UPDATE Installments 
                SET status = "Paid"
                WHERE id = ?
            """,(curr_installment_id,))

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Payments(
                loan_id INTEGER,
                installment_id INTEGER,
                amount FLOAT,
                paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_loan_id FOREIGN KEY(loan_id) REFERENCES Loans(id),
                CONSTRAINT fk_installment_id FOREIGN KEY(installment_id) REFERENCES Installments(id)
                )
            """)

            cursor.execute("""
                INSERT INTO Payments(loan_id, installment_id, amount)
                VALUES (?,?,?)
            """, (iD, curr_installment_id, req.amount))

            cursor.execute("""
                SELECT COUNT(*)
                FROM Installments 
                WHERE loan_id = ? AND status == "Pending"
            """, (iD,))

            remaining_installments_count = cursor.fetchone()[0]
            if remaining_installments_count == 0:
                 cursor.execute("""
                    UPDATE Loans
                    SET status = "closed"
                    WHERE id = ?
                 """, (iD,))
            cursor.execute("SELECT month_number FROM Installments where id = ?", (curr_installment_id,))
            installment_month = cursor.fetchone()[0]
            idempotency_response = IdempotencyResponse(month = installment_month, remaining_installment = remaining_installments_count)
            cursor.execute("""
                INSERT INTO IdempotencyKeys ("idempotency-key", "installment-id", "response-json")
                VALUES (?,?,?)
            """, (idempotency_key, curr_installment_id, idempotency_response.model_dump_json()))
        conn.commit()
        return idempotency_response

@app.get("/loan/{iD}")
def getLoan(iD: int):
    details = {}

    with sq.connect(db_path) as conn:
        conn.row_factory = sq.Row
        cursor = conn.cursor()
        cursor.execute("SELECT principal, term, interestRate, status FROM Loans WHERE id = ?", (iD,))
        loan_details = cursor.fetchone()
        if not loan_details:
            raise HTTPException(status_code = 404, detail = "Loan not found.")
        loan_detail = dict(loan_details)
        cursor.execute("SELECT id, month_number, EMI, principal_part, interest_part, status FROM Installments WHERE loan_id = ? ORDER BY month_number", (iD,))
        installment_details = cursor.fetchall()
    return {"Loan Details" : loan_detail, "Installment Details" : [dict(installments) for installments in installment_details]}