"""
Router Agent — 查询意图分析与路由

接收用户查询 → Claude tool_use 选择检索工具 → hybrid_search 执行 → 整合结果回答

使用 Claude API 的 tool_use 模式:
- Claude 根据用户问题选择合适的检索工具
- 每个工具对应不同的 content_type/category 过滤
- 后端统一使用 ChromaDB+BM25 混合检索
"""

import json
import sys
from pathlib import Path
from typing import Optional

import anthropic

# 确保可以导入 pipeline 模块
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "pipeline"))

from index_builder import hybrid_search

# ─── Agent 工具定义 ───

ROUTER_TOOLS = [
    {
        "name": "search_products",
        "description": (
            "搜索France Bed的产品信息。用于回答产品规格、型号、对比等问题。"
            "覆盖: 家居床架/床垫/沙发、介护床/轮椅/步行器、酒店用床、宠物家具。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "产品相关的搜索查询"},
                "product_model": {"type": "string", "description": "产品型号(如果用户指定了)"},
                "category": {
                    "type": "string",
                    "description": "产品分类",
                    "enum": ["interior", "medical", "hotel", "pet", "all"]
                },
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_care_knowledge",
        "description": (
            "搜索介护/护理相关知识。用于回答认知症、褥疮、翻身、徘徊等介护话题。"
            "也可以基于症状推荐适合的介护产品。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "介护知识相关的搜索查询"},
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_guides",
        "description": (
            "搜索选购指南和睡眠科普。用于帮助用户选择合适的产品，"
            "或回答睡眠质量、床垫选择、枕头选择等科普问题。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "选购/科普相关的搜索查询"},
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_services",
        "description": (
            "搜索服务流程信息。用于回答租赁流程、购买方式、住宅改造、"
            "酒店事业、亚麻供应等服务相关问题。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "服务相关的搜索查询"},
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_company",
        "description": (
            "搜索France Bed公司信息。用于回答公司历史、理念、品牌、"
            "关联企业、最新新闻等问题。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "公司信息相关的搜索查询"},
            },
            "required": ["query"]
        }
    },
    {
        "name": "lookup_glossary",
        "description": (
            "查找专业术语的定义。用于解释介护/福祉/寝具领域的专业用语。"
            "优先使用此工具回答'XXXとは'类的定义问题。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "term": {"type": "string", "description": "要查找的术语"},
            },
            "required": ["term"]
        }
    },
]


# ─── 检索实现（基于ChromaDB + BM25混合检索）───

def _format_results(results: list[dict]) -> list[dict]:
    """格式化检索结果，供Claude tool_result使用"""
    formatted = []
    for r in results:
        formatted.append({
            "file": r["file_path"],
            "content": r["text"][:3000],
            "score": round(r["score"], 4),
            "title": r["metadata"].get("title", ""),
        })
    return formatted


def handle_search_products(args: dict) -> list[dict]:
    query = args["query"]
    category = args.get("category", "all")
    product_model = args.get("product_model")

    if product_model:
        query = f"{product_model} {query}"

    cat_filter = category if category != "all" else None
    results = hybrid_search(
        query=query,
        top_k=5,
        content_type_filter="product",
        category_filter=cat_filter,
    )
    return _format_results(results)


def handle_search_care(args: dict) -> list[dict]:
    query = args["query"]
    care_results = hybrid_search(query, top_k=3, content_type_filter="guide")
    glossary_results = hybrid_search(query, top_k=1, content_type_filter="glossary")
    faq_results = hybrid_search(query, top_k=1, content_type_filter="faq")

    seen = set()
    merged = []
    for r in care_results + glossary_results + faq_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return _format_results(merged[:5])


def handle_search_guides(args: dict) -> list[dict]:
    query = args["query"]
    guide_results = hybrid_search(query, top_k=4, content_type_filter="guide")
    faq_results = hybrid_search(query, top_k=1, content_type_filter="faq")

    seen = set()
    merged = []
    for r in guide_results + faq_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return _format_results(merged[:5])


def handle_search_services(args: dict) -> list[dict]:
    return _format_results(
        hybrid_search(args["query"], top_k=5, content_type_filter="service")
    )


def handle_search_company(args: dict) -> list[dict]:
    company_results = hybrid_search(args["query"], top_k=3, content_type_filter="company")
    press_results = hybrid_search(args["query"], top_k=2, content_type_filter="press")

    seen = set()
    merged = []
    for r in company_results + press_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return _format_results(merged[:5])


def handle_lookup_glossary(args: dict) -> list[dict]:
    return _format_results(
        hybrid_search(args["term"], top_k=3, content_type_filter="glossary")
    )


TOOL_HANDLERS = {
    "search_products": handle_search_products,
    "search_care_knowledge": handle_search_care,
    "search_guides": handle_search_guides,
    "search_services": handle_search_services,
    "search_company": handle_search_company,
    "lookup_glossary": handle_lookup_glossary,
}


# ─── Agent 主循环 ───

SYSTEM_PROMPT = """あなたはフランスベッド株式会社の製品・サービスに関する質問に答える
AIアシスタントです。

以下のツールを使って、知識ベースから情報を検索し、正確で役立つ回答を提供してください。

重要なルール:
1. 必ずツールで検索してから回答すること（推測で答えない）
2. 情報源のファイルパスを回答に含めること
3. 知識ベースにない情報は「公式サイトをご確認ください」と案内すること
4. 製品型番が含まれる質問は search_products の product_model パラメータを使うこと
5. 「〜とは」という定義質問は lookup_glossary を最初に使うこと
6. 回答は日本語で行うこと
7. 複数の情報源がある場合は、最も関連性の高いものを優先すること
"""


def run_agent(user_query: str, max_turns: int = 5, verbose: bool = False) -> str:
    """
    Router Agent のメインループ

    Claude が tool_use で検索を呼び出し → 結果を受け取り → 回答を生成
    """
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user_query}]

    for turn in range(max_turns):
        if verbose:
            print(f"  [Turn {turn + 1}] Calling Claude...")

        response = client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=ROUTER_TOOLS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            text_blocks = [b.text for b in response.content if b.type == "text"]
            return "\n".join(text_blocks)

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    if verbose:
                        print(f"  [Tool] {block.name}({json.dumps(block.input, ensure_ascii=False)[:100]})")

                    handler = TOOL_HANDLERS.get(block.name)
                    if handler:
                        result = handler(block.input)
                        result_json = json.dumps(result, ensure_ascii=False)

                        if verbose:
                            print(f"  [Result] {len(result)} items, {len(result_json)} chars")

                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result_json[:8000],
                        })
                    else:
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": f"Unknown tool: {block.name}",
                            "is_error": True,
                        })

            messages.append({"role": "user", "content": tool_results})

    return "申し訳ございません。回答の生成中に問題が発生しました。"


# ─── CLI入口 ───

if __name__ == "__main__":
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = input("質問を入力してください: ")

    print(f"\n検索中...\n")
    answer = run_agent(query, verbose=True)
    print(f"\n{'='*60}")
    print(answer)
