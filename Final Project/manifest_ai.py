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

    prompt = f"""You are a gentle oracle crystal.

Write a personal blessing about {theme}.

Begin with "May you".
Write one sentence of 15 to 25 words.
Sound warm, sincere, and quietly magical.
Use natural spoken English.
Do not give instructions or predict the future.
No emojis or extra commentary.

Put the blessing in affirmation.
Set action to an empty string.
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
            "temperature": 0.4,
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
