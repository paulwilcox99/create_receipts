import json
import re

import pdfplumber
from openai import OpenAI

from config import MODEL, MAX_TOKENS_PARSE

PARSE_SYSTEM_PROMPT = """You are a financial data extraction assistant. You will be given raw text extracted from an American Express credit card statement.

Your job is to extract every charge/transaction and return a JSON array. Each element must have:
  - "date": string in YYYY-MM-DD format (input may be MM/DD/YY — convert it)
  - "description": string, the merchant name cleaned up (remove city/state, prefixes like TST*, CLDTKN, AMAZON.COM*, GOOGLE*, WWW., SQ *, etc., and make it human-readable)
  - "amount": number (float), positive for charges, negative for credits/payments

Rules:
- IGNORE lines that start with REF#, ROC NUMBER, or are phone numbers.
- IGNORE category descriptor lines (e.g. "RESTAURANTS", "MERCHANDISE", "TRAVEL").
- IGNORE payments, credits, or lines that are account-level (opening/closing balance, minimum payment, etc.).
- Amounts may contain commas (e.g. "2,805.00") — strip commas before parsing.
- Only extract actual merchant charges.
- Return ONLY a JSON object with a single key "charges" whose value is an array.

Example output:
{"charges": [
  {"date": "2025-10-30", "description": "Anthropic", "amount": 121.07},
  {"date": "2025-11-01", "description": "Starbucks", "amount": 6.75}
]}"""


def extract_text(pdf_path: str) -> str:
    """Extract all text from PDF using pdfplumber."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
    return "\n".join(pages)


def parse_charges(raw_text: str, client: OpenAI = None) -> list[dict]:
    """Send raw statement text to GPT-4o and return list of charge dicts."""
    if client is None:
        client = OpenAI()

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=MAX_TOKENS_PARSE,
        messages=[
            {"role": "system", "content": PARSE_SYSTEM_PROMPT},
            {"role": "user", "content": f"Extract all charges from this statement:\n\n{raw_text}"},
        ],
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content
    data = json.loads(content)

    # GPT-4o may wrap the array in a key like {"charges": [...]} or {"transactions": [...]}
    if isinstance(data, list):
        charges = data
    elif isinstance(data, dict):
        # Find the first list value
        charges = next((v for v in data.values() if isinstance(v, list)), [])
    else:
        charges = []

    # Validate and coerce each charge
    valid = []
    for item in charges:
        try:
            charge = {
                "date": str(item["date"]),
                "description": str(item["description"]),
                "amount": float(str(item["amount"]).replace(",", "")),
            }
            valid.append(charge)
        except (KeyError, ValueError, TypeError):
            continue

    return valid
