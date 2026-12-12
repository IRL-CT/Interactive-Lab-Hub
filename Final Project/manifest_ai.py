import json
import time
import requests

MODEL = "qwen3:0.6b"
API_URL = "http://localhost:11434/api/generate"


def generate_manifestation(category):

    themes = {
        "Career & Success":
            "new opportunities, ambition, meaningful achievements",
        "Love & Connection":
            "feeling loved, belonging, trust, meaningful relationships",
        "Growth & Confidence":
            "self-belief, courage, accepting imperfections",
        "Peace & Happiness":
            "inner peace, rest, letting go, everyday joy"
    }

    theme = themes.get(category, category)

    prompt = f"""Write a blessing about {theme}.

Start with "May you".
Write exactly one sentence.
Use 12 to 20 words.
Make it warm, poetic, and natural.
Do not give advice.

Return the sentence in affirmation.
Set action to an empty string.
"""

    payload = {
        "model": MODEL,
        "system": "You are a gentle oracle offering poetic blessings, not advice or predictions.",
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
            "temperature": 0.6,
            "num_predict": 100
        }
    }

    response = requests.post(
        API_URL,
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    result = json.loads(response.json()["response"])

    blessing = result.get("affirmation", "").strip()

    if not blessing.lower().startswith("may you "):
        raise ValueError("Invalid blessing opening")

    if not 12 <= len(blessing.split()) <= 25:
        raise ValueError("Invalid blessing length")

    if len([x for x in blessing.split(".") if x.strip()]) != 1:
        raise ValueError("Multiple sentences")

    if not blessing.endswith("."):
        blessing += "."

    result["affirmation"] = blessing
    result["action"] = ""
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
