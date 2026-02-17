"""
知识转换器 — 将原始爬取内容转换为结构化知识文件

职责: raw/ 中的HTML/PDF → knowledge/ 中的Markdown文件
关键: 每种内容类型有不同的转换模板，确保知识文件格式一致

设计原则:
- 一个产品 = 一个.md文件（包含完整信息）
- 每个文件有标准化的YAML frontmatter（供索引和Agent使用）
- 文件路径本身就是分类信息（products/medical/care-beds/xxx.md）
"""

import re
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).parent.parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"


@dataclass
class ContentMeta:
    """从网页中提取的元数据"""
    title: str = ""
    url: str = ""
    domain: str = ""
    content_type: str = ""  # product | guide | faq | glossary | service | company | press
    category: str = ""
    subcategory: str = ""
    product_model: str = ""
    brand: str = ""
    publish_date: str = ""
    text_content: str = ""
    tables: list = None
    images_alt: list = None

    def __post_init__(self):
        if self.tables is None:
            self.tables = []
        if self.images_alt is None:
            self.images_alt = []


# ─── 分类器 ───

def classify_url(url: str) -> ContentMeta:
    """根据URL模式判断内容类型和分类"""
    meta = ContentMeta(url=url)

    if "medical.francebed.co.jp" in url:
        meta.domain = "medical"
        if "/product/" in url:
            meta.content_type = "product"
            meta.category = "medical"
            # 从URL提取子分类
            if "/kaigobed/" in url: meta.subcategory = "care-beds"
            elif "/kurumaisu/" in url: meta.subcategory = "wheelchairs"
            elif "/hokouki/" in url: meta.subcategory = "walkers"
            elif "/tokozure/" in url: meta.subcategory = "pressure-relief"
            elif "/haikai-kanchikiki/" in url: meta.subcategory = "monitoring"
            elif "/manual/" in url: meta.content_type = "manual"
        elif "/special/glossary/" in url:
            meta.content_type = "glossary"
        elif "/special/" in url:
            meta.content_type = "guide"
            meta.category = "care"
        elif "/faq/" in url:
            meta.content_type = "faq"
        elif "/service/" in url:
            meta.content_type = "service"

    elif "interior.francebed.co.jp" in url:
        meta.domain = "interior"
        if "/products/" in url:
            meta.content_type = "product"
            meta.category = "interior"
        elif "/nemurinavi/" in url:
            meta.content_type = "guide"
            meta.category = "sleep"
        elif "/brand_site/" in url:
            meta.content_type = "product"
            meta.category = "interior"
        elif "/spring/" in url:
            meta.content_type = "guide"
            meta.category = "choosing"

    elif "www.francebed.co.jp" in url:
        meta.domain = "www"
        if "/hotel/" in url:
            meta.content_type = "service"
        elif "/company/" in url:
            meta.content_type = "company"
        elif "/release_pdf/" in url:
            meta.content_type = "press"
        elif "/philosophy/" in url or "/history/" in url:
            meta.content_type = "company"

    elif "pet.francebed.co.jp" in url:
        meta.domain = "pet"
        meta.content_type = "product"
        meta.category = "pet"

    return meta


def extract_product_model(text: str) -> Optional[str]:
    """从文本中提取产品型号"""
    # 常见France Bed型号模式
    patterns = [
        r'[A-Z]{2,5}[-\s]?\d{3,5}[A-Z]?',  # FBN-640, SLM-015
        r'[A-Z]\d{4}',                        # A1234
    ]
    for p in patterns:
        match = re.search(p, text)
        if match:
            return match.group()
    return None


# ─── 内容提取 ───

def extract_from_html(html: str, meta: ContentMeta) -> ContentMeta:
    """从HTML中提取结构化内容"""
    soup = BeautifulSoup(html, "html.parser")

    # 提取标题
    title_tag = soup.find("title")
    meta.title = title_tag.get_text(strip=True) if title_tag else ""
    # 去掉常见后缀
    for suffix in ["| フランスベッド", "- フランスベッド", "【公式】フランスベッド"]:
        meta.title = meta.title.replace(suffix, "").strip()

    # 移除无关区域
    for sel in ["nav", "footer", "header", "script", "style", ".breadcrumb"]:
        for tag in soup.select(sel):
            tag.decompose()

    # 提取主内容
    main = (
        soup.select_one("main") or soup.select_one("#content")
        or soup.select_one(".main-content") or soup.select_one("article")
        or soup.body
    )

    if main:
        # 提取表格（保留结构）
        for table in main.find_all("table"):
            rows = []
            for tr in table.find_all("tr"):
                cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
                rows.append(cells)
            if rows:
                meta.tables.append(rows)

        # 提取图片alt文本
        for img in main.find_all("img", alt=True):
            alt = img.get("alt", "").strip()
            if alt and len(alt) > 2:
                meta.images_alt.append(alt)

        # 提取文本内容
        meta.text_content = main.get_text("\n", strip=True)

    # 提取产品型号
    if not meta.product_model:
        meta.product_model = extract_product_model(meta.text_content) or ""

    return meta


