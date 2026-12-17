---
title: Which rules apply to the desktop AAC typing app?
type: question
tags: [aac, bci, medical-devices, privacy]
sources: [card-2026-home-use]
updated: 2026-12-16
---

# Which rules apply to the desktop AAC typing app?

**Internal planning only. This page gives no legal advice. The owner is responsible for legal review.** Before a clinical claim, study or release, the owner must have qualified counsel review the intended use, product configuration, claims and data flows in each market. No classification, filing or authorization is assumed.

## What the app does

[P17-01](roadmap-standard.md#p17-01-daily-use-aac-app-on-the-trust-guard) targets daily augmentative and alternative communication (AAC) for people who have difficulty speaking or typing. The desktop app decodes replay or a live Lab Streaming Layer (LSL) signal. Its guard can type a full or partial commit immediately, offer choices or withhold text. Users can correct entries. Optional feedback files include text. Network exposure depends on the host setting. See the [typing page](../../docs/typing-ui.md#what-the-page-shows), [feedback file](../../docs/typing-ui.md#feedback-file) and [network limits](../../docs/typing-ui.md#limits).

> **Our take:** The installer and accessibility checks establish software behavior. A [home-use study of a different, implanted system](../sources/card-2026-home-use.md) cannot establish clinical benefit here. The tables give project wording limits pending review. “Allowed” means a verified feature description only. “Prohibited” means do not make that claim on present evidence.

## United States — federal

| Decision | Rule and evidence to retain |
|---|---|
| Wellness or device? | [FDA general wellness guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/general-wellness-policy-low-risk-devices) concerns low-risk healthy-lifestyle uses. A claim to compensate for lost communication needs device review. Calling it wellness or research does not settle intended use. |
| Which route? | FDA lists [powered communication systems, ILQ](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpcd/classification.cfm?id=ILQ) as Class II, 510(k)-exempt. Compare the exact indication, users and signal-decoding technology with legally marketed systems under [21 CFR §§ 890.9 and 890.3710](https://www.govinfo.gov/content/pkg/CFR-2025-title21-vol8/xhtml/CFR-2025-title21-vol8-part890.html). Different intended use or fundamental technology can defeat the exemption. Document the comparison and seek FDA feedback if uncertain. |
| If a submission is needed | [FDA pathways](https://www.fda.gov/medical-devices/device-advice-comprehensive-regulatory-assistance/how-study-and-market-your-device) include 510(k) with predicate and substantial-equivalence evidence, De Novo for a novel low/moderate-risk device with adequate controls, or PMA for a high-risk Class III device requiring safety and effectiveness evidence. Check [quality system duties](https://www.fda.gov/medical-devices/postmarket-requirements-devices/quality-management-system-regulation-qmsr) even if exempt from notification. |
| Who handles the data? | Check [HIPAA roles](https://www.hhs.gov/hipaa/for-professionals/faq/does-hipaa-require-a-covered-entity-to-enter-into-a-business-associate-agreement.html) for work on a provider's behalf. For consumer deployments, assess [FTC breach rules, 16 CFR Part 318](https://www.govinfo.gov/content/pkg/CFR-2025-title16-vol1/xhtml/CFR-2025-title16-vol1-part318.html), including identifiable health information, capacity to draw from multiple sources and vendor role. Record contracts and breach procedures. |
| Allowed / prohibited | **Allowed** “The app can type a commit before you confirm it.” **Prohibited** “FDA cleared,” “restores speech” or “safe for emergency communication.” |

## California

| Decision | Rule and evidence to retain |
|---|---|
| Does the CCPA apply? | Check the business thresholds, service-provider role and specific exemptions in [Civil Code §§ 1798.140 and 1798.145](https://cppa.ca.gov/pdf/20260101_ccpa_statute.pdf). Section 1798.140 treats central or peripheral nervous system activity measured directly as sensitive personal information and excludes inferences from nonneural information. Document what each sensor measures. |
| Before collection | For a covered business, document notice, purposes, retention and rights handling. Check the right to limit use or disclosure and its exceptions (§§ 1798.100, 1798.121). Assess sensitive processing before it starts under [11 CCR § 7150 and following](https://cppa.ca.gov/regulations/pdf/ccpa_statute_eff_20260101.pdf). |
| Allowed / prohibited | **Allowed** “Saving feedback is optional and includes text.” **Prohibited** “Local files are anonymous” or “any future training use is covered.” |

## Colorado

| Decision | Rule and evidence to retain |
|---|---|
| Scope and neural data | Check [Colorado Privacy Act coverage](https://coag.gov/resources/colorado-privacy-act/) for Colorado business or targeting, consumer volumes, sale-related revenue or discounts and exemptions. [HB24-1058 § 2](https://content.leg.colorado.gov/sites/default/files/2024a_1058_signed.pdf) includes device-processable central or peripheral neural measurements in biological data. The biological-data definition also refers to identification purpose. Have counsel resolve that interaction for decoding and personalization. |
| Sensitive processing | Where covered, obtain affirmative consent before processing sensitive data. Keep the consent record, withdrawal procedure and prior data protection assessment under [C.R.S. §§ 6-1-1308 and 1309](https://coag.gov/app/uploads/2022/01/SB-21-190-CPA_Final.pdf). Assess training as a separate purpose. |
| Allowed / prohibited | **Allowed** “You can correct a typed entry.” **Prohibited** “Typing gives consent to train” or “removing names exempts neural recordings.” |

## European Union

| Decision | Rule and evidence to retain |
|---|---|
| Device qualification | [MDR Articles 2 and 7](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02017R0745-20261109) cover software intended to compensate for disability and prohibit misleading claims. Distinguish general typing from disability compensation. Document the intended purpose and whether the app drives or influences another device. |
| Class and conformity | Under MDR Annex VIII § 3.3 and Rule 11, independent medical software outside the decision and monitoring branches can be Class I. Diagnostic or therapeutic decision support ranges from IIa to III by consequence. Physiological monitoring is IIa or IIb for specified immediate-danger vital parameters. Assess all applicable rules. See [MDCG 2019-11 rev. 1](https://health.ec.europa.eu/system/files/2025-06/mdcg_2019_11_en.pdf). Ordinary Class I software generally follows self-declaration. Classes IIa–III need a notified body. Prepare technical documentation, clinical evaluation, surveillance plan, declaration and CE marking under Articles 19–20, 52, 61 and Annexes II, III and XIV. |
| GDPR | Map controller and processor roles. For personal data establish an [Article 6 basis](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Add an Article 9 condition for health data or biometrics used for unique identification. Assess signals, inferred health, text and corrections separately. Document minimization, notices, retention, security and transfers. Complete a DPIA before likely high-risk processing (Articles 5, 13–14, 25, 32, 35 and 44–49). |
| Allowed / prohibited | **Allowed** “Offers enter the text only after selection.” **Prohibited** “CE-marked medical AAC,” “clinically proven” or “GDPR compliant by default.” |

## What evidence is missing?

> **Our take:** For [P17-11](roadmap-standard.md#p17-11-clinical-study-or-regulatory-filing), freeze the proposed indication, supported sensors, decoder, guard and build. Trace hazards to controls and tests. Include wrong automatic commits, lost input, withheld text leakage, switch access, correction time and recovery. Report errors per commit **and** commit coverage, by user and session. Zero commits cannot establish safe communication. Add software verification, cybersecurity, usability with intended users, clinical evidence proportionate to the claims and a monitoring plan. Map raw signals, logs, recipients and deletion separately. Surface EMG measures muscle activity. Do not assume it or decoded text has the same legal status as direct neural measurements.
