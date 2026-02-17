#!/usr/bin/env python3
"""
France Bed RAG Pipeline — 一体化爬取+转换+存储

用法:
    python run_pipeline.py glossary          # 爬取术语辞典
    python run_pipeline.py care-guides       # 爬取介护科普
    python run_pipeline.py medical-products  # 爬取medical产品
    python run_pipeline.py interior-products # 爬取interior产品
    python run_pipeline.py sleep-guides      # 爬取睡眠科普
    python run_pipeline.py company           # 爬取企业信息
    python run_pipeline.py services          # 爬取服务流程
    python run_pipeline.py press-pdf         # 下载新闻稿PDF
    python run_pipeline.py product-details   # 只爬取产品详情页（型号/规格/价格）
    python run_pipeline.py all               # 全部执行
"""

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
import pdfplumber
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).parent.parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
RAW_DIR = PROJECT_ROOT / "raw"


# ═══════════════════════════════════════
#  Crawler
# ═══════════════════════════════════════

class Crawler:
    def __init__(self, delay: float = 1.0):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "FranceBed-RAG-Bot/1.0 (Knowledge Base Builder)",
            "Accept-Language": "ja,en;q=0.5",
        })
        self.delay = delay
        self.count = 0

    def get(self, url: str) -> Optional[str]:
        """Fetch HTML, return text or None"""
        try:
            time.sleep(self.delay)
            resp = self.session.get(url, timeout=30)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            self.count += 1
            print(f"  [{self.count}] OK {url}")
            return resp.text
        except Exception as e:
            print(f"  [ERR] {url}: {e}")
            return None

    def get_bytes(self, url: str) -> Optional[bytes]:
        """Fetch binary content"""
        try:
            time.sleep(self.delay)
            resp = self.session.get(url, timeout=60)
            resp.raise_for_status()
            self.count += 1
            return resp.content
        except Exception as e:
            print(f"  [ERR] {url}: {e}")
            return None

    def extract_links(self, html: str, base_url: str, keep_query: bool = False) -> list[str]:
        """Extract same-domain links from HTML.

        Args:
            keep_query: If True, preserve query params for all URLs.
                        If False (default), only preserve params for PHP product
                        pages (category_list, brand, model) where params are routing.
        """
        soup = BeautifulSoup(html, "lxml")
        links = set()
        base_netloc = urlparse(base_url).netloc
        # PHP pages where query params are part of routing
        _php_keep_query = ("category_list", "brand.php", "model.php")
        for a in soup.find_all("a", href=True):
            full = urljoin(base_url, a["href"])
            if urlparse(full).netloc == base_netloc:
                # Remove fragment
                clean = full.split("#")[0]
                # Strip query params unless they're routing params
                if not keep_query and not any(p in clean for p in _php_keep_query):
                    clean = clean.split("?")[0]
                links.add(clean)
        return sorted(links)

    def extract_pdf_links(self, html: str, base_url: str) -> list[str]:
        soup = BeautifulSoup(html, "lxml")
        pdfs = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.lower().endswith(".pdf"):
                pdfs.add(urljoin(base_url, href))
        return sorted(pdfs)


# ═══════════════════════════════════════
#  HTML → Markdown Extractor
# ═══════════════════════════════════════

