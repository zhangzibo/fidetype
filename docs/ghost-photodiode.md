# Check screen timing

Run `python -I tools/ghost/photodiode.py --synthetic` from a checkout
with NumPy. Ten flashes at 1 kHz give a 37 ms offset and 0 ms jitter.

For a device test, sample the screen marker and light sensor on one clock.
Use positive pulses, a low baseline before the initial flash, a clean
square wave and at least two flashes spaced more than 400 ms apart.
Keep the CSV local. Include a header `time_s,marker,light` and one row
per sample. Run `python -I tools/ghost/photodiode.py --csv flashes.csv`.

The tool finds rising edges at each channel's midrange. It reports mean
light onset minus marker time and the population standard deviation of
those differences, both in milliseconds. Positive means the light followed
the marker. The sample interval limits precision. The default pairing
window is ±200 ms. Set `--max-lag-ms` below half the flash period. Reject
a capture with missing edges or an ambiguous match and repeat it. This
measures marker-to-light timing, not detector processing time.

## Check a session

Run `python -I tools/ghost/session_timing.py --csv flashes.csv` on the
same three-column format. Use 100 flashes spaced 1.5 seconds apart.
The tool accepts one sample of spacing error and requires jitter at or
below 10 ms. A failed or malformed capture returns `timing_fail` and a
nonzero exit code. Keep the failed recording out of the primary analysis.

For offline alignment, `align(time_s, marker, light, event_times_s)` in
[`session_timing.py`](../tools/ghost/session_timing.py) returns the report
and a new array of event times in seconds. It adds the signed mean delay
once. Use only timestamps on the same clock from the same setup and
session. Excess jitter returns no corrected times. Invalid input raises
`ValueError`. The command prints only a summary.

Use `--synthetic` in place of `--csv flashes.csv` for a software check
with a known 40 ms delay. This cannot verify hardware timing. A sensor
on a separate clock cannot establish the delay through the headset.
