# Five-manual Qwen implementation report

Completed: 19 November 2026. Final pipeline version: `five-manual-qwen-4`; ingestion version: `five-manual-ingestion-4`.

## Scope and preservation

All new source, indexes, logs, temporary files and validation outputs are under `multi_manual_qwen/`. The original Toyota application, Granite application and previous experiment outputs were preserved. The new Gradio application runs separately on `127.0.0.1:7862`; the originals remain on ports 7860 and 7861.

The final integrity comparison checked 772 protected source/report files against the saved baseline and found zero differences: [integrity record](integrity-20261119T105025Z.json). This covers the enumerated files, not every transient log, cache or external service state. Original source/report files were not deliberately edited. Existing Ollama was used without stopping or reconfiguring the service. New requests share its inference capacity with the original Qwen application.

No packages, new models, OCR, vision model, vector database, additional LLM, agents or orchestration framework were introduced. Existing local model snapshots are read from the prior experiment cache. No original notebook or historical notebook-editing script is executed.

## Stage 1: registry and ingestion

[manuals.json](../manuals.json) assigns stable document IDs and records names, vehicle/model/year where established, aliases, extraction profiles and scope. BMW's model remains unspecified because its PDF is a general driver-assistance guide. Porsche's year remains unspecified. Mustang means Mustang Mach-E, not a combustion-engine Mustang.

| Manual | PDF pages | Indexed units | Table records included |
| --- | ---: | ---: | ---: |
| Toyota Land Cruiser driving-support excerpt | 30 | 199 | 20 |
| BMW driver-assistance guide | 28 | 68 | 0 |
| Ford Bronco quick reference | 28 | 137 | 22 |
| Ford Mustang Mach-E quick reference | 28 | 95 | 0 |
| Porsche Cayenne quick start | 21 | 97 | 14 |
| Total | 135 | 596 | 56 |

Unit counts include table rows and paragraphs; they are not directly comparable with naive paragraph counts. Toyota's 179 original paragraph units are retained, with 20 additional table records. The final corpus is [ingestion-20261118T134222Z.json](../results/ingestion-20261118T134222Z.json), SHA-256 fingerprint `c8ad162600af1360db00a45f555c750148948582a87dddc4f3bd1c7fd70c654c`.

[ingest.py](../ingest.py) preserves the Toyota extraction profile. Other profiles inspect text geometry and font information, infer up to three column starts, assign fragments to columns before merging, and group nearby text beneath headings. An initial implementation merged inline fragments across columns; assigning the fragments first corrected the checked Bronco cases. Short meaningful instructions no longer depend on a 70-character minimum. Nearby conditions, warnings and instructions are grouped, with conservative length splitting. Recognized equipment footnotes are retained. Units carry manual ID, vehicle, section, PDF page(s), bounding-box information and source-file hash.

Detected table cells are read from their PDF rectangles, rather than trusting table extraction that joined words incorrectly. Rows retain headers and values. Bronco's merged drive-mode columns need an explicit geometry-based table profile; marked footnotes are retained without interpreting blank cells as unavailable. Porsche wiper table rows retain positions 1, 2/3/4, 5 and the rear-wiper A-button instruction.

Known BMW missing button symbols are flagged as image dependent. This is a targeted safeguard, not general diagram interpretation. Uncertain headings remain `Unclassified`; no hidden visual information is invented.

[Stage 1 report](stage1-20261118T134222Z.json): **19/19 checks passed**, including Toyota paragraph preservation, Porsche wipers, selected Bronco/Mach-E reading-order checks, Bronco table relationships and the BMW missing-symbol flag. This is sampled validation, not an audit of every page or table. Earlier failed reports remain available.

## Stage 2: shared retrieval

[retrieval.py](../retrieval.py), `SharedIndex`, retains normalized `all-MiniLM-L6-v2` embeddings, BM25, RRF with rank constant 60, and the existing `ms-marco-MiniLM-L-6-v2` cross-encoder. Metadata is included in indexed text. All five manuals receive semantic and lexical scores for manual questions; small talk bypasses retrieval. Explicit vehicle names restrict which scored documents supply the answer. Unspecified questions search across all five without another LLM call.

`resolve()` uses vehicle aliases, simple comparison patterns and the previous user turn for follow-ups. This remains lightweight and can misinterpret ambiguous or long conversations. 'Ford' alone does not identify one of the two Ford guides.