def html_to_markdown(html: str, url: str) -> tuple[str, str]:
    """Extract title and main content as markdown-ish text"""
    soup = BeautifulSoup(html, "lxml")

    # Title
    title = ""
    title_tag = soup.find("title")
    if title_tag:
        title = title_tag.get_text(strip=True)
        for suffix in ["| フランスベッド", "- フランスベッド", "【公式】フランスベッド",
                        "|フランスベッド", "- ベッド・インテリア", "| ベッド・インテリアのフランスベッド【公式】",
                        "| ベッド・インテリアのフランスベッド", "-フランスベッドの家具・インテリア"]:
            title = title.replace(suffix, "").strip()

    # Remove noise
    for sel in ["nav", "footer", "header", "script", "style", "noscript",
                ".breadcrumb", ".gnav", ".header", ".footer", "#cookie",
                ".sns", ".share", ".pagetop", ".side-nav", ".sidebar"]:
        for tag in soup.select(sel):
            tag.decompose()

    # Find main content
    main = (soup.select_one("main") or soup.select_one("#content") or
            soup.select_one(".main-content") or soup.select_one("article") or
            soup.select_one("#main") or soup.select_one(".contents") or soup.body)

    if not main:
        return title, ""

    # Convert tables to markdown
    for table in main.find_all("table"):
        md_table = _table_to_md(table)
        table.replace_with(BeautifulSoup(f"\n{md_table}\n", "lxml"))

    # Convert headings
    text_parts = []
    for el in main.descendants:
        if el.name in ("h1", "h2", "h3", "h4"):
            level = int(el.name[1])
            text_parts.append(f"\n{'#' * level} {el.get_text(strip=True)}\n")
        elif el.name == "li":
            text_parts.append(f"- {el.get_text(strip=True)}")
        elif el.name == "p":
            t = el.get_text(strip=True)
            if t:
                text_parts.append(f"\n{t}\n")
        elif el.name == "dt":
            text_parts.append(f"\n**{el.get_text(strip=True)}**")
        elif el.name == "dd":
            text_parts.append(el.get_text(strip=True))

    content = "\n".join(text_parts)
    # Clean up excessive newlines
    content = re.sub(r'\n{3,}', '\n\n', content).strip()

    # If structured extraction got nothing useful, fallback to get_text
    if len(content) < 100:
        content = main.get_text("\n", strip=True)

    return title, content


def _table_to_md(table) -> str:
    """Convert HTML table to markdown table"""
    rows = []
    for tr in table.find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
        if cells:
            rows.append(cells)

    if not rows:
        return ""

    # Determine column count
    max_cols = max(len(r) for r in rows)
    for r in rows:
        while len(r) < max_cols:
            r.append("")

    lines = []
    lines.append("| " + " | ".join(rows[0]) + " |")
    lines.append("| " + " | ".join(["---"] * max_cols) + " |")
    for row in rows[1:]:
        lines.append("| " + " | ".join(row) + " |")

    return "\n".join(lines)


# ═══════════════════════════════════════
#  Knowledge File Writer
# ═══════════════════════════════════════

def write_knowledge_file(
    output_path: Path,
    title: str,
    content: str,
    source_url: str,
    content_type: str,
    category: str = "",
    **extra_meta,
):
    """Write a structured knowledge markdown file with frontmatter"""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build frontmatter
    fm_lines = ["---"]
    fm_lines.append(f'title: "{title}"')
    fm_lines.append(f'content_type: "{content_type}"')
    if category:
        fm_lines.append(f'category: "{category}"')
    fm_lines.append(f'source_url: "{source_url}"')
    fm_lines.append(f'last_crawled: "{datetime.now().strftime("%Y-%m-%d")}"')
    for k, v in extra_meta.items():
        if v:
            fm_lines.append(f'{k}: "{v}"')
    fm_lines.append("---")

    full_content = "\n".join(fm_lines) + f"\n\n# {title}\n\n{content}\n"
    output_path.write_text(full_content, encoding="utf-8")
    return output_path


def safe_filename(text: str, max_len: int = 60) -> str:
    """Create safe filename from text"""
    # Keep Japanese characters but remove special chars
    clean = re.sub(r'[/\\:*?"<>|]', '', text)
    clean = clean.replace(' ', '-').replace('　', '-')
    return clean[:max_len].strip('-') or "untitled"


# ═══════════════════════════════════════
#  Helpers for Product Detail Crawling
# ═══════════════════════════════════════

SNAPSHOTS_DIR = PROJECT_ROOT / "raw" / "snapshots"


def _extract_model_number(url: str, title: str) -> str:
    """Try to extract a product model number from URL params or page title."""
    # From URL: model.php?k=1&b=123&m=456 — not useful as a model number
    # From title: look for common patterns like "LT-101F" or "FBN-640"
    if title:
        match = re.search(r'[A-Z]{1,5}[-‐][A-Z0-9]{2,10}', title)
        if match:
            return match.group()
    return ""


