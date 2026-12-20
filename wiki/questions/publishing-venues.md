---
title: Publishing venues for Fidetype papers
type: question
tags: [publishing, preprint, biorxiv, arxiv, journals, conferences, tmlr, joss, neurips]
sources: []
updated: 2026-12-19
---

> **On hold:** paper work is paused. This page is kept as a reference, not as an active plan. For the current status of each paper, see [papers/README.md](../../papers/README.md).

# Publishing venues for Fidetype papers

**Question:** Where can Fidetype papers be published, at what cost, on what timeline, and with what rules for an author with no institution?

**Short answer:** Post preprint 1 on **bioRxiv** now. Then submit it to the **NeurIPS 2027 Evaluations & Datasets track** (expected deadline about May 2027), with the **Journal of Neural Engineering** as the backup. Send Paper 1 to **TMLR**. It does not need arXiv. Send the toolkit to **JOSS** after release 0.2.

Facts checked on the official pages on 2026-12-19 have a URL. Facts we did not check on an official page are marked **(unverified)**.

## The papers

| Paper | What it is | Files | Status |
|---|---|---|---|
| Preprint 1 | A pre-registered audit across six decoders and five signal types. It measures the share of a brain-to-text score that remains when the signal is removed (`fidetype audit no-brain`) | [manuscript](../../papers/preprint1/manuscript.md), [bioRxiv package](../../papers/preprint1/biorxiv/SUBMIT.md) | Results final. The Discussion is a draft. Some items must be fixed before posting (see the package) |
| Paper 1 | Risk-controlled commits from a stream-level trust layer (the commit guard) | [paper1](../../papers/paper1/README.md), [plan](paper1-plan.md) | Final v6. Waits for an arXiv endorsement (externally blocked) |
| Toolkit paper | A short software paper about the Fidetype toolkit | not written | After release 0.2 |

## Preprint servers

| Server | Fit | Cost | Gate for an independent author | Notes |
|---|---|---|---|---|
| **bioRxiv** | Preprint 1 (Neuroscience). Paper 1 is possible | free (unverified on an official page) | No endorsement. Registration asks for an affiliation | Screened in about 24 to 48 hours. Gets a DOI. Details below |
| arXiv | Paper 1 (cs.HC or q-bio.NC) | free | **Blocked:** a first submission to a category can need an endorsement | See [Paper 1 SUBMIT](../../papers/paper1/final/SUBMIT.md) |
| OSF Preprints | Any paper | free (unverified) | Light moderation (unverified) | Fewer readers in neuroscience and ML (our view) |
| TechRxiv (IEEE) | Engineering papers, Paper 1 | free (unverified) | Moderation; IEEE account (unverified) | Read by the IEEE community |
| Zenodo | Software releases, data, a fallback for any paper | free | None. No screening | Gets a DOI. It is not a preprint server, so readers find it less |

### bioRxiv: verified rules

