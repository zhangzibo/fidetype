"""On-demand Windows dialog for the private installed KT-sEMG component."""

from pathlib import Path


MODEL = "kt-semg-lda"
TITLE = "Fidetype local model check"
GUIDANCE = (
    "KT-sEMG dataset, copyright 2021 Nokia. Dataset and model weights: CC BY 4.0. "
    "Dataset DOI: 10.7910/DVN/AV6XIR.\n\n"
    "Training and evaluation used one typist. Use this model for offline research "
    "with matching forearm sensors and known key onset times. On the reported test run, "
    "about one key in four was correct and the guard committed zero segments. "
    "Keep the guard enabled. An offered key does not establish intent."
)


def check(app):
    from fidetype import pretrained

    models = app / "models"
    folder = models / MODEL
    for suffix in ("model.json", "weights.json", "guard.json"):
        path = folder / f"{MODEL}.{suffix}"
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError("invalid installed component")

    # With no weights override the only candidate is cache_dir / MODEL / filename.
    decoder = pretrained.load(MODEL, cache_dir=models, verify=True, download=False)
    guard = decoder.guard()
    if guard.config_id != decoder.manifest.trust["config_id"]:
        raise ValueError("guard identity mismatch")


def show_result(ok, message):
    from ctypes import windll

    # A standard Windows dialog supports keyboard dismissal and assistive technology.
    windll.user32.MessageBoxW(None, message, TITLE, 0x40 if ok else 0x10)


def main(app, show=show_result):
    try:
        check(app)
    except Exception:
        show(False, "Check failed. Reinstall the KT-sEMG component from the same private "
             "installer and try again.\n\n" + GUIDANCE)
        return 1
    show(True, "Check passed. The installed model and guard match the manifest and both "
         "loaded successfully.\n\n" + GUIDANCE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(__file__).resolve().parent))
