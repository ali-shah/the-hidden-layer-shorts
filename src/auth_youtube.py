"""
One-time interactive OAuth2 helper to obtain your YOUTUBE_REFRESH_TOKEN.
Run locally on your computer after downloading client_secret.json from Google Cloud Console:

    python3 src/auth_youtube.py --client-secrets client_secret.json

Then paste the printed YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN
into your GitHub repository Secrets (or local .env file).
"""

import argparse
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate YouTube OAuth2 refresh token")
    parser.add_argument(
        "--client-secrets",
        required=True,
        help="Path to OAuth client_secret.json downloaded from Google Cloud Console",
    )
    args = parser.parse_args()

    flow = InstalledAppFlow.from_client_secrets_file(args.client_secrets, SCOPES)
    creds = flow.run_local_server(port=8080, access_type="offline", prompt="consent")

    print("\n=== COPY THESE INTO GITHUB ACTIONS SECRETS (or .env) ===")
    print(f"YOUTUBE_CLIENT_ID={creds.client_id}")
    print(f"YOUTUBE_CLIENT_SECRET={creds.client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN={creds.refresh_token}")
    print("========================================================\n")


if __name__ == "__main__":
    main()
