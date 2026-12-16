# Standards and privacy for neural input

Use [NeuralTextStream (NTS)](../spec/README.md) for **decoded output with confidence**. Keep the original sensor samples in a recording format or a signal stream. For example, a decoder can read EEG samples, then send an application a probability distribution over keys. A trust layer can use that output to commit text, offer choices or abstain.

## Where the decoder fits

| Task | What to use |
|---|---|
| Describe a non-invasive brain–computer interface recording | [ISO/IEC TS 27571:2026](https://webstore.iec.ch/en/publication/85035) describes a collection format with data elements, metadata and annotations. The public abstract lists EEG, MEG, fNIRS and fMRI as examples. |
| Organize recordings on disk | The [Brain Imaging Data Structure (BIDS)](https://bids-specification.readthedocs.io/en/stable/introduction.html) defines how to organize files and describe the dataset. |
| Stream and synchronize samples | [Lab Streaming Layer (LSL)](https://labstreaminglayer.readthedocs.io/info/intro.html) transports time series and helps align their clocks. It can also [carry decoded decisions](lsl.md) on a separate stream. |
| Send the result to an application | The [NTS data model](concept-stream-model.md) describes decoder output, including scores over a vocabulary. The [trust decision](concept-trust-decisions.md) tells the application what it can act on. |

NTS sits above the recording layer. You can use it with any of these approaches. The comparison with ISO/IEC TS 27571 uses only the public abstract. The full text is paywalled. We have not checked individual requirements, field mappings or compatibility with that specification.

## Recommended privacy defaults

These are design recommendations for an application. The stream format cannot enforce them across a decoder, a network and a receiving app.

1. **Decode on the user's device.** Give each application only the output it needs. A text field may need only final commits. Even decoded text and rejected choices can reveal private information.
2. **Keep raw-signal upload off by default.** Check network destinations, diagnostic reports and automatic backups. A local decoder can still write a recording to a folder that syncs elsewhere.
3. **Ask for explicit opt-in consent.** Before collection, explain the purpose, recipients, retention period and how to withdraw. Ask separately before optional sharing or reuse for training.
4. **Leave affect and emotion inference off by default.** Keep typing separate from attempts to infer mood or other mental states. A low confidence score means the decoder is uncertain about a key. It does not tell you how the user feels.

Check the actual settings in your application. For example, the [typing page](typing-ui.md#feedback-file) saves no feedback file by default. Enabling `--save-feedback` writes text to disk. A [consent reference](provenance-and-privacy.md#5-consent-references) points to a record that you maintain separately. A valid reference alone cannot establish what the person agreed to.

## How the guidance relates to privacy law

The examples below explain why purpose and consent matter. They do not establish a universal requirement to decode on the device or prohibit every upload. Check the jurisdiction, covered entities, data definitions, purposes and exemptions for your deployment. This guide is not legal advice or a compliance assessment.

| Jurisdiction | Scope to check |
|---|---|
| Colorado | [HB24-1058](https://leg.colorado.gov/bills/HB24-1058) added biological data, including neural data, to sensitive data. The biological data definition includes an identification purpose. Check that condition and the [Attorney General's guidance on consent](https://coag.gov/resources/colorado-privacy-act/) before processing. |
| California | SB 1223 added neural data to sensitive personal information under the [California Consumer Privacy Act](https://cppa.ca.gov/regulations/pdf/ccpa_statute.pdf). Section 1798.140 covers measurements of central or peripheral nervous system activity. The neural data definition excludes inferences from nonneural information. Section 1798.121 lets consumers limit certain uses and disclosures. |
| Montana | [Section 30-23-104](https://mca.legmt.gov/bills/2025/mca/title_0300/chapter_0230/part_0010/section_0040/0300-0230-0010-0040.html) requires covered entities to give notice and obtain express consent for consumer neurotechnology data. Some transfers require separate consent. Check [section 30-23-102](https://mca.legmt.gov/bills/mca/title_0300/chapter_0230/part_0010/section_0020/0300-0230-0010-0020.html) carefully. Its definition of an entity refers to genetic testing or genetic data, and its neurotechnology data definition excludes downstream effects such as motor activity. |
| Connecticut | From July 1, 2026, [the state privacy law](https://prdext2.cga.ct.gov/2026/sup/chap_743jj.htm) includes neural data in sensitive data. The definition covers measurements of **central** nervous system activity. The [Attorney General explains the consent requirement](https://portal.ct.gov/en/ag/sections/privacy/the-connecticut-data-privacy-act) for covered controllers. |

[UNESCO's November 2025 Recommendation on the Ethics of Neurotechnology](https://www.unesco.org/en/legal-affairs/recommendation-ethics-neurotechnology) gives non-binding ethical guidance. Paragraphs 45–50 address informed choice, data minimization and protection of information that can reveal mental states. These concerns also apply when an app draws inferences from other signals.
