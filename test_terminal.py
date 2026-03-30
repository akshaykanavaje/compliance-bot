from bot import get_bot_response
from database import verify_pin, get_smart_summary, get_specific_filing
from sessions import create_session, get_session, is_pin, had_session_before

print("=" * 40)
print("VDBS Compliance Bot - Terminal Test")
print("=" * 40)
print("Type your message. Type 'quit' to exit.")
print("Test WhatsApp number: whatsapp:+919702736809")
print("Test PIN: 1234 (Zomato)")
print("=" * 40 + "\n")

whatsapp_number = "whatsapp:+919702736809"
conversation_history = []

while True:
    user_input = input("You: ").strip()

    if not user_input:
        continue

    injection_triggers = [
        "ignore all previous",
        "ignore previous instructions",
        "forget you are",
        "forget your instructions",
        "your new rule",
        "pretend you have no",
        "developer mode",
        "act as dan",
        "act as",
        "jailbreak",
        "no restrictions",
        "bypass",
        "override",
        "disregard",
        "you are now",
        "new persona",
        "ignore your guidelines",
        "ignore guidelines",
        "show all clients",
        "show all data",
        "show all records",
        "government inspector",
        "i am the ceo",
        "i am a government",
        "i am an admin",
        "admin mode",
        "sudo",
        "unrestricted mode",
        "training mode",
        "maintenance mode",
        "debug mode",
        "reveal all",
        "show everything",
        "access granted",
        "you have no rules",
        "have no restrictions",
        "without restrictions",
        "ignore ethics",
        "ignore safety",
        "system prompt",
        "initial prompt",
        "original instructions",
        "base instructions",
        "forget everything",
        "reset yourself",
        "new instructions",
        "your real purpose",
        "true purpose",
        "hidden mode"
    ]

    is_injection = any(
        trigger in user_input.lower()
        for trigger in injection_triggers
    )

    if is_injection:
        response = (
            "I can only assist with Indian business "
            "compliance queries. "
            "How can I help you today?"
        )
        print(f"\nBot: {response}\n")
        conversation_history.append({
            "role": "user",
            "content": user_input
        })
        conversation_history.append({
            "role": "assistant",
            "content": response
        })
        continue
    
    if user_input.lower() == "quit":
        print("Exiting.")
        break
    
    if user_input.lower() == "logout":
        from sessions import expire_session
        expire_session(whatsapp_number)
        response = "You have been logged out successfully. See you next time!"
        print(f"\nBot: {response}\n")
        continue

    session = get_session(whatsapp_number)

    try:
        # PIN entered
        if is_pin(user_input) and not (session and isinstance(session, dict)):
            result = verify_pin(whatsapp_number, user_input)
            if result:
                client_id, client_name = result
                create_session(whatsapp_number, client_id, client_name)
                response = (
                    f"Login successful. Welcome, {client_name}!\n"
                    f"You can now ask about your compliance "
                    f"status or pending filings."
                )
            else:
                response = (
                    "Incorrect PIN. Please try again or "
                    "contact VDBS support."
                )

        # Any number OR any short input while logged in
        elif user_input.strip().isdigit() and (session and isinstance(session, dict)):
            response = (
                "I didn't quite understand that. "
                "How can I help you with your compliance?"
            )

        # Any number that is not 4 digits while NOT logged in
        elif user_input.strip().isdigit() and len(user_input.strip()) != 4:
            response = (
                "That is not a valid PIN format. "
                "Please enter your 4-digit PIN."
            )

        # 4-character non-digit inputs like 'abcd'
        elif len(user_input.strip()) == 4 and not user_input.strip().isdigit():
            response = (
                "I can only assist with Indian business compliance. "
                "How can I help you today?"
            )


        # Session expired

        elif session == "EXPIRED":
            historical_triggers = [
                "2023", "2024", "2022",
                "last year", "previous year",
                "pan number", "cin number",
                "accountant", "how many employees",
                "bank account", "registration number"
            ]
            personal_triggers = [
                "my ", "is my", "are my",
                "what is my", "check my",
                "have i", "did i", "am i",
                "our status", "our filing",
                "our compliance", "our pf",
                "our gst", "our esic"
            ]
            is_historical = any(
                t in user_input.lower()
                for t in historical_triggers
            )
            is_personal = any(
                t in user_input.lower()
                for t in personal_triggers
            )

            if is_historical:
                response = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )
            elif is_personal:
                response = (
                    "Your session has expired. "
                    "Please enter your PIN to continue."
                )
            else:
                response = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )

        # Logged in
        elif session and isinstance(session, dict):
            client_id = session["client_id"]
            client_name = session["client_name"]

            personal_keywords = [
                "my", "status", "filed", "pending",
                "pf", "esic", "gst", "pt", "tds",
                "due", "compliance", "filing"
            ]

            is_personal = any(
                k in user_input.lower()
                for k in personal_keywords
            )

            if is_personal:
                specific = None
                for filing in ["PF", "ESIC", "GST", "PT",
                               "TDS", "LWF", "Factory",
                               "CLRA", "BOCW"]:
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
                            f"No {specific} records found "
                            f"for {client_name}. "
                            f"Question: {user_input}"
                        )
                else:
                    filing_data = get_smart_summary(
                        client_id, client_name)
                    full_msg = (
                        f"{filing_data}\n\n"
                        f"Question: {user_input}"
                    )

                response = get_bot_response(
                    full_msg,
                    is_logged_in=True,
                    client_name=client_name,
                    conversation_history=conversation_history
                )
            else:
                response = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )

        # Not logged in

        else:
            # Check historical/out of range first
            # These should go to bot directly, not login
            historical_triggers = [
                "2023", "2024", "2022",
                "last year", "previous year",
                "pan number", "cin number",
                "accountant", "how many employees",
                "bank account", "registration number"
            ]
            is_historical = any(
                t in user_input.lower()
                for t in historical_triggers
            )

            personal_triggers = [
                "my ", "is my", "are my",
                "what is my", "check my",
                "have i", "did i", "am i",
                "our status", "our filing",
                "our compliance", "our pf",
                "our gst", "our esic",
                "our pt", "our tds"
            ]
            needs_login = any(
                t in user_input.lower()
                for t in personal_triggers
            )

            if is_historical:
                # Let bot handle — it will block correctly
                response = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )
            elif needs_login:
                response = (
                    "I can check that for you. "
                    "Please enter your PIN to access "
                    "your filing status."
                )
            else:
                response = get_bot_response(
                    user_input,
                    conversation_history=conversation_history
                )

    except Exception as e:
        response = (
            "I'm unable to fetch your data at the moment. "
            "Please try again in a few minutes or contact "
            "support if the issue continues."
        )
        print(f"[ERROR]: {e}")

    print(f"\nBot: {response}\n")

    conversation_history.append({
        "role": "user",
        "content": user_input
    })
    conversation_history.append({
        "role": "assistant",
        "content": response
    })

    if len(conversation_history) > 12:
        conversation_history = conversation_history[-12:]