"""YouTube Data + Analytics API. Credentials come only from GitHub Secrets (environment variables)."""
import os
from datetime import date, timedelta


def _creds():
    from google.oauth2.credentials import Credentials
    return Credentials(None, refresh_token=os.environ["SUKOON_REFRESH_TOKEN"], client_id=os.environ["SUKOON_CLIENT_ID"],
                       client_secret=os.environ["SUKOON_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")


def svc(api="youtube", ver="v3"):
    from googleapiclient.discovery import build
    return build(api, ver, credentials=_creds(), cache_discovery=False)


def upload(path, title, desc, tags, thumb, publish_at=None, playlist_title=None, state=None):
    from googleapiclient.http import MediaFileUpload
    yt = svc()
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False,
              "embeddable": True, "license": "youtube"}
    if publish_at:
        status.update(privacyStatus="private", publishAt=publish_at)
    body = {"snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "10", "defaultLanguage": "en"},
            "status": status}
    req = yt.videos().insert(part="snippet,status", body=body, notifySubscribers=True,
                             media_body=MediaFileUpload(path, mimetype="video/mp4", resumable=True, chunksize=64 << 20))
    resp = None
    while resp is None:
        prog, resp = req.next_chunk(num_retries=8)
        if prog:
            print(f"upload {prog.progress() * 100:.0f}%", flush=True)
    vid = resp["id"]
    for step in ("thumb", "playlist"):  # extras never fail the run
        try:
            if step == "thumb":
                yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb, mimetype="image/jpeg")).execute()
            elif playlist_title is not None and state is not None:
                pls = state.setdefault("playlists", {})
                if playlist_title not in pls:
                    pls[playlist_title] = yt.playlists().insert(part="snippet,status", body={
                        "snippet": {"title": playlist_title[:150], "description": "Sukoonlune • original calm music"},
                        "status": {"privacyStatus": "public"}}).execute()["id"]
                yt.playlistItems().insert(part="snippet", body={"snippet": {
                    "playlistId": pls[playlist_title], "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
        except Exception as e:  # noqa: BLE001
            print(f"{step} skipped: {str(e)[:200]}")
    return vid, resp.get("status", {}).get("privacyStatus")


def status(ids):
    """{id: status dict} for our recent videos; a missing id means YouTube removed it."""
    out = {}
    for i in range(0, len(ids), 50):
        r = svc().videos().list(part="status", id=",".join(ids[i:i + 50])).execute()
        out.update({v["id"]: v["status"] for v in r.get("items", [])})
    return out


def analytics(days=90):
    """[(video_id, views, minutes watched, avg view seconds)] for the last `days` days."""
    r = svc("youtubeAnalytics", "v2").reports().query(
        ids="channel==MINE", startDate=str(date.today() - timedelta(days=days)), endDate=str(date.today()),
        metrics="views,estimatedMinutesWatched,averageViewDuration", dimensions="video", sort="-views",
        maxResults=200).execute()
    return [tuple(row) for row in r.get("rows", [])]
