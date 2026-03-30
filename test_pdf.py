import os
import sys
from groq import Groq
from dotenv import load_dotenv

# ── PDF text extraction ───────────────────────────────────────────────────────
try:
    import pdfplumber
except ImportError:
    print("[ERROR] pdfplumber not installed.")
    print("Run: pip install pdfplumber")
    sys.exit(1)

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ── Prompt ────────────────────────────────────────────────────────────────────
PDF_SYSTEM_PROMPT = """
You are a compliance document analyst for VDBS Consultancy,
a labour law and HR compliance firm in India.

A client has uploaded a compliance-related PDF document.
Your job is to read the document text and return a structured summary.

OUTPUT FORMAT — always follow this exactly:

📄 Document Type: [what kind of document is this]
📋 Summary: [2-3 lines explaining what this document is about in plain English]

⚠️  Critical Details (copy exactly from document — do not paraphrase):
   • Amount due / Fine: [exact figure with ₹ symbol, or "Not mentioned"]
   • Due date / Deadline: [exact date, or "Not mentioned"]
   • Reference / Notice number: [exact number, or "Not mentioned"]
   • Period covered: [exact period, or "Not mentioned"]
   • Penalty if unpaid: [exact text from document, or "Not mentioned"]

❓ What this means (plain English):
   [Explain what the client needs to understand about this document.
    Max 3 lines. No jargon.]

💡 Recommended action:
   [One clear action the client should take. If urgent, say so.]

CRITICAL RULES:
- For all figures, dates, reference numbers — copy EXACTLY from the document.
  Never round, estimate, or paraphrase numbers or dates.
- If a field is not present in the document — write "Not mentioned".
  Never invent data.
- If the document is not compliance-related — say:
  "This does not appear to be a compliance document.
   Please upload a government notice, challan, or compliance report."
- Keep plain English sections simple — imagine explaining to a business
  owner who is not a lawyer.
- Never say "As an AI" or "Based on my training."
"""

# ── PDF text extractor ────────────────────────────────────────────────────────
def extract_pdf_text(pdf_path):
    """Extract all text from a PDF using pdfplumber."""
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text.strip()

# ── Summarise from raw text (used by app.py after PDF download) ───────────────
def summarise_pdf_text(pdf_text):
    """Send already-extracted PDF text to Groq and return structured summary."""
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": PDF_SYSTEM_PROMPT},
            {"role": "user", "content": (
                "Please analyse this compliance document "
                "and provide a structured summary.\n\n"
                f"DOCUMENT TEXT:\n{pdf_text}"
            )}
        ],
        max_tokens=600,
        temperature=0.05
    )
    return response.choices[0].message.content.strip()

# ── Core summariser (file path version — used by terminal tester) ─────────────
def summarise_pdf(pdf_path):
    """Extract text from PDF and return structured summary from Groq."""

    if not os.path.exists(pdf_path):
        return f"[ERROR] File not found: {pdf_path}"

    if not pdf_path.lower().endswith(".pdf"):
        return "[ERROR] Only PDF files are supported."

    print(f"\n📂 Reading: {os.path.basename(pdf_path)}")
    print("⏳ Extracting text from PDF...")

    pdf_text = extract_pdf_text(pdf_path)

    if not pdf_text:
        return (
            "Could not extract text from this PDF.\n"
            "It may be a scanned image-based PDF.\n"
            "Please contact your VDBS consultant with the original document."
        )

    word_count = len(pdf_text.split())
    print(f"✅ Extracted {word_count} words from PDF.")

    # Limit text to avoid exceeding token limits (~3000 words is safe)
    if word_count > 3000:
        pdf_text = " ".join(pdf_text.split()[:3000])
        print("⚠️  Large document — using first 3000 words for analysis.")

    print("🤖 Sending to AI for analysis...\n")

    user_message = f"""
Please analyse this compliance document and provide a structured summary.

DOCUMENT TEXT:
{pdf_text}
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": PDF_SYSTEM_PROMPT},
            {"role": "user",   "content": user_message}
        ],
        max_tokens=600,
        temperature=0.05   # very low — precision matters here
    )

    return response.choices[0].message.content.strip()

# ── Separate prompt for follow-up Q&A ────────────────────────────────────────
PDF_QA_PROMPT = """
You are a compliance document assistant for VDBS Consultancy,
a labour law and HR compliance firm in India.
A client has already received a summary of their document.
They are now asking follow-up questions.

