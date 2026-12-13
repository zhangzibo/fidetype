# Check the local KT-sEMG model

In the private Windows installer, choose **Custom installation** and select the **KT-sEMG forearm typing model and guard** component. After setup, open **Start**, search for **Fidetype local model check**, and select it.

The dialog checks the sizes and SHA-256 hashes of the installed model card, weights and guard against the bundled manifest. It then loads the model and its guard. Press **Enter** to dismiss the result. If the check fails, reinstall the component from the same private installer and check again.

The check works offline. It reads installed files only. It starts no recording, decodes no text and sends no telemetry.

To remove the installed component, reinstall the base selection in the same folder. Setup removes the bundled model card, weights, guard, notice, guide, checker and its Start-menu shortcut. It keeps other files in the model folder. The original private source files stay in their build-time location.

Use the model for offline research with matching 32-channel forearm signals at 2 kHz and known key onset times. The evaluation involved one typist. About one key in four was correct on the reported test run. The guard committed zero segments. Keep the guard enabled and confirm intent independently before using an offered key.

KT-sEMG v1.1 dataset, copyright 2021 Nokia, DOI 10.7910/DVN/AV6XIR. The dataset and model weights use CC BY 4.0. See the installed `models/kt-semg-lda/NOTICE.txt` for attribution and limitations.
