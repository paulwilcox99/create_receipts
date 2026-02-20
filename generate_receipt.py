import json

from openai import OpenAI

from config import MODEL, MAX_TOKENS_RECEIPT

RECEIPT_SYSTEM_PROMPT = """You are a receipt generation assistant. Given a merchant charge from a credit card statement, you will generate realistic receipt data.

Your output must be a JSON object with these fields:
  - "type": one of "text", "pdf", or "image"
  - "style": one of "thermal", "modern", "restaurant_check" (only relevant when type is "image"; use "thermal" for others)
  - "vendor_name": string, the clean merchant name
  - "address": string, a realistic street address for this type of merchant
  - "city_state_zip": string, e.g. "San Francisco, CA 94105"
  - "phone": string, e.g. "(415) 555-0182"
  - "items": array of objects, each with "name" (string), "qty" (integer), "price" (float)
  - "subtotal": float
  - "tax_rate": float (e.g. 0.0875 for 8.75%)
  - "tax": float
  - "total": float (must match the charge amount exactly)
  - "payment_method": string, e.g. "Visa", "Mastercard", "Amex", "Discover"
  - "last4": string, exactly 4 digits — INVENT this, do NOT use any real card data
  - "auth_code": string, 6 alphanumeric characters — INVENT this
  - "transaction_id": string — INVENT this
  - "timestamp": string in format "HH:MM:SS" — a realistic time of day for this merchant type
  - "thank_you": string, a brief thank-you message appropriate for the merchant

Receipt type selection guide (use judgment, occasionally deviate for variety):
  - Restaurant / café / bar → image (thermal or restaurant_check style)
  - Gas station / convenience store → image (thermal)
  - Grocery store → image (modern)
  - Hotel / airline / travel agency → pdf
  - Online retail (Amazon, etc.) → pdf
  - Subscription / streaming service → text
  - Utility / phone / internet bill → text
  - Other retail → any type, any style

CRITICAL PRIVACY RULE: You must INVENT all payment details. Never use real card numbers, account numbers, authorization codes, or transaction IDs from the statement. Generate plausible but fictional values.

The items array should be realistic for the merchant type and add up correctly:
  sum(item.qty * item.price) ≈ subtotal
  tax = subtotal * tax_rate (rounded to 2 decimal places)
  total = subtotal + tax (must equal the charge amount)

Adjust item prices proportionally to make the total match the charge amount exactly.

Return ONLY valid JSON — no markdown, no explanation."""


def generate_receipt_data(charge: dict, client: OpenAI = None) -> dict:
    """Call GPT-4o to generate realistic receipt data for a charge."""
    if client is None:
        client = OpenAI()

    user_content = (
        f"Generate a receipt for this charge:\n"
        f"  Merchant: {charge['description']}\n"
        f"  Date: {charge['date']}\n"
        f"  Amount: ${charge['amount']:.2f}"
    )

    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                max_tokens=MAX_TOKENS_RECEIPT,
                messages=[
                    {"role": "system", "content": RECEIPT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content
            data = json.loads(content)

            # Validate required fields exist
            required = ["type", "vendor_name", "items", "total"]
            for field in required:
                if field not in data:
                    raise ValueError(f"Missing field: {field}")

            # Ensure total matches charge amount (clamp to avoid drift)
            data["total"] = round(charge["amount"], 2)

            # Ensure type is valid
            if data.get("type") not in ("text", "pdf", "image"):
                data["type"] = "text"

            # Ensure style is valid
            if data.get("style") not in ("thermal", "modern", "restaurant_check"):
                data["style"] = "thermal"

            return data

        except (json.JSONDecodeError, ValueError, KeyError) as e:
            if attempt == 0:
                # Retry with stricter prompt
                user_content += "\n\nIMPORTANT: Return ONLY a valid JSON object, nothing else."
                continue
            raise RuntimeError(f"Failed to generate receipt data: {e}") from e
