"""Explicitly authorized blank Brave and WhatsApp launch probe. No titles or contents."""

from app.agent import run
import threading


class LaunchOnly:
    def check(self, cat, detail, stop):
        if cat != "Launch app" or detail not in (
            "Open installed WhatsApp Desktop?",
            "Open a blank Brave window?",
        ):
            raise PermissionError(detail)


if __name__ == "__main__":
    import sys

    for command in (
        ["Open WhatsApp"]
        if "--whatsapp" in sys.argv
        else ["Ronin, please open Brave browser", "Open WhatsApp"]
    ):
        print(run(command, {}, [], threading.Event(), LaunchOnly(), None, None))
