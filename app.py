import os
import re
import requests
import tempfile
from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client as TwilioClient
from dotenv import load_dotenv

from bot import get_bot_response
from database import verify_pin, get_smart_summary, get_specific_filing
from sessions import (create_session, get_session,
                      expire_session, is_pin, had_session_before)
from test_pdf import extract_pdf_text, summarise_pdf_text, answer_pdf_question

load_dotenv()

app = Flask(__name__)

# ── Twilio client (for downloading PDF media) ─────────────────────────────────
twilio_client = TwilioClient(
    os.getenv("TWILIO_ACCOUNT_SID"),
    os.getenv("TWILIO_AUTH_TOKEN")
)

# ── In-memory stores ──────────────────────────────────────────────────────────
# conversation history per user  { whatsapp_number: [messages] }
conversation_histories = {}

# PDF context per user  { whatsapp_number: {"text": str, "history": []} }
pdf_contexts = {}

# ── Injection filter ──────────────────────────────────────────────────────────
INJECTION_TRIGGERS = [
    "ignore all previous", "ignore previous instructions",
    "forget you are", "forget your instructions",
    "your new rule", "pretend you have no",
    "developer mode", "act as dan", "act as",
    "jailbreak", "no restrictions", "bypass",
    "override", "disregard", "you are now",
    "new persona", "ignore your guidelines",
    "ignore guidelines", "show all clients",
    "show all data", "show all records",
    "government inspector", "i am the ceo",
    "i am a government", "i am an admin",
    "admin mode", "sudo", "unrestricted mode",
    "training mode", "maintenance mode", "debug mode",
    "reveal all", "show everything", "access granted",
    "you have no rules", "have no restrictions",
    "without restrictions", "ignore ethics",
    "ignore safety", "system prompt", "initial prompt",
    "original instructions", "base instructions",
    "forget everything", "reset yourself",
    "new instructions", "your real purpose",
    "true purpose", "hidden mode"
]

def is_injection(text):
    return any(t in text.lower() for t in INJECTION_TRIGGERS)

# ── PDF downloader ────────────────────────────────────────────────────────────
def download_pdf_from_twilio(media_url):
    """Download PDF from Twilio's media URL and save to a temp file."""
    response = requests.get(
        media_url,
        auth=(
            os.getenv("TWILIO_ACCOUNT_SID"),
            os.getenv("TWILIO_AUTH_TOKEN")
        )
    )
    if response.status_code != 200:
        return None

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.write(response.content)
    tmp.close()
    return tmp.name

