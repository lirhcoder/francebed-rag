#!/usr/bin/env python3
"""
France Bed 知识库检索 CLI

供 Claude Code 直接调用的检索工具，无需 API key。
Claude Code 自身担任 Router Agent 角色，此脚本只负责 ChromaDB+BM25 混合检索。

用法:
    python agents/search_cli.py <command> <query> [options]

Commands:
    products    搜索产品信息（床架/床垫/介护设备等）
    care        搜索介护知识（认知症/褥疮/轮椅等）
    guides      搜索选购指南和睡眠科普
    services    搜索服务流程（租赁/购买/改造等）
    company     搜索公司信息和新闻
    glossary    查找专业术语定义
    all         不限类型全局搜索

Options:
    --top N     返回结果数量（默认5）
    --category  产品分类过滤（interior/medical/hotel/pet）
    --verbose   显示详细分数信息

Examples:
    python agents/search_cli.py care "認知症 予防"
    python agents/search_cli.py products "電動ベッド" --category medical
    python agents/search_cli.py all "フランスベッド 歴史" --top 3
"""

import sys
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "pipeline"))

from index_builder import hybrid_search


# 每个命令对应的 content_type 过滤映射
COMMAND_FILTERS = {
    "products": {"content_type_filter": "product"},
    "care": None,       # 特殊处理：合并 guide + glossary + faq
    "guides": {"content_type_filter": "guide"},
    "services": {"content_type_filter": "service"},
    "company": None,    # 特殊处理：合并 company + press
    "glossary": {"content_type_filter": "glossary"},
    "all": {},          # 无过滤
}


def search_care(query: str, top_k: int) -> list[dict]:
    """介护知识搜索：合并 guide + glossary + faq 结果"""
    guide_results = hybrid_search(query, top_k=top_k, content_type_filter="guide")
    glossary_results = hybrid_search(query, top_k=2, content_type_filter="glossary")
    faq_results = hybrid_search(query, top_k=2, content_type_filter="faq")

    seen = set()
    merged = []
    for r in guide_results + glossary_results + faq_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return merged[:top_k]


def search_company(query: str, top_k: int) -> list[dict]:
    """公司信息搜索：合并 company + press 结果"""
    company_results = hybrid_search(query, top_k=top_k, content_type_filter="company")
    press_results = hybrid_search(query, top_k=2, content_type_filter="press")

    seen = set()
    merged = []
    for r in company_results + press_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return merged[:top_k]


def format_result(r: dict, idx: int, verbose: bool = False) -> str:
    """格式化单条结果为可读文本"""
    lines = []
    score_info = f" (score: {r['score']:.4f})" if verbose else ""
    title = r["metadata"].get("title", "")
    title_str = f" — {title}" if title else ""

    lines.append(f"[{idx}] {r['file_path']}{title_str}{score_info}")
    lines.append(f"    source: {r['metadata'].get('source_url', 'N/A')}")
    lines.append("")

    # 内容截取前500字符
    text = r["text"].strip()
    if len(text) > 500:
        text = text[:500] + "..."
    for line in text.split("\n"):
        lines.append(f"    {line}")

    lines.append("")
    return "\n".join(lines)


def main():
    args = sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    command = args[0]
    if command not in COMMAND_FILTERS:
        print(f"Unknown command: {command}")
        print(f"Available: {', '.join(COMMAND_FILTERS.keys())}")
        sys.exit(1)

    # 解析参数
    query_parts = []
    top_k = 5
    category = None
    verbose = False
    i = 1
    while i < len(args):
        if args[i] == "--top" and i + 1 < len(args):
            top_k = int(args[i + 1])
            i += 2
        elif args[i] == "--category" and i + 1 < len(args):
            category = args[i + 1]
            i += 2
        elif args[i] == "--verbose":
            verbose = True
            i += 1
        else:
            query_parts.append(args[i])
            i += 1

    query = " ".join(query_parts)
    if not query:
        print("Error: query is required")
        sys.exit(1)

    # 执行检索
    if command == "care":
        results = search_care(query, top_k)
    elif command == "company":
        results = search_company(query, top_k)
    else:
        filters = COMMAND_FILTERS[command].copy() if COMMAND_FILTERS[command] else {}
        if category:
            filters["category_filter"] = category
        results = hybrid_search(query, top_k=top_k, **filters)

    # 输出结果
    if not results:
        print(f"No results found for: {query}")
        sys.exit(0)

    print(f"Found {len(results)} results for: {query}\n")
    for idx, r in enumerate(results, 1):
        print(format_result(r, idx, verbose))


if __name__ == "__main__":
    main()