def _save_content_snapshot(domain: str, url: str, html: str):
    """Save a content hash snapshot for future change detection."""
    # Inline hash: extract main text and SHA256 (same logic as diff_detector)
    soup = BeautifulSoup(html, "lxml")
    for sel in ["nav", "footer", "header", "script", "style", "noscript"]:
        for tag in soup.select(sel):
            tag.decompose()
    main = soup.select_one("main") or soup.select_one("#content") or soup.body
    text = main.get_text(strip=True) if main else ""
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    parsed = urlparse(url)
    # Include query params in path for PHP pages
    safe_path = parsed.path.strip("/").replace("/", "__")
    if parsed.query:
        safe_path += "__" + parsed.query.replace("&", "_").replace("=", "-")
    snapshot_file = SNAPSHOTS_DIR / domain / f"{safe_path}.hash"
    snapshot_file.parent.mkdir(parents=True, exist_ok=True)
    snapshot_file.write_text(content_hash)


# ═══════════════════════════════════════
#  Pipeline Tasks
# ═══════════════════════════════════════

def crawl_glossary(crawler: Crawler):
    """★ P0: 介護用語辞典 — RAG的术语基础"""
    print("\n" + "=" * 60)
    print("  TASK: Crawl Glossary (介護用語辞典)")
    print("=" * 60)

    base = "https://medical.francebed.co.jp"
    url = f"{base}/special/glossary/"
    html = crawler.get(url)
    if not html:
        return

    soup = BeautifulSoup(html, "lxml")

    # Find glossary index links (あ行, か行, etc.)
    glossary_links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/glossary/" in href and href != "/special/glossary/":
            full = urljoin(url, href)
            if full not in glossary_links:
                glossary_links.append(full)

    # Also include the main page itself
    title, content = html_to_markdown(html, url)
    if len(content) > 200:
        write_knowledge_file(
            KNOWLEDGE_DIR / "glossary" / "care-glossary-index.md",
            title or "介護用語辞典",
            content, url, "glossary", "care"
        )
        print(f"  → glossary/care-glossary-index.md")

    # Crawl each glossary sub-page
    for link in glossary_links:
        html = crawler.get(link)
        if not html:
            continue
        title, content = html_to_markdown(html, link)
        if len(content) < 50:
            continue
        fname = safe_filename(title or urlparse(link).path.split("/")[-1])
        path = write_knowledge_file(
            KNOWLEDGE_DIR / "glossary" / f"{fname}.md",
            title, content, link, "glossary", "care"
        )
        print(f"  → {path.relative_to(PROJECT_ROOT)}")


def crawl_care_guides(crawler: Crawler):
    """★ P0: 介護科普文章"""
    print("\n" + "=" * 60)
    print("  TASK: Crawl Care Guides (介護お役立ちコラム)")
    print("=" * 60)

    base = "https://medical.francebed.co.jp"

    # Category pages to crawl
    categories = [
        ("/special/column/category/kaigobed/", "care-beds"),
        ("/special/column/category/walker/", "walker"),
        ("/special/column/category/bedsore/", "bedsore"),
        ("/special/column/category/portable-toilet/", "toilet"),
        ("/special/column/category/cane/", "cane"),
        ("/special/column/category/handrail/", "handrail"),
        ("/special/column/category/wheelchair/", "wheelchair"),
        ("/special/column/category/snoring/", "snoring"),
        ("/special/column/category/bedridden/", "bedridden"),
        ("/special/column/category/haikai/", "wandering"),
        ("/special/column/category/symptom_ninchisho/", "dementia"),
        ("/special/column/category/hemiplegia/", "hemiplegia"),
    ]

    # Special topic pages
    special_pages = [
        ("/special/dementia/", "dementia-special"),
        ("/special/kaigobed/", "care-bed-knowledge"),
        ("/special/senior_car/", "senior-car"),
        ("/special/snoring/", "snoring-special"),
    ]

    all_article_urls = set()

    # First crawl category listing pages and collect article links
    for cat_path, cat_name in categories:
        url = f"{base}{cat_path}"
        html = crawler.get(url)
        if not html:
            continue

        # Extract article links from category page
        links = crawler.extract_links(html, url)
        article_links = [l for l in links if "/special/column/" in l and l != url]

        for article_url in article_links:
            if article_url in all_article_urls:
                continue
            all_article_urls.add(article_url)

            ahtml = crawler.get(article_url)
            if not ahtml:
                continue
            title, content = html_to_markdown(ahtml, article_url)
            if len(content) < 100:
                continue
            fname = safe_filename(title or cat_name)
            path = write_knowledge_file(
                KNOWLEDGE_DIR / "guides" / "care" / f"{cat_name}-{fname}.md",
                title, content, article_url, "guide", "care",
                subcategory=cat_name,
            )
            print(f"  → {path.relative_to(PROJECT_ROOT)}")

    # Special topic pages
    for sp_path, sp_name in special_pages:
        url = f"{base}{sp_path}"
        html = crawler.get(url)
        if not html:
            continue
        title, content = html_to_markdown(html, url)
        if len(content) < 100:
            continue
        path = write_knowledge_file(
            KNOWLEDGE_DIR / "guides" / "care" / f"{sp_name}.md",
            title, content, url, "guide", "care",
        )
        print(f"  → {path.relative_to(PROJECT_ROOT)}")

    # FAQ
    url = f"{base}/faq/"
    html = crawler.get(url)
    if html:
        title, content = html_to_markdown(html, url)
        write_knowledge_file(
            KNOWLEDGE_DIR / "faq" / "care-faq.md",
            title or "介護FAQ", content, url, "faq", "care"
        )
        print(f"  → knowledge/faq/care-faq.md")


