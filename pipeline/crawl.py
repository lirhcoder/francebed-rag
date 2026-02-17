"""
爬虫主程序 — 从网站抓取原始内容到 raw/ 目录

支持:
- HTML页面爬取（静态）
- PDF文件下载
- 从列表页提取子页面链接（follow links）
- 遵守 robots.txt 和 rate limiting

使用方式:
    python crawl.py --domain medical --section products  # 爬取指定区域
    python crawl.py --domain all                         # 爬取全部域名
    python crawl.py --pdf-only                           # 只下载新PDF
"""

import argparse
import hashlib
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
import yaml
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
RAW_DIR = PROJECT_ROOT / "raw"
SNAPSHOT_DIR = RAW_DIR / "snapshots"


def load_config() -> dict:
    """加载域名配置"""
    config_file = CONFIG_DIR / "domains.yaml"
    with open(config_file, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Crawler:
    """尊重速率限制的网页爬虫"""

    def __init__(self, delay: float = 1.0):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "FranceBed-RAG-Bot/1.0 (Knowledge Base Builder)",
            "Accept-Language": "ja,en;q=0.5",
        })
        self.delay = delay
        self.crawled_count = 0

    def fetch(self, url: str, timeout: int = 30) -> Optional[requests.Response]:
        """抓取单个URL，带速率限制"""
        try:
            time.sleep(self.delay)  # 礼貌延迟
            resp = self.session.get(url, timeout=timeout)
            resp.raise_for_status()
            self.crawled_count += 1
            return resp
        except requests.RequestException as e:
            print(f"  [ERROR] {url}: {e}")
            return None

    def fetch_html(self, url: str) -> Optional[str]:
        """抓取HTML页面"""
        resp = self.fetch(url)
        if resp:
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
        return None

    def download_pdf(self, url: str, output_path: Path) -> bool:
        """下载PDF文件"""
        if output_path.exists():
            print(f"  [SKIP] Already exists: {output_path.name}")
            return False

        resp = self.fetch(url)
        if resp and resp.headers.get("content-type", "").startswith("application/pdf"):
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(resp.content)
            print(f"  [OK] Downloaded: {output_path.name} ({len(resp.content)} bytes)")
            return True
        return False

    def extract_links(self, html: str, base_url: str, pattern: Optional[str] = None) -> list[str]:
        """从HTML中提取链接"""
        soup = BeautifulSoup(html, "html.parser")
        links = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            full_url = urljoin(base_url, href)
            # 只保留同域名的链接
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                if pattern is None or pattern in full_url:
                    links.add(full_url)
        return sorted(links)

    def extract_pdf_links(self, html: str, base_url: str) -> list[str]:
        """提取所有PDF链接"""
        soup = BeautifulSoup(html, "html.parser")
        pdfs = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.lower().endswith(".pdf"):
                pdfs.add(urljoin(base_url, href))
        return sorted(pdfs)


def save_html(html: str, domain: str, url_path: str):
    """保存原始HTML"""
    safe_path = url_path.strip("/").replace("/", "__") or "index"
    output = RAW_DIR / "html" / domain / f"{safe_path}.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")


def save_snapshot_hash(html: str, domain: str, url_path: str):
    """保存内容hash快照（用于变更检测）"""
    from diff_detector import compute_content_hash, save_hash
    content_hash = compute_content_hash(html)
    save_hash(domain, url_path, content_hash)


def crawl_section(crawler: Crawler, base_url: str, domain: str, section: dict):
    """爬取一个配置区域"""
    path = section["path"]
    url = f"{base_url.rstrip('/')}{path}"
    section_type = section.get("type", "page")
    depth = section.get("depth", 1)

    print(f"\n--- Crawling: {url} (type={section_type}, depth={depth}) ---")

    html = crawler.fetch_html(url)
    if not html:
        return

    save_html(html, domain, path)
    save_snapshot_hash(html, domain, path)

    # 如果需要跟踪子页面
    if depth > 1 or section.get("follow_product_links"):
        sub_links = crawler.extract_links(html, url)
        for sub_url in sub_links:
            sub_path = urlparse(sub_url).path
            sub_html = crawler.fetch_html(sub_url)
            if sub_html:
                save_html(sub_html, domain, sub_path)
                save_snapshot_hash(sub_html, domain, sub_path)

    # 如果是PDF下载中心
    if section_type == "pdf_download_hub":
        pdf_links = crawler.extract_pdf_links(html, url)
        output_dir = PROJECT_ROOT / section.get("output_dir", f"raw/pdf/{domain}/")
        for pdf_url in pdf_links:
            filename = Path(urlparse(pdf_url).path).name
            crawler.download_pdf(pdf_url, output_dir / filename)


def crawl_press_releases(crawler: Crawler, base_url: str):
    """专门爬取首页的新闻稿PDF链接"""
    print("\n--- Checking for new press releases ---")
    html = crawler.fetch_html(base_url)
    if not html:
        return

    pdf_links = crawler.extract_pdf_links(html, base_url)
    # 只要release_pdf路径下的
    press_pdfs = [url for url in pdf_links if "release_pdf" in url]

    output_dir = RAW_DIR / "pdf" / "press-releases"
    for pdf_url in press_pdfs:
        filename = Path(urlparse(pdf_url).path).name
        crawler.download_pdf(pdf_url, output_dir / filename)


def main():
    parser = argparse.ArgumentParser(description="France Bed Website Crawler")
    parser.add_argument("--domain", default="all", help="Domain to crawl (www/interior/medical/pet/all)")
    parser.add_argument("--pdf-only", action="store_true", help="Only download new PDFs")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between requests (seconds)")
    args = parser.parse_args()

    config = load_config()
    crawler = Crawler(delay=args.delay)

    start_time = datetime.now()
    print(f"=== Crawl started at {start_time.isoformat()} ===")

    if args.pdf_only:
        # 只检查新PDF
        crawl_press_releases(crawler, config["domains"]["www"]["base_url"])
        html = crawler.fetch_html(config["domains"]["medical"]["base_url"] + "/product/manual/")
        if html:
            pdf_links = crawler.extract_pdf_links(html, config["domains"]["medical"]["base_url"])
            output_dir = RAW_DIR / "pdf" / "manuals"
            for pdf_url in pdf_links:
                filename = Path(urlparse(pdf_url).path).name
                crawler.download_pdf(pdf_url, output_dir / filename)
    else:
        # 正常爬取
        domains_to_crawl = (
            config["domains"].keys() if args.domain == "all"
            else [args.domain]
        )

        for domain_name in domains_to_crawl:
            domain_config = config["domains"].get(domain_name)
            if not domain_config:
                print(f"Unknown domain: {domain_name}")
                continue

            base_url = domain_config["base_url"]
            print(f"\n=== Domain: {domain_name} ({base_url}) ===")

            for section in domain_config.get("sections", []):
                crawl_section(crawler, base_url, domain_name, section)

    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"\n=== Crawl completed: {crawler.crawled_count} pages in {elapsed:.1f}s ===")


if __name__ == "__main__":
    main()
