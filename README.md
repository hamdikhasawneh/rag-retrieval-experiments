# RAG Retrieval Experiments

The retrieval and document-processing work that the later RAG engine is built on. It covers PDF text extraction, layout-aware processing, sentence- and paragraph-based chunking, dense embeddings, BM25 keyword search, reciprocal rank fusion, cross-encoder reranking and evidence selection. It starts from a single Toyota manual in a notebook and ends with a five-manual, layout-aware ingestion and hybrid retrieval module.

---

## Problem statement

Vehicle manuals are multi-column PDFs with tables, warnings, footnotes and headings that carry meaning ("LCA (Lane Change Assist) (if equipped)"). Naive extraction mixes columns. Fixed-size chunks split conditions from the features they qualify. Pure semantic search misses exact terms such as "6 mph" or "LTA", while pure keyword search misses paraphrases. A question-answering system can only be as grounded as the passages it retrieves.

## Technical objectives

- Extract text in reading order with page provenance, including multi-column layouts and tables.
- Chunk at boundaries that keep conditions with their features.
- Combine semantic and lexical retrieval, and rerank candidates with a cross-encoder.
- Keep every retrieved passage traceable to its manual, section and PDF page.

## Methodology and progression

```mermaid
flowchart LR
    A[PyMuPDF text extraction] --> B[Page blocks and section detection]
    B --> C[Paragraph / sentence chunking<br/>with overlap]
    C --> D1[MiniLM embeddings<br/>cosine similarity]
    C --> D2[BM25 keyword index]
    D1 --> E[Reciprocal rank fusion]
    D2 --> E
    E --> F[Cross-encoder reranking<br/>ms-marco-MiniLM-L-6-v2]
    F --> G[Evidence selection<br/>and grounded answer]
```

| Step | Where | What was explored |
|---|---|---|
| 1. Exploration | [`notebooks/01_exploratory_document_rag.ipynb`](notebooks/01_exploratory_document_rag.ipynb) | The full development notebook (93 cells): PyMuPDF extraction, section detection, character chunking with overlap, `all-MiniLM-L6-v2` semantic search, BM25 (`rank-bm25`), progressively refined search functions (`search_manual` v1-v7), cross-encoder reranking, column-aware extraction (`extract_manual_columns`, `extract_page_blocks`), sentence-level search, evidence compaction, answer caching, NLI-based claim checking (`nli-MiniLM2-L6-H768`) and trials of several local models through Ollama |
| 2. Hybrid retrieval | [`notebooks/02_hybrid_bm25_rrf_reranking.ipynb`](notebooks/02_hybrid_bm25_rrf_reranking.ipynb) | A consolidated assistant: page blocks, chunking with 150-character overlap, BM25 and dense retrieval fused with RRF, cross-encoder reranking, answerability checks and Qwen2.5 3B evidence selection |
| 3. Sentence-aware grounding | [`notebooks/03_sentence_aware_grounded_chatbot.ipynb`](notebooks/03_sentence_aware_grounded_chatbot.ipynb) | Section-aware query handling, evidence preparation at sentence granularity, conditional-support recovery and synthesis validation; the final single-manual notebook |
| 4. Five-manual ingestion | [`src/multi_manual/ingest.py`](src/multi_manual/ingest.py) | Per-manual extraction profiles: column starts inferred from text geometry, fragments assigned to columns before merging, heading grouping, table cells read from PDF rectangles, equipment footnotes kept; units carry manual, section, page, bounding box and source hash |
| 5. Shared hybrid index | [`src/multi_manual/retrieval.py`](src/multi_manual/retrieval.py), [`routing.py`](src/multi_manual/routing.py), [`alignment.py`](src/multi_manual/alignment.py) | MiniLM + BM25 + RRF (k = 60) + cross-encoder over all five manuals; vehicle-aware routing; balanced per-manual candidate allocation; sentence-to-source alignment |
| Experiment | [`experiments/compact_evidence_selector/`](experiments/compact_evidence_selector/) | Can a smaller selector output schema cut latency without hurting selection quality? |
| Experiment | [`experiments/notebook_chatbot_validation/`](experiments/notebook_chatbot_validation/) | Regression and validation scripts used while repairing the notebook chatbot |

Notebook outputs were removed before publication because they contained extracted manual text. The notebooks keep their original code and order.

## Technologies

Python · PyMuPDF · sentence-transformers (`all-MiniLM-L6-v2`, `ms-marco-MiniLM-L-6-v2`, `nli-MiniLM2-L6-H768`) · rank-bm25 · NumPy · PyTorch (CPU) · Ollama (Qwen2.5 3B) · Gradio (notebook demo UI)

## Repository structure

