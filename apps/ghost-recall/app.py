"""In-memory recall rehearsal. No hardware, participant files or background services."""
import argparse
from importlib import import_module
import json
from pathlib import Path
from random import SystemRandom
import sys
from time import monotonic, time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiz import Quiz, WINDOWS, simulation_model, window
from recall import ARMS, K, SLOTS, STEP, TOPICS, script
from simulate import LABEL, pilot, simulate


class Practice:
    """Generated task and quiz with optional overnight waits in memory."""

    def __init__(self, root, arm, model, *, real_time=False):
        from tkinter import ttk
        from tkinter.scrolledtext import ScrolledText

        self.root = root
        self.real_time = real_time
        self.seed = SystemRandom().getrandbits(64)
        self.day = script(self.seed, self.seed % len(TOPICS))
        self.arm, self.model = arm, model
        self.manual = set()
        self.slot = -1
        root.title("Recall practice · generated exercise")
        root.geometry("880x740")
        root.minsize(680, 570)
        root.bind("<Escape>", lambda _: root.destroy())
        root.bind("<F8>", self.keep)
        root.report_callback_exception = self.fail
        panel = ttk.Frame(root, padding=22)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="SIMULATION ONLY    /    No capture or saving    /    Esc stops and discards",
                  foreground="#00665e").pack(anchor="w")
        self.heading = ttk.Label(panel, font=("TkDefaultFont", 16, "bold"))
        self.heading.pack(anchor="w", pady=(12, 4))
        self.instruction = ttk.Label(panel, wraplength=620)
        self.instruction.pack(anchor="w", pady=(0, 10))
        self.clock = ttk.Label(panel)
        self.clock.pack(anchor="w")
        self.page = ScrolledText(panel, height=10, width=30, wrap="word", font="TkTextFont",
                                 padx=12, pady=10, exportselection=False, state="disabled")
        self.page.pack(fill="both", expand=True, pady=10)
        self.tools = ttk.Frame(panel)
        self.tools.pack(fill="x")
        self.query = ttk.Entry(self.tools, exportselection=False)
        self.query.pack(side="left", fill="x", expand=True)
        self.query.bind("<Return>", self.find)
        ttk.Button(self.tools, text="Search this log", command=self.find).pack(side="right")
        self.tools.pack_forget()
        self.answer = ScrolledText(panel, height=6, width=30, wrap="word", font="TkTextFont",
                                   padx=12, pady=8, exportselection=False)
        self.answer.pack(fill="both", expand=True, pady=10)
        self.answer.configure(state="disabled")
        self.action = ttk.Button(panel, text="Start generated hour", command=self.start)
        self.action.pack(side="right")
        self.action.focus_set()
        self.heading.configure(text="One hour of practice")
        self.instruction.configure(text=self.day.assignment)
        pace = ("Leave this window open. Return 2–4 hours and 20–28 hours after the hour ends."
                if real_time else "The overnight waits are simulated.")
        scoring = "Deterministic scoring stub" if model is simulation_model else "Local model plugin"
        self.display(f"{scoring}\n\nWork in the lower text box. Use fictional text only. {pace}\n\n"
                     "Stop for discomfort, fatigue, a privacy concern or a leaked target list. "
                     "No camera, screen recording or real detector is used.")
        self.stage = "ready"

    def fail(self, *_):
        self.root.destroy()
        print("Practice stopped. Check the local model and task setup.", file=sys.stderr)

    def display(self, text):
        self.page.configure(state="normal")
        self.page.delete("1.0", "end")
        self.page.insert("1.0", text)
        self.page.configure(state="disabled")
        self.page.yview_moveto(0)

    def clear(self, editable=False):
        self.answer.configure(state="normal")
        self.answer.delete("1.0", "end")
        if editable:
            self.answer.focus_set()
        else:
            self.answer.configure(state="disabled")
        self.tools.pack_forget()
        self.query.delete(0, "end")
        self.display("")

    def start(self):
        self.clear(True)
        self.stage, self.origin = "work", monotonic()
        self.session_end = time() + SLOTS * STEP
        self.action.configure(text="Keep moment · F8", command=self.keep)
        self.tick()

    def keep(self, event=None):
        if self.stage == "work" and len(self.manual) < K and self.slot == int((monotonic() - self.origin) / STEP):
            self.manual.add(self.slot)
            self.action.configure(text=f"Kept {len(self.manual)} / {K} · F8")
            if len(self.manual) == K:
                self.action.state(["disabled"])
        return "break"

    def wait_for(self, phase):
        self.clear()
        self.stage, self.next_phase = "waiting", phase
        if not self.real_time:
            self.session_end = time() - (3 if phase == "review" else 24) * 3600
            self.begin_phase()
            return
        first, last = WINDOWS[phase]
        self.heading.configure(text=f"Waiting for {phase}")
        self.instruction.configure(text=f"Start {first // 3600}–{last // 3600} hours after the session ends. "
                                   "Keep this window open. Closing it discards the exercise.")
        self.action.configure(text=f"Start {phase}", command=self.begin_phase)
        self.check_window()

    def since_end(self):
        return time() - self.session_end

    def check_window(self):
        elapsed = self.since_end()
        status = window(self.next_phase, elapsed)
        self.action.state(["!disabled" if status == "open" else "disabled"])
        if status == "missed":
            self.stage = "done"
            self.result = {"missed": self.next_phase, "scored": False}
            self.heading.configure(text=f"Missed {self.next_phase} window")
            self.instruction.configure(text="Excluded from scoring. No answers will be filled in.")
            self.clock.configure(text="")
            self.action.configure(text="Close", command=self.root.destroy)
            self.action.state(["!disabled"])
        else:
            first, last = WINDOWS[self.next_phase]
            remaining = first - elapsed if status == "early" else last - elapsed
            label = "Opens" if status == "early" else "Closes"
            self.clock.configure(text=f"{label} in {int(remaining // 60)} min {int(remaining % 60)} s")
        return status

    def begin_phase(self):
        # Recheck at the button press in case the machine slept with the window open.
        if self.stage != "waiting" or self.check_window() != "open":
            return
        self.action.state(["disabled"])
        if self.next_phase == "quiz":
            self.quiz.start()
            self.question()
            return
        self.stage = "review"
        self.quiz = Quiz(self.day, self.arm, self.manual, self.seed, self.since_end, self.model, timer=monotonic)
        self.heading.configure(text="Evening review")
        self.instruction.configure(text="Review these 24 lines for five minutes.")
        self.action.configure(text="Review in progress")
        self.display("\n\n".join(self.quiz.review()))

    def question(self):
        self.clear(True)
        self.stage = self.quiz.stage
        self.instruction.configure(text=self.quiz.question)
        self.action.configure(text="Submit answer", command=self.submit)
        if self.stage == "free":
            self.heading.configure(text="Next day · Free recall")
            self.action.configure(text="Automatically submitted after five minutes")
        else:
            self.action.state(["!disabled"])
            n = len(self.quiz.responses)
            if self.stage == "cued":
                self.heading.configure(text=f"Cued recall   {n} / 12")
                self.display("\n".join(self.quiz.cues()))
            else:
                self.heading.configure(text=f"Search   {n - 12} / 10")
                self.tools.pack(fill="x", before=self.answer.frame)
                self.query.focus_set()

    def find(self, event=None):
        if self.stage == "search" and self.quiz.elapsed < 120:
            self.display("\n\n".join(self.quiz.search(self.query.get())) or "No matches.")
        return "break"

    def submit(self):
        self.quiz.submit(self.answer.get("1.0", "end-1c"))
        if self.quiz.stage != "done":
            self.question()
            return
        self.clear()
        self.stage = "done"
        self.clock.configure(text="")
        self.result = self.quiz.score()
        self.marks = []
        self.audit()

    def audit(self):
        if self.marks:
            self.clear()
        if len(self.marks) == len(self.quiz.audit):
            self.result["audit"] = self.quiz.agreement(self.marks)
            self.heading.configure(text="Practice complete")
            self.instruction.configure(text="Simulation only. Close to discard all results.")
            self.display(json.dumps(self.result, indent=2))
            self.action.configure(text="Close", command=self.root.destroy)
            return
        self.heading.configure(text=f"Manual check   {len(self.marks) + 1} / {len(self.quiz.audit)}")
        self.instruction.configure(text="Enter y for correct or n for incorrect. The model verdict is hidden.")
        fields, _ = self.quiz.audit[len(self.marks)]
        self.display("\n\n".join(f"{k.title()}   {v}" for k, v in fields.items()))
        self.answer.configure(state="normal")
        self.answer.focus_set()
        self.action.configure(text="Check", command=self.mark)

    def mark(self):
        reply = self.answer.get("1.0", "end").strip().lower()
        if reply in ("y", "n"):
            self.marks.append(reply == "y")
            self.audit()

    def tick(self):
        if self.stage == "done":
            return
        if self.stage == "waiting":
            self.check_window()
        elif self.stage == "work":
            elapsed = monotonic() - self.origin
            slot = int(elapsed / STEP)
            if slot >= SLOTS:
                self.wait_for("review")
            elif slot != self.slot:
                self.slot = slot
                self.heading.configure(text=f"Work session   {slot + 1} / {SLOTS}")
                self.display(self.day.moments[slot].text)
                self.clock.configure(text=f"{self.day.moments[slot].cue}   ·   60 min total")
        else:
            seconds = self.quiz.elapsed
            remaining = (120 if self.stage == "search" else 300) - seconds
            if self.stage == "cued":
                self.clock.configure(text=f"{int(seconds)} s elapsed")
            elif remaining <= 0:
                if self.stage == "review":
                    self.wait_for("quiz")
                else:
                    self.submit()
            else:
                self.clock.configure(text=f"{int(remaining + .999)} s remaining")
        if self.stage != "done":
            self.root.after(1000 if self.stage == "waiting" else 100, self.tick)


def main():
    parser = argparse.ArgumentParser(description=LABEL)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--simulate", action="store_true", help="generated day for every arm")
    mode.add_argument("--pilot", action="store_true", help="simulate eight scheduled days")
    mode.add_argument("--practice", choices=list(ARMS), help="interactive generated exercise")
    parser.add_argument("--real-time", action="store_true", help="wait in memory for review and quiz windows")
    parser.add_argument("--seed", type=int, help="simulation only")
    parser.add_argument("--model", help="trusted installed local module providing complete(task, prompt, payload)")
    args = parser.parse_args()
    if args.real_time and not args.practice:
        parser.error("--real-time requires --practice")
    if args.practice and args.seed is not None:
        parser.error("practice uses a hidden seed")
    model = import_module(args.model).complete if args.model else simulation_model
    if args.practice:
        import tkinter as tk
        root = tk.Tk()
        Practice(root, args.practice, model, real_time=args.real_time)
        root.mainloop()
    else:
        seed = 42 if args.seed is None else args.seed
        result = (pilot if args.pilot else simulate)(seed, model=model)
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
