import os
import json
import http.client

def diagnose_openai_key():
    key = os.getenv("OPENAI_API_KEY")

    print("=== OpenAI API Diagnostic ===")

    if not key:
        print("OPENAI_API_KEY is NOT set in environment")
        return

    print("✔ OPENAI_API_KEY is set")
    print("Key prefix:", key[:15])
    print("Key length:", len(key))

    if key.strip() != key:
        print("⚠ WARNING: Key has leading/trailing whitespace")

    if "\n" in key or "\r" in key:
        print("⚠ WARNING: Key contains newline characters")

    conn = http.client.HTTPSConnection("api.openai.com")

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }

    conn.request("GET", "/v1/models", headers=headers)
    res = conn.getresponse()
    body = res.read().decode()

    print("\n=== /v1/models response ===")
    print("HTTP status:", res.status)

    try:
        parsed = json.loads(body)
        print(json.dumps(parsed, indent=2))
    except Exception:
        print(body)

    conn.close()

if __name__ == "__main__":
    diagnose_openai_key()