```text
rag-retrieval-experiments/
├── notebooks/                  # three notebooks, in order of development (outputs stripped)
├── src/multi_manual/           # five-manual ingestion, routing, retrieval and alignment modules
│   └── history/ingest_initial.py
├── experiments/
│   ├── compact_evidence_selector/
│   └── notebook_chatbot_validation/
├── benchmarks/
│   └── five_manual_ingestion_and_retrieval_report.md
└── requirements.txt
```

**What is executable.** The notebooks run top to bottom once `PDF_PATH` (the `<desktop>` placeholder in the first code cells) points to your copy of the Toyota PDF and Ollama is running. They were written as working notebooks, not as packages. The `src/multi_manual` modules are extracted from the first five-manual application and import each other (`environment.py` defines the paths). The complete runnable version of that application, with its tests, is `versions/v0_five_manual_baseline` in [advanced-rag-engine](https://github.com/hamdikhasawneh/advanced-rag-engine).

## Installation

```powershell
git clone https://github.com/hamdikhasawneh/rag-retrieval-experiments.git
cd rag-retrieval-experiments
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt jupyter
ollama pull qwen2.5:3b
jupyter notebook notebooks
```

The documents are not included. The notebooks use the *Toyota Land Cruiser driving-support excerpt*, and the five-manual modules use the five manuals listed in `src/multi_manual/manuals.json`. The flagship repository's [docs/MANUALS.md](https://github.com/hamdikhasawneh/automotive-rag-api/blob/main/docs/MANUALS.md) lists exact titles, filenames and hashes. The embedding and reranking models download from the Hugging Face Hub on first use.

## Example

Question: *"Can LTA work without Dynamic Radar Cruise Control in Toyota?"* (final pipeline, shortened)

- Why hybrid retrieval: BM25 rewards the exact tokens "LTA" and "Dynamic Radar Cruise Control"; the dense MiniLM index also covers paraphrases such as "work without". RRF combines both rankings before cross-encoder reranking.
- Displayed answer evidence (first citation): *"If the dynamic radar cruise control is not operating, the function will not operate."* (Toyota Land Cruiser driving-support excerpt, PDF p. 14)

## Evaluation methodology and measured results

**Five-manual ingestion and retrieval** ([report](benchmarks/five_manual_ingestion_and_retrieval_report.md)):

| Manual | PDF pages | Indexed units | Table records |
|---|---:|---:|---:|
| Toyota Land Cruiser driving-support excerpt | 30 | 199 | 20 |
| BMW driver-assistance guide | 28 | 68 | 0 |
| Ford Bronco quick reference | 28 | 137 | 22 |
| Ford Mustang Mach-E quick reference | 28 | 95 | 0 |
| Porsche Cayenne quick start | 21 | 97 | 14 |
| **Total** | **135** | **596** | **56** |

- Stage 1 extraction checks: 19/19 passed. These cover column reading order, table relationships, footnotes and missing-symbol flags; they are sampled checks, not a full audit. A later ingestion version used by the final application produces 597 units.
- Stage 2/3 retrieval checks: 21/21 passed. These comprise eight target retrieval checks, eight all-manual scoring checks, a cross-manual source-ID rejection and four replays.

**Compact evidence selector** ([report](experiments/compact_evidence_selector/REPORT.md)). 9 questions, 2 variants, 2 passes:

| Metric | Baseline selector | Compact selector |
|---|---:|---:|
| Mean generated selector tokens | 71.44 | 25.75 |
| Median selector latency | 16.32 s | 9.33 s |
| Median end-to-end latency | 23.28 s | 17.16 s |
| Correct support decisions | 14/16 | 14/16 (on different questions) |

The compact schema was faster but introduced a critical false refusal, so it was not deployed. This is a descriptive result, not a quality-preserving speedup.

## Known limitations

- The notebooks are working records and contain several superseded function versions; later cells redefine earlier ones.
- Retrieval gates are heuristics, not calibrated relevance guarantees, and can exclude useful evidence.
- Checks are sampled; there is no complete page-by-page extraction audit.
- Historical reports link to run records that are not published, because the raw records contain extracted manual text.

## Related projects

1. **rag-retrieval-experiments** (this repository): foundations
2. [local-llm-benchmarks](https://github.com/hamdikhasawneh/local-llm-benchmarks): research and evaluation of local LLMs and backends
3. [advanced-rag-engine](https://github.com/hamdikhasawneh/advanced-rag-engine): intelligence and optimization
4. [automotive-rag-api](https://github.com/hamdikhasawneh/automotive-rag-api): the final integrated application

The vehicle manuals are not included. This is a personal portfolio project, not affiliated with or endorsed by any manufacturer or employer. No open-source license has been granted yet; all rights are reserved by the author.
