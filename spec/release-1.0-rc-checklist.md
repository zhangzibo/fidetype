# NTS 1.0 release-candidate tag: checklist

What a git tag for an NTS 1.0 release candidate needs, and what is still open.

**Status:** Preparation only. No tag exists yet. A maintainer creates the tag after the project lead says yes. This page does not publish anything.

## 1. What the tag is

- A git tag marks one commit as "the NTS 1.0 release candidate N". The tag freezes the spec text, the proto files, the generated JSON Schema, the semantic-convention registry, the reference pages and the conformance vectors of that commit.
- It is not a package release. No workflow runs on a tag push: the package release workflow starts only by hand (see [docs/RELEASING.md](../docs/RELEASING.md)). The tag publishes nothing to PyPI, npm or crates.io.
- Proposed name: `spec-v1.0-rcN`, with N the number of the current release candidate (now `spec-v1.0-rc4`). The prefix `spec-` keeps the spec tags apart from the SDK tags (`py-v…`, `ts-v…`, `rs-v…`).
- Proposed message: `NTS 1.0 RC<N> (draft for public comment)`. Use an annotated tag (`git tag -a`).

## 2. Which release candidate

| Case | Action |
|---|---|
| The open work of section 4 changes no rule text before the tag | Tag the current document [nts-1.0-rc4.md](nts-1.0-rc4.md) (RC4 with amendments 1–7, the editorial corrections of 2026-11-30 and 2026-12-01, and the registry addition of 2026-12-01). |
| The open work changes rule text first | Publish it as a new document `nts-1.0-rc5.md` (RC4 stays unchanged as the record), then tag `spec-v1.0-rc5`. |

A rule change after the tag needs a new release candidate and a new tag. A tag is never moved.

## 3. Checks before the tag

Run each check on the commit that gets the tag. All must pass.

- [ ] The CI workflow `tests` is green on that commit (job `all-green`).
- [ ] `python tools/spec/specdocs.py --check --require-semconv`: the reference pages are up to date, and the spec text, the proto files and the registry agree.
- [ ] `python tools/semconv/semconv.py --check`: the registry agrees with the spec tables, the proto files, the JSON Schema, the three SDK validators and the vectors.
- [ ] `python tools/proto/gen_jsonschema.py --check`, and the protoc and parity steps of the CI job `proto`.
- [ ] The three SDKs give the same verdict on every golden vector and on the conformance kit (CI jobs `typescript-parity`, `rust-parity`).
- [ ] `nts-conform kit --require-level trust-ready` and `nts-conform certified --check` pass.
- [ ] The status lines agree: the header table of the spec document, [README.md](README.md) of this folder, [CHANGELOG.md](CHANGELOG.md) and the site say the same version and "draft for public comment".
- [ ] The spec changelog has an entry for the tag, with the counts (vectors, kit entries, fuzz mutants) of that commit.
- [ ] The public pages contain no internal project codes (`node tools/hygiene/wording.js --ci`) and no broken links (`node tools/hygiene/links.js --ci`).
- [ ] The project lead said yes to the tag.

## 4. Open before the tag

| Item | State | Effect on the tag |
|---|---|---|
| Data model work (the core messages and fields of section 2–4 of the spec, and their proto form) | In progress | If it changes rule text or proto fields, tag a new RC (section 2). |
| Transport bindings work (LSL, WebSocket and file bindings, section 8) | In progress | Same as above. |
| Outside review by at least two decoder groups | Waiting for outside people (blocked externally) | Needed for 1.0 Stable, not for an RC tag. Until then the claim stays "conformant to NTS 1.0 RC<N> (draft)". |
| Behaviour rules that a stream validator cannot check (Appendix C.2 of the spec: no-signal gates, consumer and network behaviour, SHOULD rules without a check, trust-layer scenarios, audit rules, evaluation reporting) | Open, listed in the spec | Known limits of the conformance suite. They do not block an RC tag. |
| Keys for the planned namespaces `eeg` and `fnirs` | Open (needs a real producer and a proposal) | Does not block an RC tag. The namespaces stay reserved. |
| Meaning of the `control` field `id` (it had no defined meaning) | **Closed** by the editorial correction of 2026-12-01 (7.4.3; section 1.6): an optional label that the producer sets; not unique; not a revision handle; no relation to `control_enable`; a control decision names its input by `tick` and the SHA-256, not by `id`. It writes down what the proto file, the JSON Schema, the three SDKs and the vectors already do (only the type is checked) | None: no rule text changed, so RC4 stays the document to tag. A uniqueness rule (as for `hypothesis` and `intent`) would be a new reject check: a normative change for a later version, through a FEP |
| `input` keys of the hypothesis route (`is_final`, `t_start`, `t_end`, `stream_id`) that a reference trust layer wrote but the registry did not list | **Closed** by the registry addition of 2026-12-01 (table 6.1.1; section 1.6): optional Development keys. Audit data (TD-13), so no verdict changed. | None. |
| Commit-extent keys on `trust_decision` (`complete`, `n_words_committed`, `n_words_top1`): the reference text trust layer writes them on a prefix `COMMIT` (only the first words of the sentence are committed), and apps read them to show a partial sentence. They are top-level decision keys, not `input` keys, so today they are custom keys ("Other keys are allowed", 6.1; EXT-2) with no registered name or type | **Done in RC5 (2026-12-18).** Option (A): [FEP-0013](feps/0013-commit-extent.md) is accepted. [nts-1.0-rc5.md](nts-1.0-rc5.md) adds the three fields to the 6.1 table as optional text-profile fields. The three validators check the types (TD-F2, GEN-11), with vectors F67 … F76. New rule TD-16: a consumer acts only on the first `n_words_committed` words of `shown[0]` and withholds the text without a valid count. *Earlier text:* **Open. Needs a decision.** Options: **(A)** add them to the field table of 6.1 as optional fields. Then GEN-11 applies: the three validators must check the types, which needs reject vectors and SDK changes, and a wrong-typed value that is valid today becomes invalid. That is a normative change: a new release candidate (RC5) or a FEP amendment with vectors. **(B)** a new informative table of conventions for other `trust_decision` keys (a new registry container, validator `none`, audit data like 6.1.1). No verdict changes, but the text must say that GEN-11 does not apply to that table, and that sentence is itself a rule change. **(C)** keep them as custom keys and describe them only in the SDK documentation. No spec change; other implementations may pick other names. Note: `complete` is safety-relevant (an app must not show a prefix as a whole sentence), so audit-only status (TD-13) may not fit; that favours (A). | RC5 needs its own tag `spec-v1.0-rc5` (section 2). A tag needs a separate owner decision. |
| Proto files and JSON Schema | [Schema authority for 1.0](proto/README.md#schema-authority-for-10) | Decided 2026-12-17. Both stay informative through 1.0 Stable. The written specification governs conformance. |

## 5. Commands (after the yes)

```bash
git checkout main && git pull --ff-only
python tools/spec/specdocs.py --check --require-semconv
git tag -a spec-v1.0-rc4 -m "NTS 1.0 RC4 (draft for public comment)"
git push origin spec-v1.0-rc4
```

After the push, add the tag name to the spec changelog entry, and link the tag from the status line of [README.md](README.md).
