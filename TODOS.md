# TODOS

## Deferred — /operation-review MVP

### 1. Document-to-area mapping
**What:** Add a keyword/document-type mapping table that maps file types and keywords to the 8 management areas (e.g., "租赁合同" → 租赁管理, "采购申请" → 合同管理).
**Why:** When Claude reads `_index.md`, it needs to know which parsed files are relevant to each management area. Without this, Claude either reads everything (context window waste) or guesses (coverage gap).
**Context:** The risk_taxonomy.md already has "关键词" for each area. This TODO is about making that machine-actionable, either as a structured table in SKILL.md or a lookup function in parse_dir.py's _index.md generation.
**Depends on:** Phase 0 validation (confirms the mapping is needed and what granularity works).

### 2. Baseline 问题清单 from real audit samples
**What:** Extract the final human-written 问题清单 from the 6 real "审计回头看" samples used to build the risk taxonomy. Use these as gold-standard baselines for evaluating Claude's output quality.
**Why:** Without a baseline, Phase 0 validation is subjective ("does this look right?"). With a baseline, you can objectively compare Claude's findings against what a human auditor found on the same data.
**Context:** The 6 audit samples already exist and were used to create the risk taxonomy. The问题清单 within those samples (if present) would serve as evaluation criteria for the SKILL.md prompt.
**Depends on:** Access to the original 6 audit samples.

### 3. File reorganization (scripts/ at root)
**What:** Move `risk-analyzer/scripts/*.py` to `scripts/` at repo root. Move `risk-analyzer/references/` to `references/`. Update all SKILL.md path references.
**Why:** When a second audit skill (financial-review, decision-review, etc.) needs parsing, scripts should be in a shared location. Premature for MVP since only /operation-review uses them.
**Depends on:** A second skill needing parsing scripts.

### 4. Scanned PDF OCR pipeline
**What:** Set up local OCR pipeline (PaddleOCR or Tesseract with Chinese models) for scanned PDFs.
**Why:** Many real audit documents are scanned. Data sovereignty constraint prevents using cloud VLM APIs. Estimate: 4-8 hours.
**Depends on:** Phase 1 validation revealing what % of real docs are scanned.
