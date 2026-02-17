"""
索引构建器 — 将 knowledge/ 文件转换为可检索的向量+关键词索引

支持两种模式:
- full_build: 全量重建（从knowledge/全部文件）
- incremental: 增量更新（只处理变更的文件）

设计原则:
- 向量库可以随时从 knowledge/ 重建（文件是唯一真相）
- 每个chunk都带有 file_path 指向源文件
- Metadata 用于 Agent 的精确过滤

存储层:
- ChromaDB: 向量检索（multilingual-e5-large, 1024维, 支持日语）
- BM25: 关键词检索（pickle序列化保存 — 本地构建的可信数据）
- 混合检索: RRF (Reciprocal Rank Fusion) 合并两路结果
"""

import hashlib
import json
import pickle  # pickle is safe here: only loading locally-built BM25 index, never untrusted data
import re
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

import yaml
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from rank_bm25 import BM25Okapi

PROJECT_ROOT = Path(__file__).parent.parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
INDEX_DIR = PROJECT_ROOT / "index"
MANIFEST_FILE = INDEX_DIR / "manifest.json"
CHROMA_DIR = INDEX_DIR / "chroma"
BM25_FILE = INDEX_DIR / "bm25.pkl"

COLLECTION_NAME = "francebed_knowledge"

# multilingual-e5-large: 1024维, 支持100+语言包括日语
# e5系列要求 query 前加 "query: ", document 前加 "passage: "
EMBEDDING_MODEL = "intfloat/multilingual-e5-large"
_embedding_fn = None


def get_embedding_fn():
    """延迟加载embedding模型（约2GB, 首次加载需要下载）"""
    global _embedding_fn
    if _embedding_fn is None:
        print("  Loading embedding model (multilingual-e5-large)...")
        _embedding_fn = SentenceTransformerEmbeddingFunction(
            model_name=EMBEDDING_MODEL,
        )
    return _embedding_fn


@dataclass
class Chunk:
    """一个可检索的知识块"""
    chunk_id: str
    text: str
    metadata: dict
    file_path: str  # 指向源 knowledge/ 文件


def parse_frontmatter(content: str) -> tuple[dict, str]:
    """解析Markdown文件的YAML frontmatter和正文"""
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            try:
                fm = yaml.safe_load(parts[1])
                body = parts[2].strip()
                return fm or {}, body
            except yaml.YAMLError:
                pass
    return {}, content


def chunk_product(body: str, metadata: dict, file_path: str) -> list[Chunk]:
    """产品文件的切分策略: 每个产品整体作为一个chunk（保持完整性）"""
    chunk_id = hashlib.md5(file_path.encode()).hexdigest()[:12]
    return [Chunk(
        chunk_id=chunk_id,
        text=body[:2000],
        metadata=metadata,
        file_path=file_path,
    )]


def chunk_guide(body: str, metadata: dict, file_path: str) -> list[Chunk]:
    """科普文章的切分策略: 按标题分节"""
    sections = re.split(r'\n(?=##?\s)', body)
    chunks = []

    for i, section in enumerate(sections):
        if len(section.strip()) < 50:
            continue
        chunk_id = hashlib.md5(f"{file_path}:{i}".encode()).hexdigest()[:12]
        section_title = section.split("\n")[0].strip("# ").strip()
        chunk_meta = {**metadata, "section": section_title, "chunk_index": str(i)}
        chunks.append(Chunk(
            chunk_id=chunk_id,
            text=section[:1500],
            metadata=chunk_meta,
            file_path=file_path,
        ))

    return chunks if chunks else chunk_product(body, metadata, file_path)


def chunk_faq(body: str, metadata: dict, file_path: str) -> list[Chunk]:
    """FAQ的切分策略: 每个QA对一个chunk"""
    qa_pairs = re.split(r'\n(?=(?:Q[:：]|##\s|【質問】))', body)
    chunks = []

    for i, qa in enumerate(qa_pairs):
        if len(qa.strip()) < 30:
            continue
        chunk_id = hashlib.md5(f"{file_path}:qa:{i}".encode()).hexdigest()[:12]
        chunks.append(Chunk(
            chunk_id=chunk_id,
            text=qa[:1000],
            metadata={**metadata, "chunk_type": "qa", "chunk_index": str(i)},
            file_path=file_path,
        ))

    return chunks if chunks else chunk_product(body, metadata, file_path)


