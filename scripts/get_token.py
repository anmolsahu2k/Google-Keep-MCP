"""Get a Google Master Token for use with keep-mcp.

Prerequisites:
  1. Enable 2-Step Verification on your Google account
  2. Create an App Password at https://myaccount.google.com/apppasswords
     - Select "Other (Custom name)" and name it "keep-mcp"
     - Copy the 16-character password

Usage:
  uv run python scripts/get_token.py
"""

import getpass
import sys

try:
    import gpsoauth
except ImportError:
    print("Error: gpsoauth not installed. Run: uv pip install gpsoauth")
    sys.exit(1)


def main():
    print("Google Keep MCP — Master Token Setup")
    print("=" * 40)
    print()
    print("You need a Google App Password (not your regular password).")
    print("Create one at: https://myaccount.google.com/apppasswords")
    print()

    email = input("Google email: ").strip()
    if not email:
        print("Error: email is required.")
        sys.exit(1)

    password = getpass.getpass("App password (16 chars, no spaces): ").strip()
    if not password:
        print("Error: password is required.")
        sys.exit(1)

    android_id = "0000000000000000"

    print()
    print("Authenticating...")

    try:
        master_response = gpsoauth.perform_master_login(email, password, android_id)
    except Exception as e:
        print(f"Error during login: {e}")
        sys.exit(1)

    master_token = master_response.get("Token")
    if not master_token:
        error = master_response.get("Error", "Unknown error")
        print(f"Authentication failed: {error}")
        if "BadAuthentication" in str(error):
            print("  - Make sure you're using an App Password, not your regular password")
            print("  - Make sure 2-Step Verification is enabled")
        sys.exit(1)

    print()
    print("Success! Here are your credentials:")
    print()
    print(f"  GOOGLE_EMAIL={email}")
    print(f"  GOOGLE_MASTER_TOKEN={master_token}")
    print()
    print("Add these to your Claude Desktop config:")
    print()
    print('  "env": {')
    print(f'    "GOOGLE_EMAIL": "{email}",')
    print(f'    "GOOGLE_MASTER_TOKEN": "{master_token}"')
    print("  }")
    print()
    print("Keep this token secret — it grants full access to your Google account.")


if __name__ == "__main__":
    main()
