"""Run generated BrainFlow samples through local LSL and the tool firewall."""
import argparse
import json
import os


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.parse_args()
    os.environ.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
                      OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    try:
        from fidetype.ghost.io.kit import dry_run

        report = dry_run()
    except Exception:
        parser.exit(1, "Synthetic dry run failed. Check the board and LSL dependencies and local access.\n")
    print(json.dumps(report, allow_nan=False))
    if not any(row["quality"] == "good" for row in report["trials"]):
        parser.exit(1, "No window reached prediction. Check the timing and quality report.\n")


if __name__ == "__main__":
    main()