Candidate selection allocates up to 12 candidates for one named manual, or four per manual for multi-document questions before reranking. Final evidence is balanced by round-robin document selection, with relevance gates, duplicate suppression and bounded text budgets: up to five passages/5,000 text characters for one manual or ten passages/6,500 characters across manuals. Whole units are omitted rather than cut mid-rule. Omissions are recorded and disclosed. A low-scoring manual can be excluded, and Qwen must still decide whether its passages answer the question; coverage is not forced.

The gates are heuristics, not calibrated relevance guarantees. They can exclude useful evidence. A unique named-section filter initially excluded Bronco page 8 because a numbered heading differed from its continuation; canonicalizing the leading heading number corrected that case.

[Stage 2/3 report](stage2-3-20261118T134542Z.json): **21/21 checks passed**: eight target retrieval checks, eight all-manual scoring checks, a cross-manual source-ID rejection check and four Toyota saved-draft replays. Targets include Porsche wipers, Mach-E apps, Bronco stabilizer/table facts, BMW trailer prerequisites, Toyota conditions and the Bronco/Mach-E comparison.

## Stage 3: selection, generation, verification and citations

[pipeline.py](../pipeline.py), `Pipeline.ask()`, keeps Qwen2.5:3b and the normal two-call flow: evidence selection followed by answer generation. Ollama settings are temperature 0, context 4,096, six threads and batch 128. Output caps are 640 selection tokens and 900 generation tokens to accommodate multiple manuals. PyTorch uses four threads. These are configuration facts, not new optimization findings.

JSON schemas use objects keyed by stable manual ID. Each passage has an evidence ID associated with verified corpus metadata. Python rejects unknown, duplicate and cross-manual source IDs. Each generated manual answer is checked against selected evidence from that same manual. Citations are rendered by Python from validated manual name and PDF page, not invented by Qwen. Multi-manual answers have separate vehicle headings and source lists.

[verification.py](../verification.py) retains the existing NLI model and inherited policy through [legacy_rules.py](../legacy_rules.py). It adds manual isolation, unknown-number and technical-acronym guards, targeted missing-symbol refusal, checks for loss of requested numeric detail, and a check for recognized starred equipment qualifications. These are conservative rules, not comprehensive semantic proofs.

The inherited sentence splitter now protects `ft.` and `in.` and retains short imperatives such as 'Press the A button.' Numeric and conditional recovery can restore source text when a draft is wrong or the verifier rejects it. For comparisons where NLI rejects every generated sentence, the final version displays the selected primary source verbatim, explicitly labeled **Source excerpt (draft could not be verified)**. This preserves the source conditions without relabeling the rejected draft as reliable synthesis; it does not guarantee that the chosen excerpt completely answers the comparison.

Retrieval and successful-answer caches are bounded to 128 entries. Answer keys include resolved question/scope, corpus fingerprint, model digest, pipeline version, prompt hash and model options. Refusals are intentionally not answer-cached. Startup checks the PDFs against the ingested hashes. Embeddings are persisted with the corpus fingerprint. No full tokenizer-based prompt preflight is implemented: the byte budget and returned token checks reduce oversized-request risk but do not prove the runtime never truncates an input.

## Stage 4: actual failures, corrections and results

The first five live questions produced four false refusals and one appropriate BMW abstention. The initial support-first selector design was too conservative on the checked questions. A reason-first revision identified support but produced repeated manual entries, correctly rejected by Python. The document-keyed schema removed that structural ambiguity in the targeted reruns. These observations support the specific correction; they do not establish a universal causal model of Qwen behavior.

All initial and intermediate records remain in `results/`, and all earlier reports remain here. Only failed/affected cases were rerun. There was no full long benchmark.

| Targeted live question | Recorded elapsed time | Raw draft and final handling |
| --- | ---: | --- |
| Toyota accelerator during Traffic Jam Assist | 19.48 s | Raw draft incorrectly said normal acceleration was unavailable. Verification rejected that claim and recovered normal acceleration plus cancellation at approximately 6 mph (10 km/h) or more, PDF 28. |
| Toyota LTA lane width | 19.95 s | Raw draft gave 10-13 ft. (3-4 m). NLI rejected its vehicle-specific paraphrase; source recovery retained both units and PDF 15. |
| Porsche automatic front wiping | 18.79 s | Raw draft included lever position 1. NLI rejected its introductory paraphrase; table recovery retained the instruction and PDF 11. Accepted explanatory sentences are not independent proof of every semantic claim. |
| Bronco versus Mach-E traction control | 40.65 s | Raw drafts included omissions/generalizations and unsupported Bronco details. Verification removed unsupported sentences but initially reduced Mach-E to an incomplete statement. Final postprocessing replay now preserves the selected Mach-E source paragraph, including the sliding and mud/snow conditions, with an excerpt label; Bronco remains a brief supported summary. |