def chunk_glossary(body: str, metadata: dict, file_path: str) -> list[Chunk]:
    """术语辞典的切分策略: 每个术语一个chunk"""
    terms = re.split(r'\n(?=##\s)', body)
    chunks = []

    for i, term in enumerate(terms):
        if len(term.strip()) < 20:
            continue
        term_name = term.split("\n")[0].strip("# ").strip()
        chunk_id = hashlib.md5(f"{file_path}:term:{term_name}".encode()).hexdigest()[:12]
        chunks.append(Chunk(
            chunk_id=chunk_id,
            text=term[:800],
            metadata={**metadata, "chunk_type": "definition", "term": term_name},
            file_path=file_path,
        ))

    return chunks if chunks else chunk_product(body, metadata, file_path)


# ─── Chunking策略路由 ───

CHUNKERS = {
    "product": chunk_product,
    "guide": chunk_guide,
    "faq": chunk_faq,
    "glossary": chunk_glossary,
    "service": chunk_guide,
    "company": chunk_guide,
    "press": chunk_product,
}


def process_file(file_path: Path) -> list[Chunk]:
    """处理单个knowledge文件，生成chunks"""
    content = file_path.read_text(encoding="utf-8")
    frontmatter, body = parse_frontmatter(content)

    if not body.strip():
        return []

    content_type = frontmatter.get("content_type", "guide")
    metadata = {
        "file_path": str(file_path.relative_to(PROJECT_ROOT)),
        "title": frontmatter.get("title", ""),
        "content_type": content_type,
        "domain": frontmatter.get("domain", ""),
        "category": frontmatter.get("category", ""),
        "subcategory": frontmatter.get("subcategory", ""),
        "product_model": frontmatter.get("product_model", ""),
        "brand": frontmatter.get("brand", ""),
        "source_url": frontmatter.get("source_url", ""),
        "last_crawled": frontmatter.get("last_crawled", ""),
    }

    chunker = CHUNKERS.get(content_type, chunk_guide)
    return chunker(body, metadata, str(file_path.relative_to(PROJECT_ROOT)))


# ─── ChromaDB 操作 ───

def get_chroma_collection() -> chromadb.Collection:
    """获取或创建ChromaDB collection（使用multilingual-e5-large）"""
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=get_embedding_fn(),
    )


def upsert_to_chroma(chunks: list[Chunk]):
    """将chunks写入ChromaDB"""
    if not chunks:
        return
    collection = get_chroma_collection()

    batch_size = 500
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        # ChromaDB要求metadata值为str/int/float/bool
        clean_metas = []
        for c in batch:
            clean = {}
            for k, v in c.metadata.items():
                if v is None:
                    clean[k] = ""
                elif isinstance(v, (list, dict)):
                    clean[k] = json.dumps(v, ensure_ascii=False)
                else:
                    clean[k] = str(v)
            clean_metas.append(clean)

        # e5系列模型要求document前加 "passage: " 前缀
        documents = [f"passage: {c.text}" for c in batch]
        collection.upsert(
            ids=[c.chunk_id for c in batch],
            documents=documents,
            metadatas=clean_metas,
        )
        print(f"    ChromaDB upsert batch {i // batch_size + 1}: {len(batch)} chunks")


def delete_from_chroma(file_paths: list[str]):
    """从ChromaDB删除指定file_path的chunks"""
    if not file_paths:
        return
    collection = get_chroma_collection()
    for fp in file_paths:
        results = collection.get(where={"file_path": fp})
        if results["ids"]:
            collection.delete(ids=results["ids"])
            print(f"    ChromaDB deleted {len(results['ids'])} chunks from {fp}")


def reset_chroma():
    """清空并重建ChromaDB collection"""
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=get_embedding_fn(),
    )


# ─── BM25 操作 ───

def tokenize_japanese(text: str) -> list[str]:
    """简单的日文分词（按字符n-gram + 空格分词混合）"""
    tokens = re.findall(r'[\w]+', text.lower())
    bigrams = []
    for token in tokens:
        if any('\u3000' <= c <= '\u9fff' or '\uff00' <= c <= '\uffef' for c in token):
            for j in range(len(token) - 1):
                bigrams.append(token[j:j+2])
    return tokens + bigrams


