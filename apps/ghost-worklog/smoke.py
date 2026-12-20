"""Exercise the mapped Tk window with a disposable, synthetic-only vault."""
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory


def check_desktop(window, app_class):
    with TemporaryDirectory(prefix="worklog-smoke-") as tmp:
        folder = Path(tmp) / "vault"
        app = app_class(window, demo_folder=folder)
        errors = []
        destroyed = False
        completed = False

        def on_destroy(event):
            nonlocal destroyed
            if event.widget is window:
                destroyed = True

        def locked():
            return (app.log is None and app.listener is None and app.timer is None
                    and not any(var.get() for var in app.signals.values())
                    and app.listen.instate(["disabled"]) and app.demo.instate(["disabled"]))

        def exercise():
            nonlocal completed
            try:
                if not window.winfo_ismapped() or not locked() or folder.exists():
                    raise RuntimeError("Expected a mapped, locked window with no vault")
                app.signals["synthetic"].set(True)
                app.password.insert(0, secrets.token_urlsafe(24))
                app.access.invoke()
                if app.log is None or app.log.consent.signals != {"synthetic"}:
                    raise RuntimeError("Synthetic unlock failed")
                app.demo.invoke()
                if not (folder / "ghost-v1.enc").is_file():
                    raise RuntimeError("Missing temporary vault")
                if app.results.get("1.0", "end").count("Simulated highlight") != 5:
                    raise RuntimeError("Expected five generated highlights")
                app.access.invoke()
                if not locked() or "Simulated highlight" in app.results.get("1.0", "end"):
                    raise RuntimeError("Lock did not reset the work log")
                if {"cv2", "mediapipe", "pylsl"} & sys.modules.keys():
                    raise RuntimeError("Unexpected device or stream import")
                completed = True
            except Exception as exc:
                errors.append(exc)
            finally:
                app.close()

        # Tk normally reports callback exceptions without failing the process.
        window.report_callback_exception = lambda _, exc, tb: errors.append(exc)
        window.bind("<Destroy>", on_destroy, add="+")
        window.after(200, exercise)
        window.after(15000, window.quit)
        window.mainloop()
        if errors:
            raise errors[0]
        if not completed or not destroyed:
            raise RuntimeError("Window closed early or did not shut down")
    print("PASS: work log opened locked, displayed five synthetic highlights, locked and closed.")
