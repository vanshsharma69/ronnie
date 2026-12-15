import base64
import json
import re
from pathlib import Path
import httpx
from app.providers.ai import Notice, secret

SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
BASE = "https://gmail.googleapis.com/gmail/v1/users/me/"
AUTH = "https://accounts.google.com/o/oauth2/auth"
TOKEN = "https://oauth2.googleapis.com/token"


def config(path):
    client = json.loads(Path(path).read_text(encoding="utf8"))["installed"]
    if (
        client["auth_uri"] != AUTH
        or client["token_uri"] != TOKEN
        or not client["client_id"].endswith(".apps.googleusercontent.com")
    ):
        raise Notice("Use the original Google desktop client JSON.")
    return client


def important(msg):
    return "IMPORTANT" in msg.get("labelIds", []) or bool(
        re.search(
            r"\b(interview|deadline|urgent|offer|meeting|payment due|action required)\b",
            msg.get("snippet", "") + " " + subject(msg),
            re.I,
        )
    )


def subject(msg):
    return next(
        (
            h["value"]
            for h in msg.get("payload", {}).get("headers", [])
            if h["name"].lower() == "subject"
        ),
        "(no subject)",
    )


def quiet(hour, start, end):
    return start <= hour < end if start <= end else hour >= start or hour < end


def parse_message(msg):
    def body(part):
        if part.get("filename") or part.get("body", {}).get("attachmentId"):
            return ""
        if part.get("mimeType") == "text/plain":
            data = part["body"].get("data", "")
            return base64.urlsafe_b64decode(data + "===").decode("utf8", "replace")[:8000]
        if part.get("mimeType", "").startswith("multipart/"):
            for child in part.get("parts", []):
                text = body(child)
                if text:
                    return text
        return ""

    payload = msg["payload"]
    sender = next((h["value"] for h in payload["headers"] if h["name"].lower() == "from"), "")
    return (
        sender
        + " · "
        + subject(msg)
        + "\n"
        + (body(payload) or "[Snippet only] " + msg.get("snippet", ""))
    )


class Gmail:
    def __init__(self):
        self.cursor = None
        self.seen = set()

    def connect(self, path, stop):
        from google_auth_oauthlib.flow import InstalledAppFlow

        cfg = config(path)
        flow = InstalledAppFlow.from_client_config(
            {"installed": cfg}, [SCOPE], autogenerate_code_verifier=True
        )
        creds = flow.run_local_server(
            host="127.0.0.1",
            port=0,
            timeout_seconds=100,
            prompt="consent",
            authorization_prompt_message=None,
        )
        if not creds.refresh_token or stop.is_set():
            raise Notice("No refresh token saved.")
        secret("Gmail", json.dumps([cfg["client_id"], creds.refresh_token]))
        self.cursor = None
        return "Gmail connected. Monitoring starts only if enabled."

    def disconnect(self):
        secret("Gmail", "")
        self.cursor = None
        self.seen.clear()
        return "Local Gmail access removed. Revoke the grant in your Google account to disconnect at Google."

    def reader(self, path, stop):
        saved = secret("Gmail")
        if not saved:
            raise Notice("Connect Gmail in Settings first.")
        cfg = config(path)
        client, refresh = json.loads(saved)
        if client != cfg["client_id"]:
            raise Notice("Reconnect Gmail using this client.")
        r = httpx.post(
            TOKEN,
            data=dict(
                client_id=client,
                client_secret=cfg["client_secret"],
                refresh_token=refresh,
                grant_type="refresh_token",
            ),
            timeout=12,
            trust_env=False,
        )
        r.raise_for_status()
        bearer = "Bearer " + r.json()["access_token"]

        def read(path, **params):
            if stop.is_set():
                raise PermissionError
            response = httpx.get(
                BASE + path,
                headers={"Authorization": bearer},
                params=params,
                timeout=12,
                trust_env=False,
            )
            response.raise_for_status()
            return response.json()

        return read

    def poll(self, path, stop):
        read = self.reader(path, stop)
        if self.cursor is None:
            self.cursor = read("profile")["historyId"]
            return ""
        ids = {}
        params = dict(
            startHistoryId=self.cursor, historyTypes="messageAdded", labelId="INBOX", maxResults=50
        )
        for _ in range(8):
            try:
                data = read("history", **params)
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    self.cursor = None
                    return "Gmail history expired. Check unread mail."
                raise
            for h in data.get("history", []):
                for item in h.get("messagesAdded", []):
                    ident = item["message"]["id"]
                    if ident not in self.seen:
                        ids[ident] = True
            if not data.get("nextPageToken"):
                break
            params["pageToken"] = data["nextPageToken"]
        else:
            raise Notice("Too many Gmail changes. Reconnect and check unread mail.")
        count = sum(
            important(read("messages/" + key, format="minimal", fields="labelIds"))
            for key in list(ids)[:10]
        )
        if stop.is_set():
            return ""
        self.cursor = data["historyId"]
        self.seen = set(list(ids)[:100]) | set(list(self.seen)[:100])
        return (
            f"{len(ids)} new inbox messages. {count} flagged important among the first ten."
            if ids
            else ""
        )

    def fetch(self, query, path, stop, limit):
        from app.privacy import protect

        protect(query)
        query = (
            "("
            + query
            + ") -{payment invoice refund transaction bank card otp upi receipt billing debit credit}"
        )
        read = self.reader(path, stop)
        messages = read("messages", q=query, maxResults=limit).get("messages", [])
        results = []
        for m in messages:
            msg = read("messages/" + m["id"], format="full")
            parsed = parse_message(msg)
            protect(parsed)
            results.append(parsed)
        return "\n\n".join(results)[:14000]