def build_bm25_index(chunks: list[Chunk]):
    """构建BM25索引并保存到本地文件"""
    if not chunks:
        return

    corpus = [tokenize_japanese(c.text) for c in chunks]
    bm25 = BM25Okapi(corpus)

    # BM25索引数据（本地构建，仅本地加载，pickle是安全的）
    bm25_data = {
        "bm25": bm25,
        "chunk_ids": [c.chunk_id for c in chunks],
        "chunk_texts": [c.text for c in chunks],
        "chunk_metadatas": [c.metadata for c in chunks],
    }

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with open(BM25_FILE, "wb") as f:
        pickle.dump(bm25_data, f)

    print(f"    BM25 index saved: {len(chunks)} documents")


def load_bm25_index() -> Optional[dict]:
    """加载本地构建的BM25索引"""
    if not BM25_FILE.exists():
        return None
    with open(BM25_FILE, "rb") as f:
        return pickle.load(f)


# ─── 混合检索 ───

def hybrid_search(
    query: str,
    top_k: int = 5,
    content_type_filter: Optional[str] = None,
    category_filter: Optional[str] = None,
) -> list[dict]:
    """
    混合检索: ChromaDB向量检索 + BM25关键词检索，用RRF合并

    Returns:
        list[dict]: 每个结果包含 file_path, text, score, metadata
    """
    where_filter = None
    conditions = []
    if content_type_filter:
        conditions.append({"content_type": content_type_filter})
    if category_filter:
        conditions.append({"category": category_filter})
    if len(conditions) == 1:
        where_filter = conditions[0]
    elif len(conditions) > 1:
        where_filter = {"$and": conditions}

    # 1. ChromaDB 向量检索
    vector_results = {}
    try:
        collection = get_chroma_collection()
        # e5系列模型要求query前加 "query: " 前缀
        chroma_kwargs = {
            "query_texts": [f"query: {query}"],
            "n_results": min(top_k * 3, 20),
        }
        if where_filter:
            chroma_kwargs["where"] = where_filter

        results = collection.query(**chroma_kwargs)

        for rank, (doc_id, doc, meta, dist) in enumerate(zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        )):
            # strip "passage: " prefix added during indexing
            clean_doc = doc[9:] if doc.startswith("passage: ") else doc
            vector_results[doc_id] = {
                "text": clean_doc,
                "metadata": meta,
                "vector_rank": rank,
                "distance": dist,
            }
    except Exception as e:
        print(f"  ChromaDB search error: {e}")

    # 2. BM25 关键词检索
    bm25_results = {}
    bm25_data = load_bm25_index()
    if bm25_data:
        query_tokens = tokenize_japanese(query)
        scores = bm25_data["bm25"].get_scores(query_tokens)

        scored_indices = sorted(
            enumerate(scores), key=lambda x: x[1], reverse=True
        )[:top_k * 3]

        for rank, (idx, score) in enumerate(scored_indices):
            if score <= 0:
                continue
            chunk_id = bm25_data["chunk_ids"][idx]
            meta = bm25_data["chunk_metadatas"][idx]

            if content_type_filter and meta.get("content_type") != content_type_filter:
                continue
            if category_filter and meta.get("category") != category_filter:
                continue

            bm25_results[chunk_id] = {
                "text": bm25_data["chunk_texts"][idx],
                "metadata": meta,
                "bm25_rank": rank,
                "bm25_score": float(score),
            }

    # 3. RRF 合并
    k = 60  # RRF constant
    all_ids = set(vector_results.keys()) | set(bm25_results.keys())
    merged = []

    for chunk_id in all_ids:
        rrf_score = 0.0
        text = ""
        metadata = {}

        if chunk_id in vector_results:
            vr = vector_results[chunk_id]
            rrf_score += 1.0 / (k + vr["vector_rank"])
            text = vr["text"]
            metadata = vr["metadata"]

        if chunk_id in bm25_results:
            br = bm25_results[chunk_id]
            rrf_score += 1.0 / (k + br["bm25_rank"])
            if not text:
                text = br["text"]
                metadata = br["metadata"]

        merged.append({
            "chunk_id": chunk_id,
            "file_path": metadata.get("file_path", ""),
            "text": text,
            "score": rrf_score,
            "metadata": metadata,
        })

    merged.sort(key=lambda x: x["score"], reverse=True)
    return merged[:top_k]


# ─── 索引构建 ───

def load_manifest() -> dict:
    if MANIFEST_FILE.exists():
        return json.loads(MANIFEST_FILE.read_text())
    return {"files": {}, "last_full_build": None}