| Topic | What bioRxiv says | Source |
|---|---|---|
| Who can post | "An article may be deposited in bioRxiv in draft or final form, provided that it concerns a relevant scientific field, the content is unpublished at the time of submission, and all its authors have consented to its deposition." | [submit page](https://www.biorxiv.org/submit-a-manuscript) (search-index text) |
| Account and affiliation | The depositor must register and give an affiliation. bioRxiv uses it as a contact if there is a misconduct concern | [submit page](https://www.biorxiv.org/submit-a-manuscript) (search-index text) |
| Independent researchers | **Not stated** on the pages we could read. We expect "Independent researcher" to be accepted (unverified). The second screening stage checks the content, not the institution | [screening](https://connect.biorxiv.org/news/2022/06/13/screening_procedures) |
| File format | The simplest way is one PDF with the text and the figures. Supplementary data go in separate files | [submit page](https://www.biorxiv.org/submit-a-manuscript) (search-index text) |
| Licence | The author keeps the copyright and selects a reuse option: CC BY, CC BY-NC, CC BY-ND, CC BY-NC-ND, CC0, or no reuse. A licence can later change only to a **less** restrictive one | [submit page](https://www.biorxiv.org/submit-a-manuscript) (search-index text), [licence update guide](https://connect.biorxiv.org/news/2026/01/07/license_update_howto) |
| Not accepted | Narrative reviews, commentaries, opinion pieces, step-by-step protocols. Theses, undergraduate dissertations, term papers, textbook excerpts. Tools and protocols must be in a research article that "must contain data" | [screening](https://connect.biorxiv.org/news/2022/06/13/screening_procedures), [FAQ](https://www.biorxiv.org/about/FAQ) (search-index text) |
| Reanalysis of public data | In scope: "Results can include use-case examples, outputs or reanalysis of previously published data." | [screening](https://connect.biorxiv.org/news/2022/06/13/screening_procedures) |
| Scope | Physical sciences, mathematics and social sciences only with direct relevance to the life sciences | [about](https://www.biorxiv.org/about-biorxiv) (search-index text) |
| Screening | Staff checks (plagiarism, completeness, material already online), then volunteer PIs ("bioRxiv Affiliates") check scope and possible harm. About 5 % of submissions are not posted. Typical time 24 to 48 hours | [screening](https://connect.biorxiv.org/news/2022/06/13/screening_procedures) |
| Other preprint servers | Manuscripts already on another preprint server will not be posted | [FAQ](https://www.biorxiv.org/about/FAQ) (search-index text) |
| Journals | A preprint may be posted before or at the same time as journal submission, but not after a journal accepted it | [about](https://www.biorxiv.org/about-biorxiv) (search-index text) |
| Removal | A posted preprint cannot be removed, except in extraordinary cases (for example copyright). Withdrawal leaves the article online with a "Withdrawn" label | [withdrawals](https://connect.biorxiv.org/news/2023/08/15/preprint_withdrawals) |
| Data and code statement | **Not checked.** The bioRxiv pages returned HTTP 429 (rate limit) to our fetch tool. We add a statement anyway | — |
| Later arXiv post | bioRxiv does not forbid it on the pages we read. arXiv's rule for a paper that is already on bioRxiv is **not checked** | — |

> **Our take:** For preprint 1, the open points are small. The affiliation field takes free text (unverified), so "Independent researcher" should work. The paper reports new analyses of public human data, so it is research with data, not a review. The licence choice is **CC BY 4.0**. Journals and NeurIPS accept it, and a later change can only make it more open. Do not post the same paper to bioRxiv and arXiv: one DOI is enough, and the bioRxiv check for "material already online" would flag the reverse order.

## Journals

| Journal | Fit | Cost | Preprint rule | Review | Affiliation |
|---|---|---|---|---|---|
| **Journal of Neural Engineering** (IOP) | Preprint 1 (backup), Paper 1 (its abstract already uses the JNE structure) | Subscription route: "free of charge". Open access APC: £2655 / €3050 / $3665 | Any preprint is allowed if the author does not transfer the copyright and does not give an exclusive licence. CC BY is non-exclusive | Papers up to about 12,000 words | Not required (unverified) |
| IEEE TNSRE | Paper 1, an applied variant of preprint 1 | Fully open access. APC about $1,995 to $2,160 (third-party figures, unverified) | IEEE allows preprints (unverified) | Single-anonymous (unverified) | Not required (unverified) |
| **TMLR** | **Paper 1** (calibration, risk control, ML method with an applied test) | No fee to authors (not stated on the official pages; unverified) | "Authors are also allowed to upload their submissions to arXiv or other preprint servers at any time." | Double-blind. Decision aims at about 9 weeks | An active OpenReview profile for every author |
| **JOSS** | **The toolkit** after release 0.2 | "There are no fees for submitting or publishing in JOSS." | A preprint is not a prior publication | Open review on GitHub | GitHub account. The repository must be public for more than six months |

Sources: [JNE about](https://publishingsupport.iopscience.iop.org/journals/journal-of-neural-engineering/about-journal-neural-engineering/), [IOP preprint policy](https://publishingsupport.iopscience.iop.org/preprint-pre-publication-policy/), [TMLR author guide](https://jmlr.org/tmlr/author-guide.html), [TMLR editorial policies](https://jmlr.org/tmlr/editorial-policies.html), [TMLR FAQ](https://jmlr.org/tmlr/faq.html), [JOSS submitting](https://joss.readthedocs.io/en/latest/submitting.html), [TNSRE in DOAJ](https://doaj.org/toc/1558-0210).

TMLR details:
- "Submissions must be PDF files generated using the TMLR LaTeX stylefile and template." Paper 1 is LaTeX, so this is a reformat, not a rewrite.
- "Submissions may be any length, but a paper's length should be justified by its content."
- The submission must be anonymous. The supplementary material must be anonymous too. A public preprint is allowed, but the submission must not link to it.
- TMLR does not take work that overlaps a paper that is published or under review at another archival, peer-reviewed venue.

JOSS detail: the [Fidetype repository](https://github.com/zhangzibo/fidetype) was made public with release 0.1.0 on 2026-11-21. If that date is the start of its public history, the six-month rule opens JOSS in **late May 2027** (our calculation; check the repository's first public date).

## Conferences

| Conference | Fit | When | Cost | Rules |
|---|---|---|---|---|
| **NeurIPS 2027 Evaluations & Datasets track** | **Preprint 1.** The track asks for work that "Provide[s] rigorous reproduction, auditing, and stress-testing of prior evaluations" | 2026 dates: abstract 2026-05-04, full paper 2026-05-06, decision 2026-09-24. **2027 dates not published**; expect about May 2027 | No submission fee (unverified). If accepted, one author must register for the main conference ("A 'Virtual Only Pass' is not sufficient") and present in person | Double-blind by default. Non-anonymous preprints "on arXiv or other online repositories" do not cause rejection. Code and data must be hosted and documented at submission. Every author needs an OpenReview profile; a profile without an institutional e-mail goes through moderation that "can take up to two weeks" |
| IEEE EMBS NER 2027 | Preprint 1 or Paper 1 as a 4-page or 6-page paper | Milan, Italy, 2027-09-07 to 09-10 (third-party listing). NER 2025 had a full-paper deadline in late May (unverified for 2027) | Registration fee; travel to Milan (unverified) | IEEE proceedings. The neural-engineering audience is the right one |
| IEEE EMBC 2027 | Short 4-page version | Usually July; deadline usually in early spring (unverified) | Registration fee and travel (unverified) | Large, broad audience. Less weight than a journal |

Sources: [E&D 2026 call](https://neurips.cc/Conferences/2026/CallForEvaluationsDatasets), [NeurIPS 2026 handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook), [NER 2025 site](https://neuro.embs.org/2025/), [NER 2027 listing](https://www.conferencelists.org/event/13th-international-ieee-embs-conference-on-neural-engineering-ner/).

> **Our take:** NeurIPS needs travel money and a registration fee if the paper is accepted. A journal (JNE subscription route, TMLR) costs nothing. If travel is not possible, use JNE for preprint 1.

## Fit per paper

| Paper | First choice | Backup | Why |
|---|---|---|---|
| Preprint 1 | bioRxiv now, then NeurIPS 2027 E&D | J Neural Eng (subscription route, free) | It is an evaluation audit across datasets. The E&D track names this type of work. JNE reaches the BCI community |
| Paper 1 | TMLR | J Neural Eng | TMLR needs no arXiv endorsement and no fee. It accepts any length. JNE already matches the abstract format |
| Toolkit | JOSS (after six months of public history) | Zenodo DOI per release now | JOSS is free and is cited as a journal paper |

## Recommended plan

| When | Step | Who |
|---|---|---|
| Now | Fix the open items of preprint 1 (Table 4, figure order, Discussion review). Then post it on bioRxiv with CC BY 4.0, category Neuroscience | Owner posts; the steps are in [SUBMIT.md](../../papers/preprint1/biorxiv/SUBMIT.md) |
| Now | Create an OpenReview profile. Without an institutional e-mail, moderation can take up to two weeks | Owner |
| Early 2027 | Reformat Paper 1 into the TMLR template, anonymize it, submit it to TMLR | Agents prepare; owner submits |
| After release 0.2 | Mint a Zenodo DOI for the release (optional) | Owner |
| About April 2027 | Watch for the NeurIPS 2027 E&D call. Make an anonymous version of preprint 1 in the NeurIPS template | Agents |
| About May 2027 | Submit preprint 1 to NeurIPS 2027 E&D. If travel is not possible, submit it to J Neural Eng instead | Owner |
| Late May 2027 or later | Submit the toolkit to JOSS when the repository has six months of public history | Owner |

Rules for every step: the owner does every registration and submission. A paper is under review at one archival venue at a time. A preprint does not count as such a venue.

## Related

- [Paper 1 plan](paper1-plan.md)
- [Decision queue](decision-queue.md)
- [Project plan](project-plan.md)
