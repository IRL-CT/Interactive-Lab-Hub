import json
import time
import requests

MODEL = "qwen3:0.6b"
API_URL = "http://localhost:11434/api/generate"


def generate_manifestation(category):

    prompt = f"""
The user's chosen intention is: {category}.

Generate two short sentences:

1. affirmation: A positive first-person affirmation.
   Use 8 to 15 words. Start with "I".

2. action: One specific, realistic action the user
   can take today. Use 8 to 12 words.

Be warm, encouraging, and grounded.
Do not promise future outcomes.
Avoid vague or repetitive advice.
Return only the requested JSON fields.
"""

    payload = {
        "model": MODEL,
        "system": (
            "You are MANIFEST, a reflective AI device "
            "that encourages positive intentions "
            "and practical actions."
        ),
        "prompt": prompt,
        "think": False,
        "stream": False,
        "keep_alive": "10m",
        "format": {
            "type": "object",
            "properties": {
                "affirmation": {"type": "string"},
                "action": {"type": "string"}
            },
            "required": ["affirmation", "action"]
        },
        "options": {
            "temperature": 0.7,
            "num_predict": 120
        }
    }

    response = requests.post(
        API_URL,
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    result = json.loads(response.json()["response"])

    return result


if __name__ == "__main__":

    category = "Career & Success"

    print("================================")
    print("MANIFEST - AI Generation Test")
    print(f"Model: {MODEL}")
    print(f"Category: {category}")
    print("================================")

    print("Generating...")

    start = time.monotonic()

    result = generate_manifestation(category)

    elapsed = time.monotonic() - start

    print("\nYOUR AFFIRMATION")
    print(result["affirmation"])

    print("\nYOUR NEXT STEP")
    print(result["action"])

    print(f"\nGeneration time: {elapsed:.2f}s")