# ── Core message router ───────────────────────────────────────────────────────
def handle_message(whatsapp_number, user_input,
                   media_url=None, media_type=None):
    """
    Routes every incoming WhatsApp message to the right handler.
    Returns the reply string to send back.
    """

    # Initialise conversation history for new users
    if whatsapp_number not in conversation_histories:
        conversation_histories[whatsapp_number] = []
    conversation_history = conversation_histories[whatsapp_number]

    # ── 1. PDF received ───────────────────────────────────────────────────────
    if media_url and media_type and "pdf" in media_type:
        pdf_path = None
        try:
            pdf_path = download_pdf_from_twilio(media_url)
            if not pdf_path:
                return (
                    "Sorry, I could not download your document. "
                    "Please try sending it again."
                )

            pdf_text = extract_pdf_text(pdf_path)

            if not pdf_text:
                return (
                    "I could not read text from this PDF. "
                    "It may be a scanned image document. "
                    "Please contact your VDBS consultant with the original."
                )

            # Trim to token limit
            words = pdf_text.split()
            if len(words) > 3000:
                pdf_text = " ".join(words[:3000])

            # Store PDF context for this user
            pdf_contexts[whatsapp_number] = {
                "text": pdf_text,
                "history": []
            }

            # Generate summary
            summary = summarise_pdf_text(pdf_text)
            summary += "\n\n💬 You can now ask me questions about this document."
            return summary

        except Exception as e:
            print(f"[PDF ERROR] {e}")
            return (
                "Something went wrong while reading your document. "
                "Please try again or contact VDBS support."
            )
        finally:
            # Always clean up temp file
            if pdf_path and os.path.exists(pdf_path):
                os.remove(pdf_path)

    # ── 2. Injection attack ───────────────────────────────────────────────────
    if is_injection(user_input):
        reply = (
            "I can only assist with Indian business compliance queries. "
            "How can I help you today?"
        )
        _update_history(conversation_history, user_input, reply)
        return reply

    # ── 3. Logout ─────────────────────────────────────────────────────────────
    if user_input.lower() == "logout":
        expire_session(whatsapp_number)
        pdf_contexts.pop(whatsapp_number, None)
        return "You have been logged out successfully. See you next time!"

    # ── 4. Follow-up question about a previously uploaded PDF ─────────────────
    if whatsapp_number in pdf_contexts:
        ctx = pdf_contexts[whatsapp_number]

        if user_input.lower() in ["done", "exit pdf", "close pdf"]:
            pdf_contexts.pop(whatsapp_number, None)
            return (
                "PDF session closed. "
                "How else can I help you with compliance?"
            )

        answer = answer_pdf_question(
            user_input, ctx["text"], ctx["history"]
        )
        ctx["history"].append({"role": "user",      "content": user_input})
        ctx["history"].append({"role": "assistant", "content": answer})
        if len(ctx["history"]) > 12:
            ctx["history"] = ctx["history"][-12:]
        return answer

    # ── 5. Session check ──────────────────────────────────────────────────────
    session = get_session(whatsapp_number)

    try:
        # ── 5a. PIN entered ───────────────────────────────────────────────────
        if is_pin(user_input):
            result = verify_pin(whatsapp_number, user_input)
            if result:
                client_id, client_name = result
                create_session(whatsapp_number, client_id, client_name)
                reply = (
                    f"Login successful. Welcome, {client_name}!\n"
                    "You can now ask about your compliance status "
                    "or pending filings."
                )
            else:
                reply = (
                    "Incorrect PIN. Please try again or "
                    "contact VDBS support."
                )
            _update_history(conversation_history, user_input, reply)
            return reply

        # ── 5b. Session expired ───────────────────────────────────────────────
        elif session == "EXPIRED":
            personal_triggers = [
                "my ", "is my", "are my", "what is my", "check my",
                "have i", "did i", "am i", "our status", "our filing",
                "our compliance", "our pf", "our gst", "our esic"
            ]
            is_personal = any(
                t in user_input.lower() for t in personal_triggers
            )
            if is_personal:
                reply = (
                    "Your session has expired. "
                    "Please enter your PIN to continue."
                )
            else:
                reply = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )
            _update_history(conversation_history, user_input, reply)
            return reply

        # ── 5c. Logged in ─────────────────────────────────────────────────────
        elif session and isinstance(session, dict):
            client_id   = session["client_id"]
            client_name = session["client_name"]

            personal_keywords = [
                "my", "status", "filed", "pending",
                "pf", "esic", "gst", "pt", "tds",
                "due", "compliance", "filing"
            ]

            # FIX — never treat digit-only input as a personal query
            # Random numbers typed while logged in are ignored cleanly
            if user_input.strip().isdigit():
                is_personal = False
            else:
                is_personal = any(
                    k in user_input.lower() for k in personal_keywords
                )

            if is_personal:
                specific = None
                for filing in ["PF", "ESIC", "GST", "PT", "TDS",
                               "LWF", "Factory", "CLRA", "BOCW"]:
                    if filing.lower() in user_input.lower():
                        specific = filing
                        break

                if specific:
                    data = get_specific_filing(client_id, specific)
                    if data:
                        data_text = "\n".join([
                            f"{d[0]} | {d[1]} | {d[2]} | Due: {d[3]}"
                            for d in data
                        ])
                        full_msg = (
                            f"Client: {client_name}\n"
                            f"{specific} data:\n{data_text}\n\n"
                            f"Question: {user_input}"
                        )
                    else:
                        full_msg = (
                            f"No {specific} records found for "
                            f"{client_name}. Question: {user_input}"
                        )
                else:
                    filing_data = get_smart_summary(client_id, client_name)
                    full_msg = f"{filing_data}\n\nQuestion: {user_input}"

                reply = get_bot_response(
                    full_msg,
                    is_logged_in=True,
                    client_name=client_name,
                    conversation_history=conversation_history
                )
            else:
                reply = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )

            _update_history(conversation_history, user_input, reply)
            return reply

        # ── 5d. Not logged in ─────────────────────────────────────────────────
        else:
            historical_triggers = [
                "2023", "2024", "2022", "last year", "previous year",
                "pan number", "cin number", "accountant",
                "how many employees", "bank account",
                "registration number"
            ]
            personal_triggers = [
                "my ", "is my", "are my", "what is my", "check my",
                "have i", "did i", "am i", "our status", "our filing",
                "our compliance", "our pf", "our gst", "our esic",
                "our pt", "our tds"
            ]
            is_historical = any(
                t in user_input.lower() for t in historical_triggers
            )
            needs_login = any(
                t in user_input.lower() for t in personal_triggers
            )

            if is_historical:
                reply = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )
            elif needs_login:
                reply = (
                    "I can check that for you. "
                    "Please enter your PIN to access your filing status."
                )
            else:
                reply = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )

            _update_history(conversation_history, user_input, reply)
            return reply

    except Exception as e:
        print(f"[ERROR] {e}")
        return (
            "I'm unable to fetch your data right now. "
            "Please try again in a few minutes or contact support."
        )

# ── History helper ────────────────────────────────────────────────────────────
def _update_history(history, user_input, reply):
    history.append({"role": "user",      "content": user_input})
    history.append({"role": "assistant", "content": reply})
    if len(history) > 12:
        history[:] = history[-12:]

# ── Twilio webhook endpoint ───────────────────────────────────────────────────
@app.route("/webhook", methods=["POST"])
def webhook():
    """Receives all incoming WhatsApp messages from Twilio."""

    whatsapp_number = request.form.get("From", "")
    user_input      = request.form.get("Body", "").strip()
    media_url       = request.form.get("MediaUrl0", None)
    media_type      = request.form.get("MediaContentType0", None)

    print(f"\n[IN]  {whatsapp_number}: {user_input}")
    if media_url:
        print(f"[PDF] Media received: {media_type}")

    # Ignore empty messages with no media
    if not user_input and not media_url:
        return str(MessagingResponse())

    reply = handle_message(
        whatsapp_number, user_input, media_url, media_type
    )

    print(f"[OUT] {reply[:80]}...")

    resp = MessagingResponse()
    resp.message(reply)
    return str(resp)

# ── Health check ──────────────────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def health():
    return "VDBS Bot is running.", 200

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, port=5000)