# ─── 知识文件生成 ───

def generate_frontmatter(meta: ContentMeta) -> str:
    """生成YAML frontmatter"""
    lines = ["---"]
    lines.append(f'title: "{meta.title}"')
    lines.append(f'content_type: "{meta.content_type}"')
    lines.append(f'domain: "{meta.domain}"')
    if meta.category:
        lines.append(f'category: "{meta.category}"')
    if meta.subcategory:
        lines.append(f'subcategory: "{meta.subcategory}"')
    if meta.product_model:
        lines.append(f'product_model: "{meta.product_model}"')
    if meta.brand:
        lines.append(f'brand: "{meta.brand}"')
    lines.append(f'source_url: "{meta.url}"')
    lines.append(f'last_crawled: "{datetime.now().strftime("%Y-%m-%d")}"')
    lines.append("---")
    return "\n".join(lines)


def generate_product_md(meta: ContentMeta) -> str:
    """生成产品知识文件"""
    parts = [generate_frontmatter(meta), ""]
    parts.append(f"# {meta.title}")
    parts.append("")

    # 正文
    parts.append(meta.text_content)
    parts.append("")

    # 表格（如果有规格表）
    if meta.tables:
        parts.append("## 仕様")
        for table in meta.tables:
            if len(table) > 1:
                header = table[0]
                parts.append("| " + " | ".join(header) + " |")
                parts.append("| " + " | ".join(["---"] * len(header)) + " |")
                for row in table[1:]:
                    # 补齐列数
                    while len(row) < len(header):
                        row.append("")
                    parts.append("| " + " | ".join(row[:len(header)]) + " |")
                parts.append("")

    return "\n".join(parts)


def generate_guide_md(meta: ContentMeta) -> str:
    """生成科普/指南知识文件"""
    parts = [generate_frontmatter(meta), ""]
    parts.append(f"# {meta.title}")
    parts.append("")
    parts.append(meta.text_content)
    return "\n".join(parts)


def generate_faq_md(meta: ContentMeta) -> str:
    """生成FAQ知识文件"""
    parts = [generate_frontmatter(meta), ""]
    parts.append(f"# FAQ: {meta.title}")
    parts.append("")
    parts.append(meta.text_content)
    return "\n".join(parts)


# ─── 主转换函数 ───

def transform_to_knowledge(url: str, html: str) -> tuple[Path, str]:
    """
    将爬取的HTML转换为知识文件

    Returns:
        (output_path, markdown_content)
    """
    meta = classify_url(url)
    meta = extract_from_html(html, meta)

    # 根据内容类型选择生成器
    generators = {
        "product": generate_product_md,
        "guide": generate_guide_md,
        "faq": generate_faq_md,
        "glossary": generate_guide_md,
        "service": generate_guide_md,
        "company": generate_guide_md,
        "press": generate_guide_md,
    }
    generator = generators.get(meta.content_type, generate_guide_md)
    content = generator(meta)

    # 确定输出路径
    output_path = determine_output_path(meta)

    return output_path, content


def determine_output_path(meta: ContentMeta) -> Path:
    """根据元数据确定知识文件存储路径"""
    # 清理文件名
    safe_title = re.sub(r'[^\w\s-]', '', meta.title)[:60].strip().replace(' ', '-').lower()
    if not safe_title:
        safe_title = "untitled"

    path_map = {
        "product": KNOWLEDGE_DIR / "products" / meta.category / (meta.subcategory or "general"),
        "guide": KNOWLEDGE_DIR / "guides" / (meta.category or "general"),
        "faq": KNOWLEDGE_DIR / "faq",
        "glossary": KNOWLEDGE_DIR / "glossary",
        "service": KNOWLEDGE_DIR / "services",
        "company": KNOWLEDGE_DIR / "company",
        "press": KNOWLEDGE_DIR / "press" / datetime.now().strftime("%Y"),
    }

    base_dir = path_map.get(meta.content_type, KNOWLEDGE_DIR / "other")
    base_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{safe_title}.md"
    if meta.product_model:
        filename = f"{meta.product_model.lower()}-{safe_title}.md"

    return base_dir / filename


# ─── 使用示例 ───
if __name__ == "__main__":
    import requests

    test_url = "https://medical.francebed.co.jp/special/glossary/"
    resp = requests.get(test_url)
    resp.encoding = "utf-8"

    output_path, content = transform_to_knowledge(test_url, resp.text)
    print(f"Output: {output_path}")
    print(f"Content preview:\n{content[:500]}...")
