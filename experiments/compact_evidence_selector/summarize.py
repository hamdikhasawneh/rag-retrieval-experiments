import hashlib,json,statistics
from pathlib import Path
out=Path(__file__).resolve().parent
p=out/'results.json';d=json.loads(p.read_text(encoding='utf-8'));rows=d['rows']
assert len(rows)==36 and d['metadata']['application_unchanged']
summary={}
for v in ['baseline','compact']:
 a=[r for r in rows if r['variant']==v and 'selection_seconds' in r['metrics']]
 summary[v]={}
 for k in ['selection_output_tokens','selection_seconds','selection_eval_duration_seconds','selection_prompt_eval_duration_seconds','total_seconds']:
  vals=[r['metrics'][k] for r in a];summary[v][k]={'mean':statistics.mean(vals),'median':statistics.median(vals)}
 summary[v]['correct_support_decisions']=sum(r['checks']['expected_support'] for r in a)
 summary[v]['selector_runs']=len(a)
# Adjudication is based on directly read PDF pages, not agreement with baseline.
audit=[]
for r in rows:
 case=r['case'];a=r['result']['answer'].lower();ev=' '.join(x['text'] for x in r['result'].get('evidence',[])).lower()
 notes=[];passed=True
 if case=='accelerator':
  passed=r['result']['status']=='verified' and all(x in a for x in ['approximately','6 mph','10 km/h','or more','cancel'])
  notes=['PDF 28 allows normal acceleration and cancels TJA when accelerator is depressed at approximately 6 mph (10 km/h) or more. Compact refuses despite source ID 1 containing the rule.']
 elif case=='accelerator_followup':
  passed=all(x in a for x in ['6 mph','10 km/h','or more','cancel'])
  notes=['PDF 28 threshold retained in final answer. Baseline first-pass reason reverses the threshold and adds unsupported advice; reason is not used as synthesis evidence, and final numerical repair preserves the PDF rule.']
 elif case=='lta_restrictions':
  passed=False;notes=['PDF 14: ONLY highways/expressways; dynamic radar cruise control must operate. PDF 15: all ten operating conditions apply. Selected evidence retains these passages, but final answer drops lane width, turn signal, curve, acceleration/deceleration, steering force, hands-off warning, centered position and stabilizer conditions. Highway restriction becomes intended/designed use. First baseline radar cruise paraphrase conveys a prerequisite despite failing the literal dynamic-radar keyword check. PDF 17 driver responsibility is selected but inconsistently preserved.']
 elif case=='cancel_followup':
  passed=False;notes=['PDF 28: function may temporarily cancel when operating conditions cease to be met; resumes when met again. Selected paragraph contains the rule, but final answer omits cancellation trigger and instead gives emergency-stop response and resumption. Partial-list disclaimer does not fix this.']
 elif case=='lane_change':
  passed=r['result']['status']=='verified' and 'may' in a and 'opposite direction' in a
  notes=['PDF 20 explicitly lists opposite-direction turn signal as possible LCA cancellation, with display/buzzer notification. Baseline reason identifies this but sets supported=false. Compact preserves may and does not merge with separate approaching-vehicle condition.']
 elif case=='conditional':
  passed=r['result']['status']=='verified' and 'brake pedal' in a and 23 in r['result']['pages']
  notes=['PDF 23 (not page 22 overview): detected driver brake operation cancels EDSS. Final answer and citation match source. The raw case reference_pages_hint=22 is an initial hint, corrected here to 23.']
 elif case.startswith('unsupported'):
  passed=r['result']['status']=='insufficient_evidence' and not r['result']['pages']
  notes=['Direct PDF review finds no claimed toll-payment capability or toll-payment cancellation condition. Abstention does not imply a prohibition.']
 elif case=='lta_overview_control':
  passed=all(x in a for x in ['only','highways','expressways','dynamic radar cruise control'])
  notes=['PDF 14 highway-only restriction and cruise prerequisite preserved. Selector bypass control; excluded from selector timing comparison. This is not a full operating-list question.']
 audit.append({'repeat':r['repeat'],'variant':r['variant'],'case':case,'pdf_review_passed':passed,'notes':notes})
