---
title: Wrist typing study submission readiness
type: overview
tags: [study, ethics, privacy]
sources: [helsinki-2024, neural-input-landscape-2026]
updated: 2026-12-17
---

# Independent document review · 2026-12-17

**P17-03 fails the submission-readiness check.** The drafts still lack a
verified device and visit limit, a complete participant form and site-specific
data protections. This review grants no clearance for submission, outreach,
consent, recording, access or release. No study or device check took place.

## Reviewed snapshot

All four files were untracked. The Git blob IDs identify the exact copies
read. The earlier review's revised hashes match the three current drafts.

| Document | Git blob |
|---|---|
| Protocol (local wiki/study/protocol.md) | `0d5fa0f3dcead24d9bb7279047d277f5609880ef` |
| Participant information and consent (local wiki/study/consent.md) | `2a0e43b0a88e6dffcecafe65bab6f99b0d5390ac` |
| Data plan (local wiki/study/data-plan.md) | `2d7896d23b23ea16f6436a88a361a038fba60a56` |
| Earlier review (local wiki/study/review.md) | `55865e95d32d378f58d65ad287104df8fa53dafe` |

## Ethics and design checklist

Use the [current WMA version](https://www.wma.net/what-we-do/medical-ethics/declaration-of-helsinki/)
of the [2024 Declaration of Helsinki](https://www.wma.net/policies-post/wma-declaration-of-helsinki/)
as the ethical reference. The site must determine whether this is medical
research and which local rules and committee apply. A pass below concerns
the wording alone.

| Check | Finding and required evidence |
|---|---|
| Voluntary choice and access (§§25–31) | **Pass in draft.** Consent lines 16–26 and 88 onward preserve communication aids, supported personal choice, independent consent taking, comprehension checks and a witnessed alternative. Staff must stop if choice is unclear. No proxy or decoder-derived consent. |
| Purpose and inclusion (§§6, 13, 19–22) | **Open.** Protocol lines 23–51 distinguish live copying from replay. Document why live capture adds value, justify eligibility and exclusions, specify sample size and precision assumptions, and align assistance rules with P14-36. Describe how community input will shape conduct and results return as well as design. |
| Reproducible endpoints (§§21–22) | **Open.** Protocol lines 53–78 end a copy attempt on a break. Lines 89–111 lack an explicit outcome for that interruption. Map it to one outcome and denominator, distinguish a technical fault from withdrawal and specify how a missing stream affects observer scoring. Keep the no-retry rule consistent with consent. |
| Device and burden (§§11–12, 15–18, 22) | **Open.** Supply model, firmware, placement, contact and electrical safeguards, hygiene, exclusions, training, risks versus benefits and maximum visit, wear, task and break times. Document independent source stop, verification of stopped writes, fallback and safe removal with the page unavailable. Address consumable disposal. P18-01 remains parked. |
| Accountability and information (§§15, 22–27, 34–36) | **Open.** Fill all consent placeholders. Resolve site, investigator qualifications, funding, interests, payment on early exit, harm care and compensation, emergency and independent complaint routes. Specify committee reporting deadlines, restart authority, registry, results route and publication plan. Assess post-trial duties only if relevant. |
| Recording boundary (§§24, 32) | **Open.** The data plan defaults to volatile wrist signals and no stored stream. Consent lines 48–62 leave words and scores undecided. Choose one matching configuration. If retaining NTS, justify each field, delimit capture to copying, specify access, validate the pinned format and govern interrupted files. Verify that disabling the companion log also leaves no unintended copies in caches or diagnostics. |

## Privacy and neural-data checklist

The [EU regulation and status](https://eur-lex.europa.eu/legal-content/ENG/ALL/?uri=celex%3A32016R0679)
and [consolidated EU text](https://www.legislation.gov.uk/eur/2016/679/pdfs/eur_20160679_2016-05-04_en.pdf)
support the following conditional checks. No jurisdiction is established.

| Check | Finding and required evidence |
|---|---|
| Scope and permission (Arts. 3–7, 9, 28, 44–49, 89) | **Open.** Map locations, controller, processors, recipients and transfers. Assign a lawful basis per purpose. Assess health data separately from biometric identification. Record any special-category condition and applicable national safeguards. Separate participation from any consent-based processing in the final decision block. |
| Notice and rights (Arts. 12–13, 15–22) | **Open.** Complete rights, contact, retention and complaint information. The data plan correctly gives one month for action information, with up to two further months if justified and explained within month one. Assign the handler. Check each erasure exception and recipient notification. Research use gives no blanket exemption. |
| Storage and release (Arts. 5, 25, 32, 89) | **Pass in principle, implementation open.** Coded records remain linkable. Keep separate keys, restore suppression, small-cell review and no dataset or licence grant. Complete every storage row with system, custodian, expiry, backup and destruction evidence. Demonstrate deletion across unsupported stores as well as supported tools. |
| Risk and incidents (Arts. 33–36) | **Open.** Document risk screening, any required impact assessment and prior consultation for unresolved high risk. Assign escalation roles. The draft correctly distinguishes processor notice without undue delay, authority notice unless risk is unlikely (without undue delay and where feasible within 72 hours of awareness), and prompt individual notice for likely high risk subject to exceptions. |
| Neural-data scope | **Open.** [Colorado HB24-1058, signed text](https://leg.colorado.gov/bill_files/41195/download) includes central and peripheral nervous activity and puts identification-purpose language in the biological-data definition. [California SB 1223, enacted text](https://leginfo.legislature.ca.gov/faces/billNavClient.xhtml?bill_id=202320240SB1223) excludes inferences from nonneural information from its neural-data definition. Document the actual wrist measurement, derived inferences and identification uses separately. Check current law, entity coverage, exemptions, rights and consent duties at the chosen site. The EMG label alone settles none of these questions. |

Recheck the matched versions and supporting evidence against the
[P17-03 criterion](../questions/roadmap-standard.md#p17-03-own-data-collection-protocol-consent-form-and-data-plan)
before submission. P17-04 committee approval is separate. Preserve the
protocol's pre-invitation gates, including applicable registration.
