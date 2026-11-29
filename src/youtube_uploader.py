"""
Direct YouTube Data API v3 uploader for automated hands-free publishing.
Uses OAuth2 refresh token so it runs cleanly in GitHub Actions or cron jobs.
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


def _get_youtube_service():
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        raise RuntimeError(
            "Missing YouTube OAuth credentials. Set YOUTUBE_CLIENT_ID, "
            "YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN (run src/auth_youtube.py once)."
        )

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def upload_short(
    video_path: Path,
    topic: Dict[str, Any],
    thumbnail_path: Optional[Path] = None,
    privacy_status: str = "public",
    publish_at_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Upload a vertical <60s MP4 to YouTube as a Short with full SEO metadata.
    If publish_at_iso (RFC3339 UTC) is provided, schedules the Short automatically.
    """
    youtube = _get_youtube_service()
    seo = topic.get("seo", {})

    title = topic["title"].strip()
    if len(title) > 95:
        title = title[:92].rstrip() + "..."
    if "#shorts" not in title.lower():
        # Keep title clean; #shorts in description is sufficient and looks cleaner
        pass

    status_block: Dict[str, Any] = {
        "privacyStatus": "private" if publish_at_iso else privacy_status,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at_iso:
        status_block["publishAt"] = publish_at_iso

    body = {
        "snippet": {
            "title": title,
            "description": seo.get("description", ""),
            "tags": seo.get("tags", []),
            "categoryId": str(seo.get("category_id", "28")),
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": status_block,
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]

    # Optional custom thumbnail (requires verified YouTube channel)
    if thumbnail_path and thumbnail_path.exists():
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
            ).execute()
        except Exception as exc:
            print(f"[warn] Custom thumbnail skipped (verify channel in YouTube Studio): {exc}")

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/shorts/{video_id}",
        "title": title,
        "privacy": status_block["privacyStatus"],
        "publish_at": publish_at_iso,
    }