def _is_medical_product_link(url: str, base_url: str) -> bool:
    """Check if a URL is a valid medical product detail link to follow."""
    if "/product/" not in url:
        return False
    if url == base_url or url.rstrip("/") == base_url.rstrip("/"):
        return False
    if url.endswith("/product/"):
        return False
    # Exclude manual PDFs, EC subdomain, and external links
    skip_patterns = ("manual", "kaigoyouhinonline", ".pdf", "javascript:", "mailto:")
    return not any(p in url.lower() for p in skip_patterns)


def crawl_medical_products(crawler: Crawler, detail_only: bool = False):
    """★ P0: Medical産品ページ

    Args:
        detail_only: If True, skip category overviews and brand sites,
                     only crawl individual product detail pages (2 levels deep).
    """
    print("\n" + "=" * 60)
    print("  TASK: Crawl Medical Products" + (" (detail pages only)" if detail_only else ""))
    print("=" * 60)

    base = "https://medical.francebed.co.jp"
    categories = [
        ("/product/kaigobed/", "care-beds"),
        ("/product/kurumaisu/", "wheelchairs"),
        ("/product/hokouki/", "walkers"),
        ("/product/tsue/", "canes"),
        ("/product/tesuri/", "handrails"),
        ("/product/suroopu/", "ramps"),
        ("/product/taiihenkanki/", "position-changers"),
        ("/product/tokozure/", "pressure-relief"),
        ("/product/idouyou-lift/", "transfer-lifts"),
        ("/product/tokushu-shindai-fuzokuhin/", "bed-accessories"),
        ("/product/haikai-kanchikiki/", "monitoring"),
    ]

    seen_urls = set()
    detail_count = 0

    for cat_path, cat_name in categories:
        url = f"{base}{cat_path}"
        html = crawler.get(url)
        if not html:
            continue
        seen_urls.add(url)

        # Save category overview (skip in detail_only mode)
        if not detail_only:
            title, content = html_to_markdown(html, url)
            if len(content) > 100:
                write_knowledge_file(
                    KNOWLEDGE_DIR / "products" / "medical" / cat_name / "_overview.md",
                    title or cat_name, content, url, "product", "medical",
                    subcategory=cat_name,
                )
                print(f"  → products/medical/{cat_name}/_overview.md")

        # Level 1: Follow product links from category page
        links = crawler.extract_links(html, url)
        level1_links = [l for l in links if _is_medical_product_link(l, url)]

        for prod_url in level1_links[:30]:  # Limit per category
            if prod_url in seen_urls:
                continue
            seen_urls.add(prod_url)

            phtml = crawler.get(prod_url)
            if not phtml:
                continue
            ptitle, pcontent = html_to_markdown(phtml, prod_url)
            if len(pcontent) >= 80:
                model_num = _extract_model_number(prod_url, ptitle)
                fname = safe_filename(model_num or ptitle or urlparse(prod_url).path.split("/")[-1])
                write_knowledge_file(
                    KNOWLEDGE_DIR / "products" / "medical" / cat_name / f"{fname}.md",
                    ptitle, pcontent, prod_url, "product", "medical",
                    subcategory=cat_name,
                    model_number=model_num,
                )
                print(f"  → products/medical/{cat_name}/{fname}.md")
                detail_count += 1

                # Save content hash snapshot
                _save_content_snapshot("medical", prod_url, phtml)

            # Level 2: Follow sub-links from product detail pages
            sub_links = crawler.extract_links(phtml, prod_url)
            level2_links = [l for l in sub_links if _is_medical_product_link(l, prod_url)]

            for sub_url in level2_links[:10]:  # Limit depth-2 links
                if sub_url in seen_urls:
                    continue
                seen_urls.add(sub_url)

                shtml = crawler.get(sub_url)
                if not shtml:
                    continue
                stitle, scontent = html_to_markdown(shtml, sub_url)
                if len(scontent) < 80:
                    continue

                model_num = _extract_model_number(sub_url, stitle)
                sfname = safe_filename(model_num or stitle or urlparse(sub_url).path.split("/")[-1])
                write_knowledge_file(
                    KNOWLEDGE_DIR / "products" / "medical" / cat_name / f"{sfname}.md",
                    stitle, scontent, sub_url, "product", "medical",
                    subcategory=cat_name,
                    model_number=model_num,
                )
                print(f"  → products/medical/{cat_name}/{sfname}.md (L2)")
                detail_count += 1
                _save_content_snapshot("medical", sub_url, shtml)

    print(f"  Medical detail pages crawled: {detail_count}")

    # Brand sites (skip in detail_only mode)
    if not detail_only:
        brand_pages = [
            ("/brand_site/multi_position/", "multi-position-bed"),
            ("/brand_site/multi_fit/", "multi-fit-series"),
            ("/brand_site/SLFB/", "super-low-floor-bed"),
            ("/brand_site/negaeri/", "auto-turnover-bed"),
        ]
        for bp_path, bp_name in brand_pages:
            url = f"{base}{bp_path}"
            html = crawler.get(url)
            if not html:
                continue
            title, content = html_to_markdown(html, url)
            if len(content) > 100:
                write_knowledge_file(
                    KNOWLEDGE_DIR / "products" / "medical" / f"brand-{bp_name}.md",
                    title, content, url, "product", "medical",
                    brand=bp_name,
                )
                print(f"  → products/medical/brand-{bp_name}.md")


