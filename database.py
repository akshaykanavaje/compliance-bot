import mysql.connector
from dotenv import load_dotenv
import os

load_dotenv()

def get_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST"),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE")
    )

def verify_pin(whatsapp_number, pin):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT client_id, client_name 
        FROM clients 
        WHERE whatsapp_number = %s AND pin = %s
    """, (whatsapp_number, pin))
    result = c.fetchone()
    conn.close()
    return result

def get_smart_summary(client_id, client_name):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT filing_type, month, status, due_date, amount 
        FROM filings 
        WHERE client_id = %s
        ORDER BY month DESC
    """, (client_id,))
    filings = c.fetchall()
    conn.close()

    if not filings:
        return f"No filing records found for {client_name}."

    filed = []
    missed = []
    pending = []
    late = []

    for filing_type, month, status, due_date, amount in filings:
        line = f"{filing_type} — {month}"
        if status == "Filed":
            filed.append(f"✅ {line}")
        elif status == "Missed":
            missed.append(f"❌ {line} (Rs {amount} at risk)")
        elif status == "Late":
            late.append(f"⚠️ {line} (filed late)")
        else:
            pending.append(f"🟡 {line} (due {due_date})")

    summary = f"Compliance status for {client_name}:\n\n"

    if missed:
        summary += "Needs immediate attention:\n"
        summary += "\n".join(missed) + "\n\n"

    if late:
        summary += "Filed late:\n"
        summary += "\n".join(late) + "\n\n"

    if pending:
        summary += "Upcoming:\n"
        summary += "\n".join(pending) + "\n\n"

    if filed:
        summary += "Completed:\n"
        summary += "\n".join(filed[:5])
        if len(filed) > 5:
            summary += f"\n...and {len(filed)-5} more filed on time."

    return summary.strip()

def get_specific_filing(client_id, filing_type):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT filing_type, month, status, due_date, amount
        FROM filings
        WHERE client_id = %s 
        AND filing_type LIKE %s
        ORDER BY month DESC
        LIMIT 3
    """, (client_id, f"%{filing_type}%"))
    results = c.fetchall()
    conn.close()
    return results