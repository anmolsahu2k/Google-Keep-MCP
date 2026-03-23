"""Get a Google Master Token for use with keep-mcp.

Google no longer allows programmatic login with passwords/app passwords.
Instead, you must extract an OAuth token from a browser session and exchange
it for a master token.

Usage:
  uv run python scripts/get_token.py
"""

import hashlib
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
    print("STEP 1: Get an OAuth token from your browser")
    print("-" * 40)
    print()
    print("  1. Open Chrome and go to:")
    print("     https://accounts.google.com/EmbeddedSetup")
    print()
    print('  2. Sign in with your Google account, click "I agree".')
    print("     (The page may show a loading screen forever — that's OK)")
    print()
    print("  3. Open DevTools: Cmd+Option+I (Mac) or F12 (Windows/Linux)")
    print()
    print("  4. Go to: Application tab > Cookies > accounts.google.com")
    print()
    print('  5. Find the cookie named "oauth_token" and copy its value.')
    print('     It starts with "oauth2_4/..."')
    print()
    print("  ⚠ Act fast — this token is single-use and short-lived!")
    print()

    email = input("Google email: ").strip()
    if not email:
        print("Error: email is required.")
        sys.exit(1)

    oauth_token = input("OAuth token (from cookie): ").strip()
    if not oauth_token:
        print("Error: OAuth token is required.")
        sys.exit(1)

    android_id = hashlib.md5(email.encode()).hexdigest()[:16]

    print()
    print("STEP 2: Exchanging token...")
    print("-" * 40)

    try:
        master_response = gpsoauth.exchange_token(email, oauth_token, android_id)
    except Exception as e:
        print(f"Error during token exchange: {e}")
        sys.exit(1)

    master_token = master_response.get("Token")
    if not master_token:
        error = master_response.get("Error", "Unknown error")
        print(f"Token exchange failed: {error}")
        print()
        if "BadAuthentication" in str(error):
            print("The OAuth token may have expired or already been used.")
            print("Go back to Step 1 and get a fresh oauth_token cookie.")
        else:
            print(f"Full response: {master_response}")
        sys.exit(1)

    print()
    print("SUCCESS!")
    print("=" * 40)
    print()
    print(f"  GOOGLE_EMAIL={email}")
    print(f"  GOOGLE_MASTER_TOKEN={master_token}")
    print()
    print("Add to your Claude Desktop config (claude_desktop_config.json):")
    print()
    print("{")
    print('  "mcpServers": {')
    print('    "google-keep": {')
    print('      "command": "uv",')
    print(
        '      "args": ["--directory", '
        '"/Users/anmolsahu2k/Stuff/Create/Google Keep MCP", "run", "keep-mcp"],'
    )
    print('      "env": {')
    print(f'        "GOOGLE_EMAIL": "{email}",')
    print(f'        "GOOGLE_MASTER_TOKEN": "{master_token}"')
    print("      }")
    print("    }")
    print("  }")
    print("}")
    print()
    print("This master token does NOT expire. Keep it secret.")


if __name__ == "__main__":
    main()