def crawl_interior_products(crawler: Crawler, detail_only: bool = False):
    """★ P1: Interior产品ページ

    Args:
        detail_only: If True, skip category overviews and brand sites,
                     only crawl individual product detail (model.php) pages.
    """
    print("\n" + "=" * 60)
    print("  TASK: Crawl Interior Products" + (" (detail pages only)" if detail_only else ""))
    print("=" * 60)

    base = "https://interior.francebed.co.jp"
    categories = {
        1: "bed-frames", 2: "mattresses", 3: "bed-sets", 4: "care-bed-frames",
        10: "sofas", 11: "personal-chairs", 12: "living-tables",
        13: "sofa-beds", 16: "furniture", 17: "down-comforters",
        19: "bedding-covers", 20: "bed-sets", 21: "pillows-pads",
        37: "massage", 38: "medical-devices", 61: "others",
    }

    seen_model_urls = set()

    for k, cat_name in categories.items():
        url = f"{base}/products/category_list.php?k={k}"
        html = crawler.get(url)
        if not html:
            continue

        # Save category overview (skip in detail_only mode)
        if not detail_only:
            title, content = html_to_markdown(html, url)
            if len(content) > 50:
                write_knowledge_file(
                    KNOWLEDGE_DIR / "products" / "interior" / cat_name / "_overview.md",
                    title or cat_name, content, url, "product", "interior",
                    subcategory=cat_name,
                )
                print(f"  → products/interior/{cat_name}/_overview.md")

        # Extract all links — brand.php and model.php both have query params
        links = crawler.extract_links(html, url)

        # Collect brand.php links (intermediate level)
        brand_links = [l for l in links if "brand.php" in l]
        # Also collect direct model.php links from category page
        model_links = [l for l in links if "model.php" in l]

        # Follow each brand.php → extract model.php links
        for brand_url in brand_links:
            bhtml = crawler.get(brand_url)
            if not bhtml:
                continue

            # Save brand page (skip in detail_only mode)
            if not detail_only:
                btitle, bcontent = html_to_markdown(bhtml, brand_url)
                if len(bcontent) > 80:
                    bfname = safe_filename(btitle or f"brand-{hash(brand_url) % 10000}")
                    write_knowledge_file(
                        KNOWLEDGE_DIR / "products" / "interior" / cat_name / f"{bfname}.md",
                        btitle, bcontent, brand_url, "product", "interior",
                        subcategory=cat_name,
                    )
                    print(f"  → products/interior/{cat_name}/{bfname}.md")

            # Extract model.php links from brand page
            brand_page_links = crawler.extract_links(bhtml, brand_url)
            model_links.extend(l for l in brand_page_links if "model.php" in l)

        # Dedup and crawl each model.php (individual product detail page)
        for prod_url in model_links:
            if prod_url in seen_model_urls:
                continue
            seen_model_urls.add(prod_url)

            phtml = crawler.get(prod_url)
            if not phtml:
                continue
            ptitle, pcontent = html_to_markdown(phtml, prod_url)
            if len(pcontent) < 80:
                continue

            # Try to extract model number from URL params or title
            model_num = _extract_model_number(prod_url, ptitle)
            fname = safe_filename(model_num or ptitle or f"product-{hash(prod_url) % 10000}")
            write_knowledge_file(
                KNOWLEDGE_DIR / "products" / "interior" / cat_name / f"{fname}.md",
                ptitle, pcontent, prod_url, "product", "interior",
                subcategory=cat_name,
                model_number=model_num,
            )
            print(f"  → products/interior/{cat_name}/{fname}.md")

            # Save content hash snapshot for future change detection
            _save_content_snapshot("interior", prod_url, phtml)

    print(f"  Interior detail pages crawled: {len(seen_model_urls)}")

    # Brand sites (skip in detail_only mode)
    if not detail_only:
        brands = [
            ("/brand_site/reclining_bed/", "reclining-bed"),
            ("/brand_site/thefrancebed/", "the-francebed"),
            ("/brand_site/SLUM/", "slumberland"),
            ("/brand_site/moreliy/", "moreliy"),
            ("/brand_site/jooryu/", "jooryu-down"),
            ("/brand_site/casamondo/", "casa-mondo"),
            ("/brand_site/sofabed_moveinterior/", "move-interior"),
            ("/brand_site/culiess/", "culiess"),
            ("/brand_site/Prowall/", "prowall"),
        ]
        for bp_path, bp_name in brands:
            url = f"{base}{bp_path}"
            html = crawler.get(url)
            if not html:
                continue
            title, content = html_to_markdown(html, url)
            if len(content) > 100:
                write_knowledge_file(
                    KNOWLEDGE_DIR / "products" / "interior" / f"brand-{bp_name}.md",
                    title, content, url, "product", "interior",
                    brand=bp_name,
                )
                print(f"  → products/interior/brand-{bp_name}.md")


