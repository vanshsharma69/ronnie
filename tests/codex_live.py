"""Opt-in subscription probe. Sends a synthetic image and a test question only."""

import asyncio
import threading
import base64
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtCore import QBuffer, QIODevice
from app.providers.codex import reply


async def main():
    img = QImage(400, 220, QImage.Format_RGB32)
    img.fill(QColor("white"))
    with QPainter(img) as p:
        p.fillRect(30, 55, 130, 100, QColor("blue"))
        p.fillRect(240, 55, 130, 100, QColor("orange"))
    b = QBuffer()
    b.open(QIODevice.WriteOnly)
    img.save(b, "PNG")
    chunks = []
    result = await reply(
        "Which color is on the left and which is on the right? Answer in English with the two colors only, left first.",
        {"style": ""},
        [],
        threading.Event(),
        chunks.append,
        base64.b64encode(bytes(b.data())).decode(),
    )
    print("Stream updates", len(chunks), "Result", result[:90])
    assert 0 <= result.lower().find("blue") < result.lower().find("orange")


if __name__ == "__main__":
    asyncio.run(main())
