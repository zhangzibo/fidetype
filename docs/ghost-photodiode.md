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