Live records: [accelerator](../results/question-20261119T104312Z-cf9eb7.json), [lane width](../results/question-20261119T104358Z-34efaf.json), [Porsche](../results/question-20261119T104417Z-f45d5f.json), [comparison](../results/question-20261119T104458Z-fa8bb3.json). They preserve requests, raw model outputs, selected passages, token/timing data, NLI decisions and final answers.

These are single end-to-end observations from version 3, not repeated performance estimates or statistical accuracy scores. Version 4 changes the comparison fallback/rendering and was checked by replaying saved drafts without new Qwen inference. No final-version end-to-end latency claim is made. The initial comparison record contains a 74,798.77-second overnight outlier; its cause was not established and it must not be interpreted as typical model latency. A stalled owned validation process was stopped after verifying its identity; no application or unrelated process was stopped.

The initial cache test selected a refusal, which is deliberately not cached. Corrected tests reused successful answers and confirmed identical output with zero additional inference calls: [accelerator repair](stage4-targeted-repair-20261119T104312Z.json), [remaining targeted repairs](stage4-targeted-repair-20261119T104458Z.json).

[Final saved-draft checks](final-saved-draft-replays-20261119T104730Z.json): **7/7 passed**, covering four answerable saved cases, complete selected Mach-E excerpt conditions, BMW guessed-button rejection and Porsche's short A-button instruction. BMW's live abstention comes from the initial version; its final safeguard was tested deterministically, not through another live Qwen request.

Toyota regression evidence is bounded: original 179 paragraphs retained; saved R02, N19 and N28 final answers reproduced; K04 retains imperial and metric units; two new Toyota live questions recovered the checked facts. This does not prove every original UI behavior, overview shortcut or answer is identical. The new retriever does not reproduce all original Toyota-specific overview/intro shortcuts.

[UI checks](ui-checks-20261119T104531Z.json): **4/4 passed** using a fake backend, preserving floating-interface elements, one callback with escaped content, reset and minimize/open. These are component/callback checks, not a browser pixel comparison. The live root and configuration endpoints return HTTP 200. The original Qwen/Granite root endpoints, Ollama tags endpoint and Granite runtime health endpoint also return HTTP 200. Health requests do not perform model inference.

## Remaining limitations and unsupported behavior

- Text-only ingestion cannot recover pictograms, diagram arrows or other image-only relationships. BMW missing-symbol detection is incomplete by design. The interface must not be used as proof that an image-dependent control does not exist.
- Layout, heading, warning and table handling are heuristics validated on selected examples. There is no cross-page paragraph stitching. Some multi-page conditions or undetected tables can remain fragmented.
- Conditions, equipment qualifications and units are better preserved in checked cases, but semantic completeness is not guaranteed. Numeric membership checks cannot prove that the right number is attached to the right condition.
- NLI still falsely rejects valid paraphrases and can accept incomplete or overgeneralized statements. An automated `verified` status means implementation checks passed, not independently verified accuracy. Raw and final outputs must remain distinct.
- Balanced retrieval limits document dominance but can still miss relevant passages. Generic or broad five-way comparisons can exceed the evidence budget. Missing evidence is not a negative capability finding.
- Follow-up and vehicle routing use simple rules. BMW availability varies by model/equipment; the supplied excerpts cannot establish all vehicle capabilities.
- CPU model generation remains the main observed delay. The 596 x 384 float32 embedding values occupy approximately 0.87 MiB; this is array-size arithmetic, not total RAM measurement. No new controlled RAM/CPU/concurrency benchmark was performed. One active request and queue size eight bound this UI; sharing Ollama can still create contention with the original app.
- Successful-answer caches are process-local and reset on restart. Existing local snapshot paths and Desktop PDFs are runtime dependencies.
- Localhost binding and escaped chat content are useful boundaries, not a security assessment. Prompt-injection resistance, authentication, retention, deployment hardening and production load remain unvalidated. Recorded questions, history and source excerpts are stored locally in results.

## Recommendation

Use the new localhost interface for a limited reviewed pilot with these five guides. The requested architecture is retained and the targeted ingestion/retrieval/answer failures have concrete evidence and bounded corrections. Do not describe this as complete five-manual accuracy, a full Toyota non-regression guarantee or a production-ready release. No broader benchmark, integration into the original application or further model change was performed.
