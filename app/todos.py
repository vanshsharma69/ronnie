"""Local wall-clock tasks. Each transaction owns its connection, including voice workers."""

import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta

from app.providers.ai import Notice
from app.privacy import protect


class Todos:
    def __init__(self, folder):
        self.path = folder / "todos.sqlite3"
        with self.db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS todos(
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, note TEXT, due TEXT,
                done INTEGER DEFAULT 0, fired INTEGER DEFAULT 0)""")

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def rows(self):
        with self.db() as db:
            return db.execute(
                "SELECT * FROM todos ORDER BY done, due IS NULL, due, id DESC"
            ).fetchall()

    def save(self, title, note="", due=None, key=None):
        title, note = title.strip(), note.strip()
        if not title:
            raise Notice("Enter a task name.")
        protect(title, note)
        values = title, note, due.isoformat(timespec="seconds") if due else None
        with self.db() as db:
            if key is None:
                db.execute("INSERT INTO todos(title,note,due) VALUES(?,?,?)", values)
            else:
                db.execute(
                    "UPDATE todos SET title=?, note=?, due=?, fired=CASE WHEN due IS ? THEN fired ELSE 0 END WHERE id=?",
                    (*values, values[2], key),
                )

    def toggle(self, key):
        with self.db() as db:
            db.execute("UPDATE todos SET done=1-done WHERE id=?", (key,))

    def delete(self, key):
        with self.db() as db:
            db.execute("DELETE FROM todos WHERE id=?", (key,))

    def cancel_reminders(self):
        with self.db() as db:
            return db.execute(
                "UPDATE todos SET due=NULL WHERE done=0 AND fired=0 AND due IS NOT NULL"
            ).rowcount

    def due(self, now):
        with self.db() as db:
            return db.execute(
                """UPDATE todos SET fired=1 WHERE id=(
                SELECT id FROM todos WHERE done=0 AND fired=0 AND due<=? ORDER BY due,id LIMIT 1
                ) RETURNING title,note""",
                (now.isoformat(timespec="seconds"),),
            ).fetchone()


MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DAY = rf"(?:today|tomorrow|\d{{4}}-\d\d?-\d\d?|(?:\d\d? {MONTH}|{MONTH} \d\d?)(?: \d{{4}})?)"
TIME = (
    r"(?<!\S)(?:(?:on )?("
    + DAY
    + r")\s+)?(?:at\s+)?(\d{1,2})(?::(\d\d))?(?:\s*([ap])\.?\s*m\.?)?(?:\s+(?:on )?("
    + DAY
    + r"))?(?=\s|$)"
)
WORDS = dict(
    zip(
        "एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह पंद्रह बीस तीस".split(),
        "1 2 3 4 5 6 7 8 9 10 11 12 15 20 30".split(),
    )
)


def parse(text, now):
    from app.tasks import duration, NUM, UNIT, number_word

    body, *notes = re.split(
        r"\s+(?:(?:with (?:a )?)?note|नोट)[:\s]+", text.strip(" .,।!?"), 1, flags=re.I
    )
    body = body.strip(" ,")
    hindi = re.search(r"(?:याद दिला(?:ना|ओ| देना)|yaad dilana|yaad dilao)$", body, re.I)
    if hindi:
        body = re.sub(r"^(?:मुझे|मुछे|मुजे|mujhe) ", "", body[: hindi.start()].strip(), flags=re.I)
        body = re.sub(
            r"(\S+)(?=\s+(?:मिनट|मिनेद|घंटे|घंटा|सेकंड|बजे|baje|minute|minutes|ghante))",
            lambda m: WORDS.get(m[1], m[1]),
            body,
        )
        for word, eng in {
            "कल": "tomorrow",
            "आज": "today",
            "मिनट": "minutes",
            "मिनेद": "minutes",
            "घंटे": "hours",
            "घंटा": "hour",
            "सेकंड": "seconds",
            "kal": "tomorrow",
            "aaj": "today",
        }.items():
            body = re.sub(r"(?<!\S)" + word + r"(?=\s|$)", eng, body, flags=re.I)
        body = re.sub(
            r"(\d+)\s*(minutes|hours?|seconds|minute|ghante) (?:के |ke )?(?:बाद|बात|baad)",
            r"in \1 \2",
            body,
            flags=re.I,
        )
        body = re.sub(
            r"(?:(सुबह|शाम|रात|दोपहर|subah|shaam|raat) )?(\d+(?::\d+)?) (?:बजे|baje)",
            lambda m: "at " + m[2] + (" am" if m[1] in ("सुबह", "subah") else " pm" if m[1] else ""),
            body,
        )
    else:
        body = re.sub(
            r"^(?:remind me|(?:add|create|make|set) (?:a )?(?:task|to-?do|reminder))[: ,]+",
            "",
            body,
            flags=re.I,
        )
    body = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r"\1", body, flags=re.I).replace(", ", " ")
    body = re.sub(
        r"\b(at|in|after) (one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b",
        lambda m: m[1] + " " + str(number_word(m[2].lower())),
        body,
        flags=re.I,
    )
    due = None
    rel = re.search(
        r"(?:^|\s)(?:in|after) ((?:(?:"
        + NUM
        + r"\s*"
        + UNIT
        + r"|half an hour)(?:\s+and\s+|\s+|$))+)",
        body,
        re.I,
    )
    if rel:
        seconds = duration(rel[1])
        if not seconds or seconds > 315360000:
            raise Notice("Choose a reminder between one second and ten years.")
        due = now + timedelta(seconds=seconds)
        body = body[: rel.start()] + " " + body[rel.end() :]
    else:
        m = next(
            (
                x
                for x in re.finditer(TIME, body, re.I)
                if x[1] or x[3] or x[4] or x[5] or x[0].lower().startswith("at ")
            ),
            None,
        )
        if m:
            day = (m[1] or m[5] or "").lower()
            try:
                date = now + timedelta(days=int(day == "tomorrow"))
                if day and day not in ("today", "tomorrow"):
                    if "-" in day:
                        date = datetime.strptime(day, "%Y-%m-%d")
                    else:
                        fmt = "%B %d" if day[0].isalpha() else "%d %B"
                        explicit = len(day.split()) == 3
                        date = datetime.strptime(
                            day if explicit else f"{day} {now.year}", fmt + " %Y"
                        )
                        if not explicit and date.date() < now.date():
                            date = date.replace(year=now.year + 1)
                hour = int(m[2])
                if m[4]:
                    if not 1 <= hour <= 12:
                        raise ValueError
                    hour = hour % 12 + 12 * (m[4].lower() == "p")
                due = date.replace(hour=hour, minute=int(m[3] or 0), second=0, microsecond=0)
                if not day and due <= now:
                    due += timedelta(days=1)
                if due <= now:
                    raise ValueError
            except ValueError:
                raise Notice("Choose a valid future date and time.") from None
            body = body[: m.start()] + " " + body[m.end() :]
    title = re.sub(
        r"^(?:(?:to|about|that|for) )+", "", " ".join(body.split()).strip(" ,"), flags=re.I
    )
    title = re.sub(r" (?:को|का|की|के लिए|for|on)$", "", title)
    if (
        not title
        or re.search(r"(?<!\S)" + DAY + r"(?!\S)", title, re.I)
        or (not due and re.search(r"\b(?:at|in|after|बजे|बाद) \d", title))
    ):
        raise Notice("Try “remind me tomorrow at 6 pm to call Mom” or use To-dos.")
    return title, notes[0] if notes else "", due


def command(text, ctx):
    store = ctx.cfg.get("todos")
    if not store:
        return
    text = text.strip(" .!?।")
    if re.fullmatch(
        r"(?:open|show)(?: my)? (?:tasks|to-?dos|to-?do list)|मेरे काम दिखाओ", text, re.I
    ):

        def show():
            ctx.remote("todos")
            return "Opening To-dos."

        return show
    if re.fullmatch(r"(?:cancel|delete)(?: all)? reminders[.!]?", text, re.I):

        def cancel():
            from app.tasks import SCHEDULER

            count = store.cancel_reminders() + SCHEDULER.cancel("Reminder:")
            return f"Cancelled {count} reminders. Tasks kept in To-dos."

        return cancel
    if re.fullmatch("remind me to take breaks", text, re.I):
        return
    if re.match(
        r"^(?:remind me|(?:add|create|make|set) (?:a )?(?:task|to-?do|reminder))[: ,]", text, re.I
    ) or re.search(
        r"(?:याद दिला(?:ना|ओ| देना)|yaad dilana|yaad dilao)(?:\s+नोट[: ].*)?[.।!?]*$", text, re.I
    ):

        def create():
            title, note, due = parse(text, datetime.now())
            if ctx.stop.is_set() or ctx.gate.paused:
                raise PermissionError
            store.save(title, note, due)
            when = (
                due.strftime("%d %b %Y, %I:%M:%S %p")
                if due
                else "No reminder set. Choose a time in To-dos."
            )
            if re.search(r"[\u0900-\u097f]", text):
                return f"काम जोड़ दिया। {title} · " + (
                    when if due else "समय तय करने के लिए To-dos खोलें।"
                )
            return f"Added {title} · {when}"

        return create