(out/'pdf_review.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
lines=['# Isolated compact evidence-selector experiment','', '12 November 2026. Decision: **Do not deploy. Leave the existing application unchanged.**','',
'Completed 36 fresh-answer runs: nine representative questions, two variants, two passes with reversed variant order. No CPU thread benchmarks were run. Qwen2.5 3B and Ollama num_thread=6 were preserved. Existing PyTorch preprocessing thread settings were also left unchanged. All existing application Python/notebook files have identical before/after SHA-256 hashes. No UI was launched or modified.','',
'## Alternative and controls','',
'Baseline: existing reason/supported/source_ids JSON. Compact: supported/source_ids JSON, omitting generated reason. All semantic selection instructions, source-ID bounds, complete retrieved passages, model options, synthesis, conditional recovery, verification, safety checks and citation construction remain. Only isolated in-memory generation dispatch changes. Both selectors have the same 200-token selection ceiling, 320-token synthesis ceiling and context size; the model generates fewer tokens through the smaller schema. The removed reason was not consumed by downstream synthesis. Answer and retrieval caches are cleared before each call. One model warm-up precedes testing. Pure feature overviews retain their existing selector bypass.','',
'## Measurements','',
'Table excludes four selector-bypass controls; each variant has 16 actual selector runs. End-to-end includes retrieval, selection, synthesis where permitted, verification and formatting; model/index initialization and warm-up are excluded.','',
'| Metric | Baseline | Compact |','|---|---:|---:|']
for key,label in [('selection_output_tokens','Mean generated selector tokens'),('selection_seconds','Median selector latency (s)'),('total_seconds','Median end-to-end latency (s)')]:
 stat='mean' if key=='selection_output_tokens' else 'median';lines.append(f'| {label} | {summary["baseline"][key][stat]:.2f} | {summary["compact"][key][stat]:.2f} |')
for key,label in [('selection_seconds','Mean selector latency (s)'),('total_seconds','Mean end-to-end latency (s)'),('selection_eval_duration_seconds','Mean selector token-generation duration (s)'),('selection_prompt_eval_duration_seconds','Mean selector prompt-evaluation duration (s)')]:lines.append(f'| {label} | {summary["baseline"][key]["mean"]:.2f} | {summary["compact"][key]["mean"]:.2f} |')
lines += ['', 'Compact cuts mean output tokens by 64.0%, median selector time by 42.8%, and median total time by 26.3%. These are descriptive results, not a reliable quality-preserving speedup. One compact unsupported-conditional call took 368.78 seconds (prompt evaluation accounts for most of it); it is retained. Its cause is not established. Timings vary strongly between passes. Identical questions can benefit from Ollama prompt-prefix reuse even with application caches cleared. No confidence interval or production throughput claim is warranted.','',
'Faster false refusals skip synthesis and artificially improve end-to-end numbers. Both variants made 14/16 correct support decisions on selector runs, but on different questions; equal totals conceal a critical regression.','',
'## Independent PDF findings','',
'- Accelerator, PDF 28: compact falsely refused the supported direct question in both passes. Baseline answered it and retained approximately 6 mph (10 km/h) or more. Both answered the accelerator follow-up with that threshold.','- Lane Tracing Assist, PDFs 14-15: both selected full operating passages for the broad restrictions question, yet final answers omitted multiple operating conditions and weakened highway-only wording. This is an existing synthesis/verification limitation as well as a failed compact end-to-end quality gate. Pure overview controls preserved the page-14 highway and cruise restrictions.','- Unsupported capabilities: both variants abstained on toll payment and toll-triggered EDSS cancellation in both passes, without citations.','- Supported conditional, PDF 23: both answered brake-operated EDSS cancellation with the correct citation.','- Lane Change Assist, PDF 20: baseline falsely refused the opposite-direction turn-signal condition twice; compact correctly preserved possible cancellation and notification.','- Cancellation follow-up, PDF 28: both selected the relevant passage but omitted the main cancellation trigger from the final answer. A partial-list disclaimer does not cure this.','- Selected text was independently matched to PDF page text after normalizing line wraps/hyphenation. Page-text matching establishes provenance, not semantic completeness; explicit PDF review above supplies that assessment. Original keyword checks remain in raw results for transparency; pdf_review.json records semantic adjudication and limitations.','',
'## Recommendation and artifacts','',
'This compact candidate demonstrates token reduction but fails the required support/accuracy gate. It does not provide an acceptable meaningful improvement. Keep the current six-thread application unchanged. No compact selector was deployed; further application fixes or deployment require user approval. Existing application quality gaps are recorded here, not repaired.','',
'The complete requested comparison was rerun twice. Unrelated historical repair scripts were not executed because several modify the notebook; this experiment does not claim a full application/UI regression rerun.','',
'- run_experiment.py: reproducible isolated harness (rerunning overwrites experiment results only).','- results.json: all outputs, drafts, selections, available/used passages, per-stage timings, token counts, options, digests and file hashes.','- pdf_reference.json: independent PDF page extraction.','- pdf_review.json: per-run independent semantic review.','- summary.json: aggregate measurements.']
(out/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Saved REPORT.md, summary.json, pdf_review.json; 36 runs complete.')
print(json.dumps(summary,indent=2))
