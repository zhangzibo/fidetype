> **Internal: submission sheet for the owner. Not needed to use Fidetype.**

# Preprint 1: bioRxiv submission sheet

Use this sheet to fill the bioRxiv form. Copy each value exactly. Venue research and the verified bioRxiv rules: [publishing venues](../../../wiki/questions/publishing-venues.md).

Only the owner registers, submits and answers e-mail from bioRxiv. Agents never do this.

## Files in this folder

| File | What it is |
|---|---|
| `preprint1-biorxiv.pdf` | **Upload this file** as the manuscript. 9 A4 pages, Fig. 2-4 in the text |
| `build_pdf.py` | Rebuilds the PDF from `../manuscript.md` and `../figures/*.png` (Edge headless print) |
| `SUBMIT.md` | This sheet |

Rebuild after any change to the manuscript (repo root):

```powershell
.venv\Scripts\python.exe -I papers\preprint1\biorxiv\build_pdf.py
```

The build does not change `manuscript.md`. In the build input only, it removes the internal banner, the words "Draft v0", the Discussion draft marker, the `[CHECK: ...]` note and the Table 4 placeholder. It replaces the Table 1 placeholder with a short caption. It turns repository links into GitHub links pinned to the current commit, so **commit first, then build**.

## Before you submit: fix these in manuscript.md

A posted preprint cannot be removed, only withdrawn with a label. So fix these first, then rebuild.

| # | Item | Where |
|---|---|---|
| 1 | The Discussion is marked "Draft. To be reviewed before release." Review it. | section 5 |
| 2 | Table 4 (published controls per work) is only a placeholder. The build drops it. Write it, or drop the reference to it. | section 2 |
| 3 | Figure order: there is no Fig. 1, and Fig. 3 comes before Fig. 2 in the text. Renumber (or add Fig. 1). | sections 4.1, 4.2 |
| 4 | Tables S6 and S13 sit in the main text, but there is no supplement. Rename them, or move them to a supplement file. The LM-tier and condition tables have no number. | sections 3, 4 |
| 5 | Card et al. 2024: page numbers still carry a `[CHECK]` note. | References |
| 6 | Two references are Meta FAIR manuscripts without a DOI or URL (Banville 2026, Careil 2026). Add a link or "unpublished manuscript". | References |
| 7 | Optional: add short "Competing interests", "Funding" and "Ethics" sections to the PDF with the text below. The form asks for them anyway. | end of paper |

Check after the rebuild: the PDF must contain no internal task codes, no local paths and no e-mail addresses. Command (Git Bash): `pdftotext -enc UTF-8 papers/preprint1/biorxiv/preprint1-biorxiv.pdf - | grep -n -E "P1[0-9]-|D-[0-9]|gap|@|Users"` must print nothing.

## Step by step

### 1. Account

1. Open https://www.biorxiv.org and choose **Submit**. Create an account with your own e-mail address. bioRxiv uses it for contact; it is not printed on the preprint.
2. Affiliation: `Independent researcher`. The registration asks for an affiliation. bioRxiv uses it as a contact point for misconduct concerns. We found no rule against independent researchers, but the official pages do not say so directly.
3. ORCID (optional, recommended): link your ORCID iD if you have one. It helps with author identity when there is no institution.

### 2. Manuscript type and subject

- Article type: `New Results` (if the form asks).
- Subject area: `Neuroscience`.
- Is the paper under review at a journal? `No`. (Do not choose a direct journal transfer now.)

### 3. Title (one line)

```
How much of a brain-to-text score needs no signal? A no-brain audit of six decoders
```

### 4. Authors

The owner fills in the author field: full name as it should appear, affiliation `Independent researcher`, country, and the contact e-mail (the form keeps it private to bioRxiv). The PDF byline already reads "Zibo Zhang, Independent researcher". If you want a different name form, change `AUTHOR` in `build_pdf.py` and rebuild.

### 5. Abstract (plain text)

