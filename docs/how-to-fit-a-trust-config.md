# Fit and reload a guard

From the repository root with Fidetype installed, run the n-best route of the [generated quickstart](../examples/trust_dropin_quickstart.py). It fits on 400 labelled examples, uses 100 null inputs and evaluates 200 separate examples. It writes the guard and an audit log under `how-to-out`.

```sh
python examples/trust_dropin_quickstart.py --route nbest --out how-to-out
```

```python
from fidetype.trust import load

guard = load("how-to-out/guard-nbest.json")
print(guard.config_id)
```

For your decoder, pass ranked texts with log scores, their reference texts and your decoder's outputs on null input to `fidetype.trust.calibrate`. Keep evaluation examples separate. Inspect the guarantee sheet and null-control results before using the saved guard. The example's configuration applies to its synthetic decoder. [Calibration inputs and guarantee](trust-quickstart.md)