RULES:
- Answer ONLY the specific question asked. Do NOT repeat the full summary.
- Keep answers short — 2 to 4 lines maximum.
- For numbers, dates, reference numbers — quote exactly from the document.
  Never round or estimate.

TWO TYPES OF QUESTIONS — handle differently:

TYPE 1 — Document-specific questions:
  "what is the reference number", "what is the deadline",
  "what is the fine amount", "who issued this notice" etc.
  → Answer from the document text only.
  → If not in the document: "That information is not in this
    document. Please contact your VDBS consultant."

TYPE 2 — General compliance knowledge questions:
  "what is Section 7A", "what is ESIC", "what is GSTR-3B",
  "what does Section 79 mean", "what is EPF Act" etc.
  → Answer from your general knowledge of Indian compliance law.
  → Keep it short and plain English. No jargon.
  → These are public knowledge questions — always answer them.

OUT OF SCOPE — cricket, politics, weather, personal finance:
  → "I can only assist with compliance related questions."

- Never invent document data. Never say "As an AI".
- Sound like a knowledgeable colleague, not a robot.
"""

# ── Follow-up Q&A on same PDF ─────────────────────────────────────────────────
def answer_pdf_question(question, pdf_text, conversation_history):
    """Answer a follow-up question about the uploaded PDF."""

    messages = [
        {"role": "system", "content": PDF_QA_PROMPT},
        {
            "role": "user",
            "content": f"Here is the document text for reference:\n{pdf_text}"
        },
        {
            "role": "assistant",
            "content": "Got it. What would you like to know about this document?"
        }
    ]

    # Add conversation history (last 6 exchanges)
    messages.extend(conversation_history[-6:])
    messages.append({"role": "user", "content": question})

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=messages,
        max_tokens=300,
        temperature=0.05
    )

    return response.choices[0].message.content.strip()

# ── Terminal interface ────────────────────────────────────────────────────────
def main():
    print("=" * 50)
    print("  VDBS PDF Analyser — Terminal Test")
    print("=" * 50)
    print("Supported: Government notices, challans,")
    print("           compliance reports, demand letters")
    print("=" * 50)

    # Get PDF path from user
    while True:
        pdf_path = input("\n📎 Enter PDF file path (or 'quit' to exit): ").strip()

        if pdf_path.lower() == "quit":
            print("Exiting.")
            break

        # Strip surrounding quotes if user dragged and dropped file
        pdf_path = pdf_path.strip('"').strip("'")

        # Summarise the PDF
        summary = summarise_pdf(pdf_path)
        print("\n" + "=" * 50)
        print(summary)
        print("=" * 50)

        # Store PDF text for follow-up questions
        pdf_text = ""
        if os.path.exists(pdf_path):
            try:
                pdf_text = extract_pdf_text(pdf_path)
                if len(pdf_text.split()) > 3000:
                    pdf_text = " ".join(pdf_text.split()[:3000])
            except Exception:
                pass

        # Follow-up Q&A loop on same PDF
        if pdf_text:
            conversation_history = []
            print("\n💬 You can now ask questions about this document.")
            print("   Type 'new' to upload a different PDF.")
            print("   Type 'quit' to exit.\n")

            while True:
                question = input("You: ").strip()

                if not question:
                    continue

                if question.lower() == "quit":
                    print("Exiting.")
                    return

                if question.lower() == "new":
                    print("\n" + "=" * 50)
                    break  # Go back to PDF upload prompt

                answer = answer_pdf_question(
                    question, pdf_text, conversation_history
                )
                print(f"\nBot: {answer}\n")

                conversation_history.append(
                    {"role": "user", "content": question}
                )
                conversation_history.append(
                    {"role": "assistant", "content": answer}
                )

                if len(conversation_history) > 12:
                    conversation_history = conversation_history[-12:]

if __name__ == "__main__":
    main()