```
Brain- and body-to-text decoders now pass their output through language models (LMs). An LM can write fluent text that a character or word score rewards, even when the signal carries little. Published decoders rarely report how much of their score remains when the signal is removed. Here we apply one pre-registered protocol to six decoders across five signal types: two speech implants, a handwriting implant, facial electromyography (EMG), wrist EMG and magnetoencephalography (MEG) typing. We replace the signal with zeros or with noise, once at the trial's own duration and once at another trial's duration. Then we measure the share of the character-accuracy score above chance that remains, at four LM levels from none to an LLM rescorer. The pre-registered pooled test did not show that the LM stages raise this share: the pooled change Δ was +0.017 (one-sided 95 % lower bound −0.020; two-sided interval −0.031 to 0.064; five data sets), and only MEG typing passed its own test (Δ +0.065, Holm p = 0.027). With the LLM rescorer, a material share remained without signal on two data sets, facial EMG (0.448) and the T12 speech implant (0.132); on facial EMG the share was the same without any LM (0.452) and came mostly from the trial duration. Without signal, the output had the right word for 0.000 to 0.094 of reference words, and on no data set was this rate above the rate for an unrelated sentence. We release the audit as an open tool, fidetype audit no-brain, so any decoder can report this share next to its score.
```

If the form does not take Greek letters or the minus sign, write `Delta` and `-`.

### 6. Upload

- Manuscript: `preprint1-biorxiv.pdf` (one PDF, figures included).
- Supplementary files: none.

### 7. Licence

Choose **CC BY 4.0** (Creative Commons Attribution). Reasons:
- Journals and NeurIPS accept a CC BY preprint. IOP (J Neural Eng) only forbids an exclusive licence; CC BY is not exclusive.
- bioRxiv lets you change a licence later only toward a less restrictive one. CC BY is the most open choice except CC0.
- The code is Apache-2.0, so CC BY for the text matches it.

### 8. Declarations (copy into the form fields)

**Competing interests:**

```
The author declares no competing interests.
```

**Funding:**

```
This work received no specific funding.
```

**Data and code availability:**

```
The audit tool (fidetype audit no-brain), the data-set adapters, the frozen analysis harness and the pre-registration are open source (Apache-2.0) at https://github.com/zhangzibo/fidetype. The aggregate audit results (counts and scores only; no text, signals or model weights) are in experiments/2026-12-13-preprint1-lm-share-audit/results/ of that repository, and papers/preprint1/make_figures.py makes every figure and table from them. All six data sets are public and are used under their own licences: Brain-to-Text '25 (Dryad doi:10.5061/dryad.dncjsxm85, CC0), T12 speech (Dryad doi:10.5061/dryad.x69p8czpq, CC0), T5 handwriting (Dryad doi:10.5061/dryad.wh70rxwmv, CC0), Gaddy and Klein silent speech (Zenodo record 4064409, CC BY 4.0), emg2qwerty (CC BY-NC-SA 4.0) and the Brain2Qwerty MEG typing data (CC BY-NC 4.0). No data are redistributed.
```

**Ethics / human participants** (if the form asks whether the study involves human participants, approvals or consent):

```
This study is a secondary analysis of public, de-identified data sets only. The author recorded no new data and had no contact with participants. Each data set was collected by its original authors under their own ethics approvals and informed consent, as described in the original publications, and is shared under the licence listed in the data availability statement. No additional ethics approval was required for this reanalysis.
```

Do not tick a box that claims our own IRB approval. If the form insists on an approval for "human subjects research", choose the option for public or de-identified secondary data (wording varies).

### 9. Check the preview and approve

bioRxiv makes a preview PDF. Check: title, author, abstract, all 9 pages, the three figures, the links. Approve. Screening usually takes 24 to 48 hours. Then bioRxiv assigns a DOI.

## After posting

- Do not post the same paper to arXiv. bioRxiv will not post a paper that is already on another preprint server; one DOI is enough.
- Next venue: NeurIPS 2027 Evaluations & Datasets track (expected about May 2027), or J Neural Eng. A preprint does not block either. See [publishing venues](../../../wiki/questions/publishing-venues.md).
- Tell the agents the DOI, so they can add it to the README, `CITATION.cff` and the wiki.
