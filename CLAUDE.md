# France Bed RAG System

## Project Overview
File-centric RAG system for francebed.co.jp (Japanese bed & care equipment company).
- **Knowledge base**: `knowledge/` — 124 structured Markdown files with YAML frontmatter
- **Vector index**: ChromaDB with `multilingual-e5-large` (1024-dim, Japanese-capable)
- **Keyword index**: BM25 with Japanese bigram tokenizer
- **Hybrid search**: Reciprocal Rank Fusion (RRF) merging vector + keyword results

## Quick Start — Search the Knowledge Base

Always activate the venv first:
```bash
source /Users/lirh2025/Desktop/francebed/.venv/bin/activate
```

### Search Commands
```bash
python agents/search_cli.py <command> "<query>" [--top N] [--category CAT]
```

| Command | Use for | Example |
|---------|---------|---------|
| `products` | Product specs, models, comparisons | `products "電動ベッド"` |
| `care` | Care knowledge (dementia, bedsores, wheelchairs) | `care "認知症 予防"` |
| `guides` | Sleep science, buying guides | `guides "マットレス 選び方"` |
| `services` | Rental, purchase flow, hotel business | `services "レンタル 流れ"` |
| `company` | Company info, press releases | `company "会社概要"` |
| `glossary` | Term definitions | `glossary "介護保険"` |
| `all` | Unfiltered global search | `all "フランスベッド 歴史"` |

Product search supports category filter: `--category medical` or `--category interior`

### Read Full Knowledge Files
Search results show `file_path` — use Read tool to get full content:
```
knowledge/guides/care/dementia-認知症を予防する...md
```

## Rebuild Index
After adding/modifying knowledge files:
```bash
python pipeline/index_builder.py full          # Full rebuild (~30s)
python pipeline/index_builder.py incremental   # Only changed files
python pipeline/index_builder.py search "query" # Quick search test
```

## Add New Content
Run the crawl pipeline:
```bash
python pipeline/run_pipeline.py <task> --delay 0.8
```
Tasks: `glossary`, `care-guides`, `medical-products`, `interior-products`, `sleep-guides`, `company`, `services`, `press-pdf`

After crawling, rebuild the index.

## Knowledge File Format
All files in `knowledge/` use this format:
```markdown
---
title: "Page Title"
content_type: "product|guide|faq|glossary|service|company|press"
source_url: "https://..."
domain: "interior|medical|www"
category: "care|sleep|choosing"
last_crawled: "2026-02-17"
---

# Content in Markdown
```

## Key Directories
```
knowledge/          # Source of truth — structured Markdown files
  products/         # Product info (interior/ + medical/)
  guides/           # Articles (care/ + sleep/ + choosing/)
  faq/              # FAQ pages
  glossary/         # Care terminology dictionary
  services/         # Rental, hotel, linen, purchase flows
  company/          # Corporate info, history, philosophy
  press/            # Press release extracts (from PDF)
index/              # Generated — can be rebuilt anytime
  chroma/           # ChromaDB vector store
  bm25.pkl          # BM25 keyword index
  manifest.json     # File hash tracking for incremental builds
pipeline/           # Crawl + transform + index scripts
agents/             # Router agent + search CLI
config/             # Domain configs, agent configs, schedules
memory/             # Project knowledge & QA test set
raw/                # Original downloaded HTML/PDF
```

## Content Coverage
- Care guides: 46 articles (dementia, bedsores, wheelchairs, walkers, etc.)
- Sleep guides: 32 articles (bed sizes, sleep tips, mattress selection)
- Products: ~25 medical + ~350 interior (category overviews + brand pages + individual model detail pages)
- Services: 10 pages (rental, hotel, linen, purchase, reform)
- Company: 8 pages (overview, history, philosophy, group companies)
- Press: 10 releases (2020-2025)
- Glossary: 1 comprehensive care terminology file
- FAQ: 6 topic-specific FAQ files

## Answering Questions
When answering France Bed related questions:
1. Search first, never guess
2. Include source file path in answers
3. If info not found, direct to francebed.co.jp
4. Answer in Japanese (or match user's language)