def crawl_sleep_guides(crawler: Crawler):
    """P1: 睡眠科普"""
    print("\n" + "=" * 60)
    print("  TASK: Crawl Sleep Guides (眠りナビ)")
    print("=" * 60)

    base = "https://interior.francebed.co.jp"

    # Column listing page
    url = f"{base}/nemurinavi/column/"
    html = crawler.get(url)
    if not html:
        return

    # Get all article links
    links = crawler.extract_links(html, url)
    article_links = [l for l in links if "/nemurinavi/column/" in l and l != url]

    for article_url in article_links:
        ahtml = crawler.get(article_url)
        if not ahtml:
            continue
        title, content = html_to_markdown(ahtml, article_url)
        if len(content) < 100:
            continue
        fname = safe_filename(title)
        write_knowledge_file(
            KNOWLEDGE_DIR / "guides" / "sleep" / f"{fname}.md",
            title, content, article_url, "guide", "sleep",
        )
        print(f"  → guides/sleep/{fname}.md")

    # FAQ pages
    faq_pages = [
        ("/nemurinavi/faq/sleep/", "sleep-faq"),
        ("/nemurinavi/faq/bedding-choose/", "bedding-choose-faq"),
        ("/nemurinavi/faq/bedding/", "bedding-faq"),
        ("/nemurinavi/faq/pillow/", "pillow-faq"),
    ]
    for faq_path, faq_name in faq_pages:
        url = f"{base}{faq_path}"
        html = crawler.get(url)
        if html:
            title, content = html_to_markdown(html, url)
            if len(content) > 50:
                write_knowledge_file(
                    KNOWLEDGE_DIR / "faq" / f"{faq_name}.md",
                    title, content, url, "faq", "sleep",
                )
                print(f"  → faq/{faq_name}.md")

    # Spring technology
    url = f"{base}/spring/"
    html = crawler.get(url)
    if html:
        title, content = html_to_markdown(html, url)
        write_knowledge_file(
            KNOWLEDGE_DIR / "guides" / "choosing" / "spring-technology.md",
            title, content, url, "guide", "choosing",
        )
        print(f"  → guides/choosing/spring-technology.md")


