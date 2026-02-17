"""
变更检测器 — 系统维护的核心组件

职责: 对比网页当前内容与上次快照的hash，发现变更/新增/消失的页面
结果: 生成 ChangeReport，驱动后续的更新流程

设计原则:
- 只hash"有意义"的内容区域，忽略导航栏/广告/时间戳
- 保存快照到 raw/snapshots/{domain}/{path}.hash
- 变更报告包含: changed / new / gone 三类
"""

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).parent.parent
SNAPSHOTS_DIR = PROJECT_ROOT / "raw" / "snapshots"
LOG_FILE = PROJECT_ROOT / "memory" / "learning-log.md"


@dataclass
class PageChange:
    url: str
    domain: str
    path: str
    change_type: str  # "changed" | "new" | "gone"
    old_hash: Optional[str] = None
    new_hash: Optional[str] = None
    detected_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ChangeReport:
    checked_at: str
    total_checked: int = 0
    changes: list[PageChange] = field(default_factory=list)

    @property
    def changed(self):
        return [c for c in self.changes if c.change_type == "changed"]

    @property
    def new(self):
        return [c for c in self.changes if c.change_type == "new"]

    @property
    def gone(self):
        return [c for c in self.changes if c.change_type == "gone"]

    @property
    def has_changes(self):
        return len(self.changes) > 0

    def summary(self) -> str:
        return (
            f"Checked {self.total_checked} pages: "
            f"{len(self.changed)} changed, "
            f"{len(self.new)} new, "
            f"{len(self.gone)} gone"
        )


def extract_main_content(html: str) -> str:
    """提取页面主要内容区域，忽略导航/广告/脚本等不稳定区域"""
    soup = BeautifulSoup(html, "html.parser")

    # 移除不稳定/无意义区域
    for selector in [
        "nav", "footer", "header",
        "script", "style", "noscript",
        ".ad", ".advertisement", ".banner",
        ".timestamp", ".date", ".breadcrumb",
        "#cookie-notice", ".sns-share",
    ]:
        for tag in soup.select(selector):
            tag.decompose()

    # 尝试找到主内容区域
    main = (
        soup.select_one("main")
        or soup.select_one("#content")
        or soup.select_one(".main-content")
        or soup.select_one("article")
        or soup.select_one("#main")
    )

    text = main.get_text(strip=True) if main else soup.get_text(strip=True)
    return text


def compute_content_hash(html: str) -> str:
    """计算内容hash（只关注有意义的文本）"""
    text = extract_main_content(html)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def get_snapshot_path(domain: str, url_path: str) -> Path:
    """将URL路径转为本地快照文件路径"""
    safe_path = url_path.strip("/").replace("/", "__") or "index"
    return SNAPSHOTS_DIR / domain / f"{safe_path}.hash"


def load_old_hash(domain: str, url_path: str) -> Optional[str]:
    """读取上次的快照hash"""
    snapshot_file = get_snapshot_path(domain, url_path)
    if snapshot_file.exists():
        return snapshot_file.read_text().strip()
    return None


def save_hash(domain: str, url_path: str, content_hash: str):
    """保存新的快照hash"""
    snapshot_file = get_snapshot_path(domain, url_path)
    snapshot_file.parent.mkdir(parents=True, exist_ok=True)
    snapshot_file.write_text(content_hash)


def fetch_page(url: str, timeout: int = 30) -> Optional[str]:
    """抓取页面HTML"""
    try:
        headers = {
            "User-Agent": "FranceBed-RAG-Bot/1.0 (Knowledge Base Updater)"
        }
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text
    except requests.RequestException as e:
        print(f"  [WARN] Failed to fetch {url}: {e}")
        return None


def check_url(domain: str, base_url: str, path: str) -> Optional[PageChange]:
    """检查单个URL是否有变更"""
    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    html = fetch_page(url)

    if html is None:
        # 页面无法访问
        old_hash = load_old_hash(domain, path)
        if old_hash:
            # 之前存在，现在消失了
            return PageChange(
                url=url, domain=domain, path=path,
                change_type="gone", old_hash=old_hash
            )
        return None

    new_hash = compute_content_hash(html)
    old_hash = load_old_hash(domain, path)

    if old_hash is None:
        # 新页面
        save_hash(domain, path, new_hash)
        return PageChange(
            url=url, domain=domain, path=path,
            change_type="new", new_hash=new_hash
        )

    if old_hash != new_hash:
        # 内容变更
        save_hash(domain, path, new_hash)
        return PageChange(
            url=url, domain=domain, path=path,
            change_type="changed", old_hash=old_hash, new_hash=new_hash
        )

    # 无变化
    return None


def check_domain(domain: str, base_url: str, paths: list[str]) -> ChangeReport:
    """检查一个域名下的所有路径"""
    report = ChangeReport(checked_at=datetime.now().isoformat())

    for path in paths:
        report.total_checked += 1
        change = check_url(domain, base_url, path)
        if change:
            report.changes.append(change)

    return report


def append_to_learning_log(report: ChangeReport):
    """将变更检测结果追加到learning-log.md"""
    if not report.has_changes:
        return

    entry = f"\n## {report.checked_at[:10]} — 自动变更检测\n\n"
    entry += f"检查了 {report.total_checked} 个页面\n\n"

    if report.changed:
        entry += "### 内容变更\n"
        for c in report.changed:
            entry += f"- [{c.path}]({c.url}) — hash: {c.old_hash} → {c.new_hash}\n"
        entry += "\n"

    if report.new:
        entry += "### 新发现页面\n"
        for c in report.new:
            entry += f"- [{c.path}]({c.url})\n"
        entry += "\n"

    if report.gone:
        entry += "### 页面消失 ⚠️\n"
        for c in report.gone:
            entry += f"- [{c.path}]({c.url}) — 需要人工确认\n"
        entry += "\n"

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(entry)


# ─── 使用示例 ───
if __name__ == "__main__":
    # 示例: 检查medical站的产品页
    paths = [
        "/product/kaigobed/",
        "/product/kurumaisu/",
        "/product/hokouki/",
        "/product/manual/",
        "/special/glossary/",
        "/faq/",
    ]

    report = check_domain(
        domain="medical",
        base_url="https://medical.francebed.co.jp",
        paths=paths
    )

    print(report.summary())
    append_to_learning_log(report)
