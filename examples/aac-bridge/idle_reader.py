"""Read one final segment into an ordinary IDLE editor, without saving a document."""

import json
import re
import sys
import tkinter as tk
from idlelib.filelist import FileList
from urllib.request import ProxyHandler, build_opener


def main(url):
    if not re.fullmatch(r"http://127\.0\.0\.1:\d+/text", url):
        raise ValueError("expected the local AAC bridge")
    root = tk.Tk()
    root.withdraw()
    editor = FileList(root).new()
    editor.top.title("Waiting for a decision - IDLE")
    client = build_opener(ProxyHandler({}))

    def read():
        try:
            with client.open(url, timeout=1) as response:
                segment = json.load(response)
        except OSError:
            editor.top.title("AAC bridge unavailable - IDLE")
            return
        if not segment["seq"]:
            # An offer or abstention leaves the document empty.
            root.after(500, read)
            return
        editor.text.insert("end-1c", segment["shown"])
        editor.undo.reset_undo()
        editor.top.title("Committed text - IDLE")

    root.after_idle(read)
    root.mainloop()


if __name__ == "__main__":
    main(sys.argv[1])