def crawl_company(crawler: Crawler):
    """P2: 企業情報"""
    print("\n" + "=" * 60)
    print("  TASK: Crawl Company Info")
    print("=" * 60)

    base = "https://www.francebed.co.jp"
    pages = [
        ("/company/about.html", "overview"),
        ("/company/greeting.html", "ceo-greeting"),
        ("/company/service.html", "business-services"),
        ("/company/related.html", "group-companies"),
        ("/philosophy/", "philosophy"),
        ("/history/", "history"),
        ("/craftmanship-and-service/", "craftmanship"),
        ("/eng/", "english-overview"),
    ]

    for path, name in pages:
        url = f"{base}{path}"
        html = crawler.get(url)
        if not html:
            continue
        title, content = html_to_markdown(html, url)
        if len(content) > 50:
            write_knowledge_file(
                KNOWLEDGE_DIR / "company" / f"{name}.md",
                title, content, url, "company",
            )
            print(f"  → company/{name}.md")


def crawl_services(crawler: Crawler):
    """P2: サービス情報"""
    print("\n" + "=" * 60)
    print("  TASK: Crawl Services")
    print("=" * 60)

    service_pages = [
        ("https://medical.francebed.co.jp/service/rental/", "rental-flow"),
        ("https://medical.francebed.co.jp/service/sell/", "purchase-flow"),
        ("https://medical.francebed.co.jp/service/reform/", "reform-flow"),
        ("https://www.francebed.co.jp/hotel/", "hotel-service"),
        ("https://www.francebed.co.jp/linen/", "linen-service"),
        ("https://www.francebed.co.jp/anzentaisaku/", "safety-measures"),
    ]

    crawler_instance = crawler
    for url, name in service_pages:
        html = crawler_instance.get(url)
        if not html:
            continue
        title, content = html_to_markdown(html, url)
        if len(content) > 50:
            write_knowledge_file(
                KNOWLEDGE_DIR / "services" / f"{name}.md",
                title, content, url, "service",
            )
            print(f"  → services/{name}.md")

    # Hotel sub-pages
    base = "https://www.francebed.co.jp/hotel"
    for sub in ["/works/", "/worklist/", "/rental/", "/planning/"]:
        url = f"{base}{sub}"
        html = crawler_instance.get(url)
        if not html:
            continue
        title, content = html_to_markdown(html, url)
        if len(content) > 50:
            name = sub.strip("/").replace("/", "-")
            write_knowledge_file(
                KNOWLEDGE_DIR / "services" / f"hotel-{name}.md",
                title, content, url, "service", "hotel",
            )
            print(f"  → services/hotel-{name}.md")


