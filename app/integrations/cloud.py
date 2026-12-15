import datetime as dt
import json
import re
import uuid
import math
import httpx
from app.providers.ai import Notice


def rank(query, rows, embedding=None):
    words = set(re.findall(r"\w+", query.casefold()))

    def score(row):
        text = row["payload"]["text"].casefold()
        lexical = len(words.intersection(re.findall(r"\w+", text))) / max(1, len(words))
        vectors = row.get("memory_embeddings")
        if embedding and vectors:
            vector = json.loads(
                vectors[0]["embedding"] if isinstance(vectors, list) else vectors["embedding"]
            )

            def dot(a, b):
                return sum(x * y for x, y in zip(a, b))

            return 0.25 * lexical + 0.75 * dot(vector, embedding) / max(
                1e-8, math.sqrt(dot(vector, vector) * dot(embedding, embedding))
            )
        return 0.25 * lexical if embedding else lexical

    return sorted(((score(r), r) for r in rows), key=lambda v: v[0], reverse=True)


def embed(text):
    r = httpx.post(
        "http://127.0.0.1:11434/api/embed",
        json={"model": "nomic-embed-text", "input": text},
        timeout=15,
        trust_env=False,
    )
    r.raise_for_status()
    v = r.json()["embeddings"][0]
    if len(v) != 768:
        raise Notice("Expected 768 embedding dimensions.")
    return v


def refresh_embedding(cloud, ident, vector, expiry, stop):
    try:
        if stop.is_set():
            return
        cloud.call("DELETE", "memory_embeddings", memory_id="eq." + ident)
        if vector and not stop.is_set():
            cloud.call(
                "POST",
                "memory_embeddings",
                dict(memory_id=ident, embedding=vector, expires_at=expiry),
            )
    except Notice:
        raise Notice("Memory saved, but the optional search index needs a refresh.") from None


class Cloud:
    def __init__(self):
        self.client = None
        self.until = 0

    def connected(self):
        return self.client is not None and self.until > dt.datetime.now().timestamp() + 10

    def close(self):
        self.until = 0
        if self.client:
            self.client.close()
            self.client = None

    def login(self, url, key, email, password, stop):
        self.close()
        if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", url) or not key.startswith(
            "sb_publishable_"
        ):
            raise Notice("Use a hosted project URL and sb_publishable_ key.")
        with httpx.Client(timeout=15, trust_env=False) as c:
            r = c.post(
                url + "/auth/v1/token?grant_type=password",
                headers={"apikey": key},
                json=dict(email=email, password=password),
            )
            if not r.is_success:
                raise Notice(
                    "Supabase sign-in failed. Check your project, key and confirmed account."
                )
            data = r.json()
        if stop.is_set():
            return
        self.client = httpx.Client(
            base_url=url + "/rest/v1/",
            headers={"apikey": key, "Authorization": "Bearer " + data["access_token"]},
            timeout=15,
            trust_env=False,
        )
        self.until = data["expires_at"]
        self.url = url
        try:
            self.call("POST", "rpc/expire_ronnie", {})
        except Exception:
            self.close()
            raise
        return "Supabase connected for this session."

    def call(self, method, path, body=None, **params):
        if not self.connected():
            raise Notice("Sign in to Supabase in Settings → Memory.")
        client = self.client
        try:
            r = client.request(
                method,
                path,
                json=body,
                params=params,
                headers={
                    "Prefer": "return=representation"
                    + (",resolution=merge-duplicates" if "on_conflict" in params else "")
                },
                timeout=5 if method == "GET" and path == "memories" else 15,
            )
        except (httpx.HTTPError, RuntimeError):
            raise Notice("Supabase unavailable. Changes unconfirmed. Refresh and retry.") from None
        if client is not self.client:
            raise PermissionError
        if r.status_code == 401:
            self.close()
            raise Notice("Session expired. Sign in again under Settings → Memory.")
        if r.status_code == 409:
            raise Notice("Conflicting memory. Refresh before editing.")
        if not r.is_success:
            raise Notice(f"Supabase returned {r.status_code}. Check permissions and migrations.")
        return r.json() if r.content else None

    def execute(self, op, arg, cfg, stop, gate, history):
        from app.privacy import protect

        from app.memory import Store, unsafe

        if op in ("edit", "remember", "forget", "recall"):
            return Store(cfg, gate, stop).command(op, arg, history)
        if op == "save chat" and any(unsafe(x["content"]) for x in history):
            raise Notice("Leave sensitive details out of saved chats.")
        protect(arg, cfg.get("style", ""), *(x["content"] for x in history))
        if not cfg["memory"] or not self.connected():
            raise Notice("Enable memory and sign in under Settings → Memory.")
        now = dt.datetime.now(dt.UTC)
        expiry = (now + dt.timedelta(days=cfg["days"])).isoformat()
        detail = arg
        if op == "save chat":
            detail = json.dumps(history, ensure_ascii=False, indent=2)
        if op == "sync settings":
            detail = json.dumps(
                {k: cfg[k] for k in ("style", "speed", "language")}, ensure_ascii=False
            )
        gate.check(
            "Memory", op + " · " + cfg["url"] + " · " + str(cfg["days"]) + " days\n" + detail, stop
        )
        if op == "sync settings":
            self.call(
                "POST",
                "companion_settings",
                dict(payload=json.loads(detail), expires_at=expiry),
                on_conflict="user_id",
            )
            return "Saved style, speech rate and language."
        if op == "save chat":
            if not history:
                raise Notice("No recent model conversation.")
            cid = self.call("POST", "conversations", dict(expires_at=expiry))[0]["id"]
            if not stop.is_set():
                self.call(
                    "POST",
                    "messages",
                    [dict(conversation_id=cid, payload=m, expires_at=expiry) for m in history],
                )
            return "Saved the reviewed turns."
        rows = []
        while not stop.is_set():
            page = self.call(
                "GET",
                "memories",
                select="id,payload",
                expires_at="gt." + now.isoformat(),
                order="created_at.desc,id",
                offset=len(rows),
                limit=100,
            )
            rows.extend(r for r in page if not unsafe(r["payload"]["text"]))
            if len(page) == 100 and any(unsafe(r["payload"]["text"]) for r in page):
                raise Notice("Private entries excluded. Review the account in Supabase.")
            if len(page) < 100:
                break
        if stop.is_set():
            raise PermissionError
        if op == "export memory":
            path = cfg["folder"] / ("memories-" + str(uuid.uuid4()) + ".json")
            path.write_text(
                json.dumps(
                    [{"id": r["id"], **r["payload"]} for r in rows], ensure_ascii=False, indent=2
                ),
                encoding="utf8",
            )
            return "Exported plaintext to " + str(path)