def save_manifest(manifest: dict):
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))


def get_file_hash(file_path: Path) -> str:
    return hashlib.md5(file_path.read_bytes()).hexdigest()[:12]


def find_changed_files(manifest: dict) -> tuple[list[Path], list[str]]:
    current_files = {}
    for md_file in KNOWLEDGE_DIR.rglob("*.md"):
        rel_path = str(md_file.relative_to(PROJECT_ROOT))
        current_files[rel_path] = get_file_hash(md_file)

    changed = []
    for rel_path, file_hash in current_files.items():
        old_hash = manifest["files"].get(rel_path)
        if old_hash != file_hash:
            changed.append(PROJECT_ROOT / rel_path)

    deleted = [
        path for path in manifest["files"]
        if path not in current_files
    ]

    return changed, deleted


def full_build():
    """全量构建索引"""
    print("=== Full Index Build ===")
    print(f"Knowledge dir: {KNOWLEDGE_DIR}")
    print(f"Index dir: {INDEX_DIR}")

    print("\n[1/4] Resetting ChromaDB...")
    reset_chroma()

    print("\n[2/4] Processing knowledge files...")
    all_chunks = []
    manifest = {"files": {}, "last_full_build": datetime.now().isoformat()}

    for md_file in sorted(KNOWLEDGE_DIR.rglob("*.md")):
        if md_file.name.startswith("_"):
            continue
        chunks = process_file(md_file)
        all_chunks.extend(chunks)
        rel_path = str(md_file.relative_to(PROJECT_ROOT))
        manifest["files"][rel_path] = get_file_hash(md_file)
        print(f"  {rel_path}: {len(chunks)} chunks")

    print(f"\n[3/4] Writing to ChromaDB ({len(all_chunks)} chunks)...")
    upsert_to_chroma(all_chunks)

    print(f"\n[4/4] Building BM25 index...")
    build_bm25_index(all_chunks)

    save_manifest(manifest)
    print(f"\n=== Done ===")
    print(f"Total: {len(all_chunks)} chunks from {len(manifest['files'])} files")
    print(f"ChromaDB: {CHROMA_DIR}")
    print(f"BM25: {BM25_FILE}")
    return all_chunks


def incremental_build():
    """增量构建索引"""
    print("=== Incremental Index Build ===")
    manifest = load_manifest()
    changed_files, deleted_files = find_changed_files(manifest)

    if not changed_files and not deleted_files:
        print("No changes detected.")
        return []

    if deleted_files:
        print(f"Deleting {len(deleted_files)} removed files from index...")
        delete_from_chroma(deleted_files)
        for deleted in deleted_files:
            del manifest["files"][deleted]
            print(f"  [DELETE] {deleted}")

    new_chunks = []
    if changed_files:
        print(f"Processing {len(changed_files)} changed files...")
        changed_paths = [str(f.relative_to(PROJECT_ROOT)) for f in changed_files]
        delete_from_chroma(changed_paths)

        for file_path in changed_files:
            chunks = process_file(file_path)
            new_chunks.extend(chunks)
            rel_path = str(file_path.relative_to(PROJECT_ROOT))
            manifest["files"][rel_path] = get_file_hash(file_path)
            print(f"  [UPDATE] {rel_path}: {len(chunks)} chunks")

        upsert_to_chroma(new_chunks)

    # BM25需要全量重建（BM25Okapi不支持增量）
    print("Rebuilding BM25 index (full)...")
    all_chunks = []
    for md_file in sorted(KNOWLEDGE_DIR.rglob("*.md")):
        if md_file.name.startswith("_"):
            continue
        all_chunks.extend(process_file(md_file))
    build_bm25_index(all_chunks)

    save_manifest(manifest)
    print(f"\nUpdated: {len(new_chunks)} chunks, Deleted: {len(deleted_files)} files")
    return new_chunks


if __name__ == "__main__":
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "full":
        full_build()
    elif mode == "incremental":
        incremental_build()
    elif mode == "search":
        query = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "電動ベッド 介護"
        print(f"Searching: {query}\n")
        results = hybrid_search(query, top_k=5)
        for i, r in enumerate(results):
            print(f"[{i+1}] score={r['score']:.4f} | {r['file_path']}")
            print(f"    {r['text'][:100]}...")
            print()
    else:
        print("Usage: python index_builder.py [full|incremental|search <query>]")