def crawl_press_pdfs(crawler: Crawler):
    """P1: 新闻稿PDF下载"""
    print("\n" + "=" * 60)
    print("  TASK: Download Press Release PDFs")
    print("=" * 60)

    base = "https://www.francebed.co.jp"
    html = crawler.get(base)
    if not html:
        return

    pdf_links = crawler.extract_pdf_links(html, base)
    press_pdfs = [u for u in pdf_links if "release_pdf" in u]

    print(f"  Found {len(press_pdfs)} press release PDFs")

    pdf_dir = RAW_DIR / "pdf" / "press-releases"
    pdf_dir.mkdir(parents=True, exist_ok=True)

    for pdf_url in press_pdfs:
        filename = Path(urlparse(pdf_url).path).name
        output = pdf_dir / filename

        if output.exists():
            print(f"  [SKIP] {filename}")
            continue

        data = crawler.get_bytes(pdf_url)
        if data:
            output.write_bytes(data)
            print(f"  [OK] {filename} ({len(data)} bytes)")

            # Extract text and create knowledge file
            try:
                text = extract_pdf_text(output)
                if text and len(text) > 100:
                    # Determine year from filename
                    year_match = re.search(r'20\d{2}', filename)
                    year = year_match.group() if year_match else "unknown"

                    title_match = re.search(r'^.+?(?=\n)', text)
                    title = title_match.group().strip()[:100] if title_match else filename

                    write_knowledge_file(
                        KNOWLEDGE_DIR / "press" / year / f"{Path(filename).stem}.md",
                        title, text, pdf_url, "press",
                        publish_year=year,
                    )
                    print(f"  → press/{year}/{Path(filename).stem}.md")
            except Exception as e:
                print(f"  [WARN] PDF extraction failed for {filename}: {e}")


def extract_pdf_text(pdf_path: Path) -> str:
    """Extract text from PDF using pdfplumber"""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            texts = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    texts.append(text)

                # Also try to extract tables
                tables = page.extract_tables()
                for table in tables:
                    if table:
                        for row in table:
                            cells = [str(c or "") for c in row]
                            texts.append(" | ".join(cells))

            return "\n\n".join(texts)
    except Exception as e:
        print(f"  [WARN] pdfplumber error: {e}")
        return ""


# ═══════════════════════════════════════
#  Main
# ═══════════════════════════════════════

def crawl_product_details(crawler: Crawler):
    """★ Product detail pages only — skips overviews and brand sites."""
    print("\n" + "=" * 60)
    print("  TASK: Crawl Product Detail Pages (Interior + Medical)")
    print("=" * 60)
    crawl_interior_products(crawler, detail_only=True)
    crawl_medical_products(crawler, detail_only=True)


TASKS = {
    "glossary": crawl_glossary,
    "care-guides": crawl_care_guides,
    "medical-products": crawl_medical_products,
    "interior-products": crawl_interior_products,
    "sleep-guides": crawl_sleep_guides,
    "company": crawl_company,
    "services": crawl_services,
    "press-pdf": crawl_press_pdfs,
    "product-details": crawl_product_details,
}

# Execution order for "all" (product-details is a subset, not in "all")
ALL_ORDER = [
    "glossary", "care-guides", "medical-products",
    "interior-products", "sleep-guides", "company",
    "services", "press-pdf",
]


def main():
    parser = argparse.ArgumentParser(description="France Bed RAG Pipeline")
    parser.add_argument("task", choices=list(TASKS.keys()) + ["all"],
                        help="Which content to crawl and transform")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="Delay between requests in seconds (default: 1.0)")
    args = parser.parse_args()

    crawler = Crawler(delay=args.delay)
    start = datetime.now()
    print(f"Pipeline started at {start.isoformat()}")

    if args.task == "all":
        for task_name in ALL_ORDER:
            TASKS[task_name](crawler)
    else:
        TASKS[args.task](crawler)

    elapsed = (datetime.now() - start).total_seconds()
    print(f"\n{'=' * 60}")
    print(f"  Pipeline complete: {crawler.count} pages fetched in {elapsed:.1f}s")

    # Count generated files
    md_count = sum(1 for _ in KNOWLEDGE_DIR.rglob("*.md"))
    print(f"  Knowledge files: {md_count}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
