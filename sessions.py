from database import get_connection
from datetime import datetime, timedelta

SESSION_TIMEOUT_HOURS = 0
SESSION_TIMEOUT_MINUTES = 5

def create_session(whatsapp_number, client_id, client_name):
    conn = get_connection()
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("""
        REPLACE INTO sessions 
        VALUES (%s, %s, %s, %s, %s, 1)
    """, (whatsapp_number, client_id, client_name, now, now))
    conn.commit()
    conn.close()

def get_session(whatsapp_number):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT client_id, client_name, last_active, is_active
        FROM sessions 
        WHERE whatsapp_number = %s
    """, (whatsapp_number,))
    result = c.fetchone()
    conn.close()

    if not result:
        return None

    client_id, client_name, last_active, is_active = result

    if not is_active:
        return None

    last_active_time = datetime.fromisoformat(str(last_active))
    if datetime.now() - last_active_time > timedelta(minutes=SESSION_TIMEOUT_MINUTES):
        expire_session(whatsapp_number)
        return "EXPIRED"

    update_last_active(whatsapp_number)
    return {"client_id": client_id, "client_name": client_name}

def update_last_active(whatsapp_number):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE sessions 
        SET last_active = %s 
        WHERE whatsapp_number = %s
    """, (datetime.now().isoformat(), whatsapp_number))
    conn.commit()
    conn.close()

def expire_session(whatsapp_number):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE sessions 
        SET is_active = 0 
        WHERE whatsapp_number = %s
    """, (whatsapp_number,))
    conn.commit()
    conn.close()

def had_session_before(whatsapp_number):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT is_active 
        FROM sessions 
        WHERE whatsapp_number = %s
    """, (whatsapp_number,))
    result = c.fetchone()
    conn.close()
    return result is not None

def is_pin(text):
    return text.strip().isdigit() and len(text.strip()) == 4