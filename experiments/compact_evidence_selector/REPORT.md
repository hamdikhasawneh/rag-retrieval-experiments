# Isolated compact evidence-selector experiment

12 November 2026. Decision: **Do not deploy. Leave the existing application unchanged.**

Completed 36 fresh-answer runs: nine representative questions, two variants, two passes with reversed variant order. No CPU thread benchmarks were run. Qwen2.5 3B and Ollama num_thread=6 were preserved. Existing PyTorch preprocessing thread settings were also left unchanged. All existing application Python/notebook files have identical before/after SHA-256 hashes. No UI was launched or modified.

## Alternative and controls

Baseline: existing reason/supported/source_ids JSON. Compact: supported/source_ids JSON, omitting generated reason. All semantic selection instructions, source-ID bounds, complete retrieved passages, model options, synthesis, conditional recovery, verification, safety checks and citation construction remain. Only isolated in-memory generation dispatch changes. Both selectors have the same 200-token selection ceiling, 320-token synthesis ceiling and context size; the model generates fewer tokens through the smaller schema. The removed reason was not consumed by downstream synthesis. Answer and retrieval caches are cleared before each call. One model warm-up precedes testing. Pure feature overviews retain their existing selector bypass.

## Measurements

Table excludes four selector-bypass controls; each variant has 16 actual selector runs. End-to-end includes retrieval, selection, synthesis where permitted, verification and formatting; model/index initialization and warm-up are excluded.

| Metric | Baseline | Compact |
|---|---:|---:|
| Mean generated selector tokens | 71.44 | 25.75 |
| Median selector latency (s) | 16.32 | 9.33 |
| Median end-to-end latency (s) | 23.28 | 17.16 |
| Mean selector latency (s) | 15.51 | 32.47 |
| Mean end-to-end latency (s) | 27.77 | 43.83 |
| Mean selector token-generation duration (s) | 8.38 | 2.91 |
| Mean selector prompt-evaluation duration (s) | 7.08 | 29.49 |

Compact cuts mean output tokens by 64.0%, median selector time by 42.8%, and median total time by 26.3%. These are descriptive results, not a reliable quality-preserving speedup. One compact unsupported-conditional call took 368.78 seconds (prompt evaluation accounts for most of it); it is retained. Its cause is not established. Timings vary strongly between passes. Identical questions can benefit from Ollama prompt-prefix reuse even with application caches cleared. No confidence interval or production throughput claim is warranted.

Faster false refusals skip synthesis and artificially improve end-to-end numbers. Both variants made 14/16 correct support decisions on selector runs, but on different questions; equal totals conceal a critical regression.

## Independent PDF findings

- Accelerator, PDF 28: compact falsely refused the supported direct question in both passes. Baseline answered it and retained approximately 6 mph (10 km/h) or more. Both answered the accelerator follow-up with that threshold.
- Lane Tracing Assist, PDFs 14-15: both selected full operating passages for the broad restrictions question, yet final answers omitted multiple operating conditions and weakened highway-only wording. This is an existing synthesis/verification limitation as well as a failed compact end-to-end quality gate. Pure overview controls preserved the page-14 highway and cruise restrictions.
- Unsupported capabilities: both variants abstained on toll payment and toll-triggered EDSS cancellation in both passes, without citations.
- Supported conditional, PDF 23: both answered brake-operated EDSS cancellation with the correct citation.
- Lane Change Assist, PDF 20: baseline falsely refused the opposite-direction turn-signal condition twice; compact correctly preserved possible cancellation and notification.
- Cancellation follow-up, PDF 28: both selected the relevant passage but omitted the main cancellation trigger from the final answer. A partial-list disclaimer does not cure this.
- Selected text was independently matched to PDF page text after normalizing line wraps/hyphenation. Page-text matching establishes provenance, not semantic completeness; explicit PDF review above supplies that assessment. Original keyword checks remain in raw results for transparency; pdf_review.json records semantic adjudication and limitations.

## Recommendation and artifacts

This compact candidate demonstrates token reduction but fails the required support/accuracy gate. It does not provide an acceptable meaningful improvement. Keep the current six-thread application unchanged. No compact selector was deployed; further application fixes or deployment require user approval. Existing application quality gaps are recorded here, not repaired.

The complete requested comparison was rerun twice. Unrelated historical repair scripts were not executed because several modify the notebook; this experiment does not claim a full application/UI regression rerun.

- run_experiment.py: reproducible isolated harness (rerunning overwrites experiment results only).
- results.json: all outputs, drafts, selections, available/used passages, per-stage timings, token counts, options, digests and file hashes.
- pdf_reference.json: independent PDF page extraction.
- pdf_review.json: per-run independent semantic review.
- summary.json: aggregate measurements.
