import os
import webbrowser
from pathlib import Path
from kiteconnect import KiteConnect
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ["KITE_API_KEY"]
API_SECRET = os.environ["KITE_API_SECRET"]

kite = KiteConnect(api_key=API_KEY)

print("Opening Zerodha login in your browser...")
webbrowser.open(kite.login_url())

print("\nAfter logging in, Zerodha will redirect you to a URL like:")
print("  http://127.0.0.1:5000/redirect?request_token=XXXXXX&action=login&status=success")
print("\nThe page will fail to load — that's fine. Copy the request_token from the URL.\n")

request_token = input("Paste request_token here: ").strip()

data = kite.generate_session(request_token, api_secret=API_SECRET)
access_token = data["access_token"]

env_path = Path(".env")
lines = env_path.read_text().splitlines()
new_lines = []
for line in lines:
    if line.startswith("KITE_ACCESS_TOKEN="):
        new_lines.append(f"KITE_ACCESS_TOKEN={access_token}")
    else:
        new_lines.append(line)
env_path.write_text("\n".join(new_lines) + "\n")

print(f"\nAccess token saved to .env")
print(f"Valid until 6 AM IST tomorrow")
