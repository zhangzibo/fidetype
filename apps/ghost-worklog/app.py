"""Launch the private work log, or forward command-line arguments without Tk."""

from pathlib import Path
import sys

_here = Path(__file__).resolve().parent
# Use the code shipped with this checkout, including under isolated Python.
sys.path[:0] = [str(_here), str(_here.parents[1] / "src")]
import worklog

replay_folder = None
smoke_test = sys.argv[1:] == ["--smoke-test"]
if __name__ == "__main__" and len(sys.argv) > 1 and not smoke_test:
    try:
        replay_folder = worklog.cli()
    except Exception:
        raise SystemExit("Could not open or read the work log. Check access and signal choices.") from None
    if replay_folder is None:
        raise SystemExit()

import tkinter as tk
from tkinter import font, ttk


QUESTION = "What did I find important yesterday?"
SIGNALS = {
    "synthetic": "Synthetic · demo and stub",
    "ai": "AI actions",
    "behaviour": "Screen changes",
    "gaze": "Gaze",
    "face": "Face and blink",
}
INK, MUTED, TEAL, RED = "#172a3d", "#4d6173", "#00685e", "#a12d39"
PAPER, WHITE, LINE = "#eff4f6", "#ffffff", "#cedbe0"


class App:
    def __init__(self, root, replay_folder=None, *, demo_folder=None):
        self.root = root
        self.replay_folder = replay_folder
        self.demo_folder = demo_folder
        self.replay = replay_folder is not None
        self.log = self.listener = self.timer = None
        self.choices = {"eeg": "EEG replay"} if self.replay else SIGNALS
        self.signals = {key: tk.BooleanVar(root, False) for key in self.choices}
        self.query = tk.StringVar(root)
        title = "EEG replay" if self.replay else "Work log"
        root.title(f"{title} · Fidetype")
        root.configure(bg=PAPER)
        root.geometry("1040x740")
        root.minsize(880, 630)
        root.protocol("WM_DELETE_WINDOW", self.close)

        family = font.nametofont("TkDefaultFont").actual("family")
        self.body = (family, 11)
        self.small = (family, 10)
        self.bold = (family, 11, "bold")
        self.heading = (family, 16, "bold")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TButton", font=self.bold, padding=(12, 7), background=WHITE,
                        foreground=INK, bordercolor=LINE, focuscolor=TEAL)
        style.map("TButton", background=[("active", "#e3eeef")], foreground=[("disabled", MUTED)])
        style.configure("Primary.TButton", background=TEAL, foreground=WHITE, focuscolor=WHITE)
        style.map("Primary.TButton", background=[("disabled", LINE), ("active", "#00534c")])
        style.configure("Delete.TButton", foreground=RED)
        style.configure("TCheckbutton", background=WHITE, foreground=INK, font=self.body, padding=4)
        style.map("TCheckbutton", background=[("active", "#e3eeef")])
        style.configure("TEntry", padding=8, foreground=INK, bordercolor=LINE)
        style.map("TEntry", bordercolor=[("focus", TEAL)])

        header = tk.Frame(root, bg=INK, padx=24, pady=14)
        header.pack(fill="x")
        mark = tk.Canvas(header, width=36, height=30, bg=INK, highlightthickness=0)
        mark.pack(side="left")
        for x, h in enumerate((4, 9, 14, 7, 4)):
            center = 4 + 7 * x
            mark.create_line(center, 15 - h, center, 15 + h, fill="#6ae0c4", width=4, capstyle="round")
        self.label(header, "Fidetype", self.bold, "#93efd9").pack(side="left", padx=12)
        self.label(header, title, self.heading, WHITE).pack(side="left")
        self.badge = self.label(header, "", self.bold, "#93efd9")
        self.badge.pack(side="right")

        footer = tk.Frame(root, bg=PAPER, padx=20, pady=9)
        footer.pack(side="bottom", fill="x")
        self.label(footer, worklog.NOTICE, self.small, MUTED).pack(side="left")
        self.label(footer, "Ctrl+F   Search      Ctrl+L   Lock", self.small, MUTED).pack(side="right")
        self.sidebar()
        self.review()
        root.bind("<Control-f>", self.focus_query)
        root.bind("<Control-l>", lambda _: self.lock())
        root.report_callback_exception = lambda *_: self.message("Action failed. Lock and try again.", True)
        self.reset()

    def label(self, parent, text, face, color=INK):
        return tk.Label(parent, text=text, anchor="w", justify="left", font=face,
                        foreground=color, background=parent["bg"], padx=0, pady=0)

    def sidebar(self):
        side = tk.Frame(self.root, bg=WHITE, padx=22, pady=18)
        side.pack(side="left", fill="y")
        self.label(side, "Read-only archive" if self.replay else "Private log", self.heading).pack(anchor="w")
        self.label(side, "Encrypted on this device", self.small, MUTED).pack(anchor="w", pady=(3, 0))
        self.label(side, "Passphrase · 12+ characters", self.small, MUTED).pack(anchor="w", pady=(12, 4))
        self.password = ttk.Entry(side, width=26, font=self.body, show="●", exportselection=False)
        self.password.pack(fill="x")
        self.password.bind("<Return>", lambda _: self.unlock())
        self.label(side, "Allow for this session", self.bold).pack(anchor="w", pady=(16, 4))
        self.checks = []
        for key, title in self.choices.items():
            check = ttk.Checkbutton(side, text=title, variable=self.signals[key])
            check.pack(fill="x")
            self.checks.append(check)
        self.access = ttk.Button(side, style="Primary.TButton",
                                 command=lambda: self.unlock() if self.log is None else self.lock())
        self.access.pack(fill="x", pady=(12, 0))
        if self.replay:
            return
        self.delete = ttk.Button(side, text="Delete all", style="Delete.TButton", command=self.delete_all)
        self.delete.pack(side="bottom", fill="x")
        self.label(side, "Deletes the whole log immediately.", self.small, MUTED).pack(side="bottom", pady=6)

    def recording_tools(self, pane):
        self.label(pane, "Try yesterday, today, YYYY-MM-DD or all. Add words to filter.",
                   self.small, MUTED).pack(anchor="w")
        tools = tk.Frame(pane, bg=PAPER)
        tools.pack(fill="x", pady=(16, 6))
        self.demo = ttk.Button(tools, text="Load demo day", command=self.load_demo)
        self.demo.pack(side="left")
        self.listen = ttk.Button(tools, command=self.toggle_listener)
        self.listen.pack(side="left", padx=10)
        self.label(pane, "Live events always abstain. Search “all” to include them.",
                   self.small, MUTED).pack(anchor="w")

    def review(self):
        pane = tk.Frame(self.root, bg=PAPER, padx=24, pady=18)
        pane.pack(fill="both", expand=True)
        self.label(pane, "Find trials" if self.replay else "Find moments", self.heading).pack(anchor="w")
        bar = tk.Frame(pane, bg=PAPER)
        bar.pack(fill="x", pady=(10, 6))
        self.search_box = ttk.Entry(bar, textvariable=self.query, font=self.body, exportselection=False)
        self.search_box.pack(side="left", fill="x", expand=True)
        self.search_box.bind("<Return>", lambda _: self.search())
        self.find = ttk.Button(bar, text="Search", style="Primary.TButton", command=self.search)
        self.find.pack(side="right", padx=(10, 0))
        if self.replay:
            self.label(pane, "Search all, error (internal benchmark) or surprise (CC BY 4.0).",
                       self.small, MUTED).pack(anchor="w")
        else:
            self.recording_tools(pane)
        self.status = self.label(pane, "", self.small, TEAL)
        self.status.pack(side="bottom", fill="x", pady=(10, 0))
        self.status.bind("<Configure>", lambda e: self.status.configure(wraplength=max(1, e.width)))

        card = tk.Frame(pane, bg=WHITE, highlightthickness=1, highlightbackground=LINE)
        card.pack(fill="both", expand=True, pady=(14, 0))
        scroll = ttk.Scrollbar(card)
        scroll.pack(side="right", fill="y")
        self.results = tk.Text(card, width=1, height=1, font=self.body, bg=WHITE, fg=INK, relief="flat",
                               wrap="word", padx=18, pady=10, takefocus=True, exportselection=False,
                               highlightcolor=TEAL, highlightbackground=WHITE, yscrollcommand=scroll.set)
        self.results.pack(fill="both", expand=True)
        scroll.configure(command=self.results.yview)
        # Keep Tab traversal in the read-only results pane.
        self.results.bind("<Tab>", lambda e: e.widget.tk_focusNext().focus_set() or "break")
        self.results.bind("<Shift-Tab>", lambda e: e.widget.tk_focusPrev().focus_set() or "break")
        self.results.tag_configure("title", font=self.bold, spacing1=10, spacing3=3)
        self.results.tag_configure("detail", font=self.small, foreground=MUTED, spacing3=3)
        self.results.tag_configure("demo", font=self.small, foreground=TEAL, spacing3=8)
        self.results.tag_configure("live", font=self.small, foreground="#884706", spacing3=8)

    def message(self, text, error=False):
        self.status.configure(text=text, fg=RED if error else TEAL)

    def show(self, rows=(), empty=""):
        area = self.results
        area.configure(state="normal")
        area.delete("1.0", "end")
        if self.log is None and self.replay:
            area.insert("end", "Review recorded EEG decisions\n", "title")
            area.insert("end", "Enable EEG replay and unlock with the archive passphrase. "
                        "Trials appear in run order. No recording, ranking or actions.", "detail")
        elif self.log is None:
            area.insert("end", "Review a simulated day\n", "title")
            area.insert("end", "Choose Synthetic, unlock, then load the demo day. "
                        "The scores are scripted.\n\n", "detail")
            area.insert("end", "Listen to local events\n", "title")
            area.insert("end", "Choose Synthetic, Gaze and Face. Include AI actions or Screen changes. "
                        "Unlock, then start listening.", "detail")
        elif empty:
            area.insert("end", empty, "title")
        for item in rows:
            area.insert("end", f"{item.title}\n", "title")
            if self.replay:
                area.insert("end", f"{item.time}   ·   {item.status}   ·   {item.scores}\n", "detail")
                continue
            area.insert("end", f"{item.time.replace('T', ' ')}   ·   {item.kind.replace('_', ' ')}\n", "detail")
            source = "DEMO" if item.demo else "LIVE"
            area.insert("end", f"{source}   ·   {item.status}   ·   {item.scores}\n",
                        "demo" if item.demo else "live")
        area.yview_moveto(0)
        area.configure(state="disabled")

    def controls(self):
        locked = self.log is None
        live = self.listener is not None
        self.badge.configure(text="Locked" if locked else "Listening · local LSL" if live else "Unlocked")
        for widget in [self.password, *self.checks]:
            widget.state(["!disabled" if locked else "disabled"])
        for widget in [self.search_box, self.find]:
            widget.state(["disabled" if locked else "!disabled"])
        self.access.configure(text="Unlock" if locked else "Lock")
        if self.replay:
            return
        self.delete.state(["disabled" if locked else "!disabled"])
        enabled = {key for key, var in self.signals.items() if var.get()}
        self.demo.state(["!disabled" if not locked and "synthetic" in enabled else "disabled"])
        ready = {"synthetic", "gaze", "face"} <= enabled and enabled & {"ai", "behaviour"}
        self.listen.configure(text="Stop listening" if live else "Listen to local LSL")
        self.listen.state(["!disabled" if not locked and ready else "disabled"])

    def reset(self):
        self.log = None
        for var in self.signals.values():
            var.set(False)
        self.controls()
        self.password.delete(0, "end")
        self.query.set("all" if self.replay else QUESTION)
        self.show()
        self.message("Locked. Nothing is being recorded.")
        self.password.focus_set()

    def unlock(self):
        if self.log is not None:
            return
        password = self.password.get()
        self.password.delete(0, "end")
        if len(password) < 12:
            self.message("Enter at least 12 characters.", True)
            self.password.focus_set()
            return
        enabled = {key for key, var in self.signals.items() if var.get()}
        if self.replay and enabled != {"eeg"}:
            self.message("Enable EEG replay before unlocking.", True)
            self.checks[0].focus_set()
            return
        try:
            if self.replay:
                self.log = worklog.open_log(self.replay_folder, password, enabled, read_only=True)
            else:
                folder = self.demo_folder or Path.home() / ".fidetype-worklog"
                self.log = worklog.open_log(folder, password, enabled)
        except Exception:
            self.message("Could not unlock. Check the passphrase and local folder.", True)
            self.password.focus_set()
            return
        self.controls()
        self.search()
        self.focus_query()

    def focus_query(self, event=None):
        if self.log is not None:
            self.search_box.focus_set()
            self.search_box.selection_range(0, "end")
        return "break"

    def search(self, message=""):
        if self.log is None:
            return
        try:
            rows = self.log.search(self.query.get())
        except Exception:
            self.show()
            self.message("Could not read the local log. Check access or lock and try again.", True)
            return
        if self.replay:
            self.show(rows, "" if rows else "No matching trials. Try “all”.")
            self.message(f"{len(rows)} trials in run order. Decisions are for review only.")
            return
        self.show(rows, "" if rows else "No matching moments. Try “all” or check your signal choices.")
        self.message(message or f"Matches shown  {len(rows)} / 5     ·     Lock to change signals.")

    def load_demo(self):
        try:
            self.log.demo()
        except Exception:
            self.message("Could not load the simulated day. Check Synthetic and local access.", True)
            return
        self.query.set(QUESTION)
        self.search("Yesterday’s demo is simulated. Scores are scripted.")

    def toggle_listener(self):
        if self.listener is not None:
            if self.stop():
                self.message("Local listener stopped.")
            return
        try:
            from listener import Listener

            self.listener = Listener(self.log)
            self.listener.start()
        except Exception:
            if self.stop():
                self.message("Could not start listening. Check the local streams and signal choices.", True)
            return
        self.controls()
        self.query.set("all")
        self.search("Listening for local events.")
        self.timer = self.root.after(250, self.poll)

    def poll(self):
        self.timer = None
        try:
            update = self.listener.poll()
        except Exception:
            if self.stop():
                self.message("Listener stopped after an error. Check local streams.", True)
            return
        if update:
            self.search(update)
        self.timer = self.root.after(250, self.poll)

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.listener is not None:
            try:
                self.listener.stop()
            except Exception:
                self.listener = None
                self.reset()
                self.message("Listener shutdown failed. Locked without deleting. Close the app.", True)
                return False
            self.listener = None
        self.controls()
        return True

    def lock(self):
        if self.stop():
            self.reset()

    def delete_all(self):
        if self.log is None or not self.stop():
            return
        try:
            self.log.delete_all()
        except Exception:
            self.reset()
            self.message("Deletion failed. The log is locked. Check local access.", True)
        else:
            self.reset()
            self.message("Local log deleted. Locked.")

    def close(self):
        self.stop()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    if smoke_test:
        from smoke import check_desktop

        check_desktop(window, App)
    else:
        App(window, replay_folder)
        window.mainloop()
