# France Bed — 文件核心 Agent 检索系统架构

## 设计哲学

```
文件 = 唯一真相源 (Single Source of Truth)
向量索引 = 只是文件的"目录"，可随时重建
Agent = 知道去哪类文件找答案的专家
```

**核心原则**:
- 每一条知识都以可读文件形式存在（Markdown / JSON）
- 向量数据库是文件的索引，不是知识的存储
- 删掉向量库，从文件重建 = 零知识损失
- Agent 不是万能搜索器，而是"知道该看哪个文件夹"的领域专家

---

## 目录结构

```
francebed/
├── ARCHITECTURE.md              ← 你正在看的文件
├── config/
│   ├── domains.yaml             ← 域名配置 & 爬取规则
│   ├── agents.yaml              ← Agent定义 & 路由规则
│   └── schedule.yaml            ← 更新调度配置
│
├── knowledge/                   ← ★ 核心知识库（文件=真相）
│   ├── products/                ← 产品知识
│   │   ├── interior/            ← 家居产品
│   │   │   ├── bed-frames/
│   │   │   │   ├── _index.json          ← 本目录产品索引
│   │   │   │   ├── grandy-01f.md        ← 单产品一个文件
│   │   │   │   └── ...
│   │   │   ├── mattresses/
│   │   │   ├── sofas/
│   │   │   ├── reclining-beds/
│   │   │   ├── bedding/
│   │   │   └── ...
│   │   ├── medical/             ← 介护/医疗产品
│   │   │   ├── care-beds/
│   │   │   ├── wheelchairs/
│   │   │   ├── walkers/
│   │   │   ├── pressure-relief/
│   │   │   ├── monitoring/
│   │   │   └── ...
│   │   ├── hotel/               ← 酒店用产品
│   │   └── pet/                 ← 宠物产品
│   │
│   ├── guides/                  ← 科普/指南知识
│   │   ├── sleep/               ← 睡眠科普（来自nemurinavi）
│   │   ├── care/                ← 介护科普（来自special/column）
│   │   ├── choosing/            ← 选购指南
│   │   └── safety/              ← 安全使用指南
│   │
│   ├── glossary/                ← 术语辞典
│   │   ├── _index.json          ← 全术语索引
│   │   ├── care-terms.md        ← 介护用语
│   │   ├── product-terms.md     ← 产品用语
│   │   └── brand-terms.md       ← 品牌用语
│   │
│   ├── faq/                     ← FAQ知识
│   │   ├── rental.md
│   │   ├── products.md
│   │   ├── sleep.md
│   │   └── care.md
│   │
│   ├── company/                 ← 企业信息
│   │   ├── overview.md
│   │   ├── history.md
│   │   ├── philosophy.md
│   │   └── brands.md
│   │
│   ├── services/                ← 服务流程
│   │   ├── rental-flow.md
│   │   ├── purchase-flow.md
│   │   ├── reform-flow.md
│   │   ├── hotel-service.md
│   │   └── linen-service.md
│   │
│   └── press/                   ← 新闻稿（按年份）
│       ├── 2025/
│       ├── 2024/
│       └── .../
│
├── raw/                         ← 原始爬取数据（不进入向量库）
│   ├── html/                    ← 原始HTML缓存
│   │   ├── www/
│   │   ├── interior/
│   │   ├── medical/
│   │   └── pet/
│   ├── pdf/                     ← 原始PDF文件
│   │   ├── manuals/
│   │   └── press-releases/
│   └── snapshots/               ← 页面快照（用于变更检测）
│       └── {domain}/{path}.hash
│
├── index/                       ← 向量索引 & 搜索索引
│   ├── vectors/                 ← 向量数据库文件
│   ├── bm25/                    ← BM25关键词索引
│   └── manifest.json            ← 索引清单（哪些文件已索引）
│
├── pipeline/                    ← 数据处理管道
│   ├── crawl.py                 ← 爬虫主程序
│   ├── extract.py               ← 内容提取（HTML→MD, PDF→MD）
│   ├── transform.py             ← 知识结构化（raw→knowledge）
│   ├── index_builder.py         ← 向量索引构建
│   ├── diff_detector.py         ← 变更检测
│   └── scheduler.py             ← 定时任务调度
│
├── agents/                      ← Agent定义
│   ├── router.py                ← 查询路由器（总调度）
│   ├── product_agent.py         ← 产品专家Agent
│   ├── care_agent.py            ← 介护知识Agent
│   ├── guide_agent.py           ← 选购/科普Agent
│   ├── service_agent.py         ← 服务流程Agent
│   ├── company_agent.py         ← 企业信息Agent
│   └── update_agent.py          ← 更新维护Agent
│
├── memory/                      ← 系统元数据（已有）
│   ├── site-architecture.md
│   ├── resource-inventory.md
│   ├── terminology.md
│   ├── learning-log.md
│   └── qa-test-set.md
│
└── tests/                       ← 质量验证
    ├── test_retrieval.py        ← 检索准确性测试
    ├── test_freshness.py        ← 数据时效性测试
    └── fixtures/                ← 测试用例
        └── qa_pairs.json        ← 标准问答对
```

---

## 知识文件格式规范

### 产品文件 (`knowledge/products/**/*.md`)

```markdown
---
id: "FBN-640"
name: "自動寝返り支援ベッド FBN-640"
name_en: "Auto Turn-over Support Bed FBN-640"
category: "medical/care-beds"
brand: "FranceBed"
source_urls:
  - "https://medical.francebed.co.jp/brand_site/negaeri/"
  - "https://medical.francebed.co.jp/product/kaigobed/..."
source_pdfs:
  - "raw/pdf/manuals/FBN-640_manual.pdf"
target_audience: ["caregiver", "medical_facility"]
insurance_applicable: true
last_crawled: "2026-02-17"
content_hash: "a3f2e8..."
---

# 自動寝返り支援ベッド FBN-640

## 概要
[产品一句话描述]

## 特徴
- [特征1]
- [特征2]

## 仕様
| 項目 | 値 |
|------|-----|
| サイズ | ... |
| 重量 | ... |
| 耐荷重 | ... |

## 使用方法
[简要操作说明]

## 安全上の注意
[安全注意事项]

## 関連製品
- [[FBN-xxx]] - [关联产品]
```

### 科普文件 (`knowledge/guides/**/*.md`)

```markdown
---
title: "褥瘡（床ずれ）の予防と対策"
category: "care/pressure-ulcer"
source_url: "https://medical.francebed.co.jp/special/column/category/bedsore/..."
related_products: ["tokozure-mattress-*"]
target_audience: ["caregiver", "family"]
last_crawled: "2026-02-17"
content_hash: "b4c1d9..."
---

# 褥瘡（床ずれ）の予防と対策

## [文章内容...]

## 関連する質問
- Q: 褥瘡予防に適したマットレスは？ → products/medical/pressure-relief/
- Q: 体位変換の頻度は？ → guides/care/position-change.md
```

### 术语文件 (`knowledge/glossary/*.md`)

```markdown
---
type: glossary
domain: care
last_updated: "2026-02-17"
---

## 褥瘡（じょくそう）
**英語**: Pressure Ulcer / Bedsore
**定義**: 長時間同じ姿勢で寝ていることで、体の一部に圧力がかかり続け、
皮膚や皮下組織が損傷すること。
**関連製品カテゴリ**: products/medical/pressure-relief/
**関連ガイド**: guides/care/pressure-ulcer-prevention.md

## 介護保険（かいごほけん）
**英語**: Long-term Care Insurance
**定義**: ...
```

---

## Agent 系统设计

### 查询路由架构

```
用户查询
    │
    ▼
┌─────────────┐
│ Router Agent │  ← 分析意图，路由到专家Agent
└──────┬──────┘
       │ 判断查询类型
       ├─────────────────────────────────────────┐
       │                                         │
       ▼                                         ▼
  单Agent直接回答                          多Agent协作回答
       │                                         │
  ┌────┴────┐                          ┌────┴────────┐
  │ 精确查询 │                          │  复合查询    │
  │ "FBN-640 │                          │ "腰痛に合う  │
  │  の仕様" │                          │  ベッドは？" │
  └────┬────┘                          └────┬────────┘
       │                                    │
       ▼                                    ├→ Guide Agent (症状→需求)
  Product Agent                             ├→ Product Agent (需求→产品)
  → knowledge/products/                     └→ FAQ Agent (补充QA)
    で直接検索                                  → 結果を統合して回答
```

### Agent 定义

#### 1. Router Agent（路由总调度）
```yaml
role: 分析用户查询意图，路由到合适的专家Agent
strategy:
  - 关键词匹配: 型号 → Product Agent
  - 意图分类:
      产品查询 → Product Agent
      选购建议 → Guide Agent + Product Agent
      操作问题 → Product Agent (manual section)
      服务咨询 → Service Agent
      术语解释 → 先查 Glossary, 再补充
      企业信息 → Company Agent
      综合问题 → 多Agent协作
  - 日文特殊处理:
      片假名型号 → 精确匹配模式
      口语化表达 → 术语映射后再路由
```

#### 2. Product Agent（产品专家）
```yaml
role: 回答产品相关问题
knowledge_dirs:
  - knowledge/products/**
search_strategy:
  - 型号查询: 精确匹配 _index.json → 读取对应 .md
  - 分类查询: 遍历 category 目录 → 汇总
  - 特征查询: 向量检索 + BM25混合
  - 比较查询: 读取多个产品文件 → 对比表格
fallback: "该产品暂无详细信息，建议访问 [source_url]"
```

#### 3. Care Agent（介护知识专家）
```yaml
role: 回答介护/护理相关知识问题
knowledge_dirs:
  - knowledge/guides/care/**
  - knowledge/glossary/care-terms.md
  - knowledge/faq/care.md
  - knowledge/products/medical/** (作为产品推荐补充)
capabilities:
  - 症状→产品推荐的推理链
  - 介护流程解释
  - 术语解释 (先查glossary)
```

#### 4. Guide Agent（选购/科普顾问）
```yaml
role: 帮助用户选择合适的产品
knowledge_dirs:
  - knowledge/guides/sleep/**
  - knowledge/guides/choosing/**
  - knowledge/faq/sleep.md
  - knowledge/faq/products.md
chain_of_thought:
  1. 理解用户需求/困扰
  2. 从guides中找到相关科普
  3. 映射到产品特征要求
  4. 调用Product Agent获取具体推荐
```

#### 5. Service Agent（服务流程专家）
```yaml
role: 解答服务流程、租赁、购买等问题
knowledge_dirs:
  - knowledge/services/**
  - knowledge/faq/rental.md
```

#### 6. Company Agent（企业信息）
```yaml
role: 回答关于France Bed公司的问题
knowledge_dirs:
  - knowledge/company/**
  - knowledge/press/** (最新动态)
```

#### 7. Update Agent（更新维护专用）
```yaml
role: 检测网站变更，触发知识更新
capabilities:
  - 定期爬取 → 对比hash → 发现变更
  - 新页面 → 自动分类 → 生成知识文件
  - 页面消失 → 标记archived
  - PDF更新 → 重新提取文本
```

---

## 数据管道流程

### 初始建库流程

```
                   ┌──────────────┐
                   │   crawl.py   │  抓取原始HTML/PDF
                   └──────┬───────┘
                          │
                          ▼
                   ┌──────────────┐
                   │  raw/html/   │  保存原始文件
                   │  raw/pdf/    │  + 计算content_hash
                   └──────┬───────┘
                          │
                          ▼
                   ┌──────────────┐
                   │ extract.py   │  HTML→纯文本, PDF→文本
                   └──────┬───────┘  保留结构(标题/表格/列表)
                          │
                          ▼
                   ┌──────────────┐
                   │transform.py  │  按模板生成knowledge/*.md
                   └──────┬───────┘  填充frontmatter元数据
                          │
                          ▼
                   ┌──────────────┐
                   │knowledge/**  │  ★ 可读的知识文件
                   └──────┬───────┘
                          │
                          ▼
                   ┌──────────────┐
                   │index_builder │  切分chunk → embedding
                   │    .py       │  → 写入向量库 + BM25
                   └──────┬───────┘
                          │
                          ▼
                   ┌──────────────┐
                   │  index/      │  向量索引 + 关键词索引
                   └──────────────┘
```

### 增量更新流程（核心）

```
┌─────────────────────────────────────────────────────────┐
│                    定时触发 (scheduler.py)                │
│                    每日/每周/每月                          │
└─────────────────────────┬───────────────────────────────┘
                          │
                          ▼
                ┌───────────────────┐
                │  diff_detector.py │
                │                   │
                │  1. 重新抓取目标URL│
                │  2. 计算新hash     │
                │  3. 对比 snapshots/│
                │     中的旧hash     │
                └─────────┬─────────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
              ▼           ▼           ▼
         无变化      内容更新      新页面/消失
         (skip)         │           │
                        ▼           ▼
                 ┌────────────┐ ┌────────────┐
                 │更新knowledge│ │新建/归档    │
                 │文件的变更部分│ │knowledge文件│
                 └──────┬─────┘ └──────┬─────┘
                        │              │
                        ▼              ▼
                 ┌──────────────────────────┐
                 │  仅对变更文件重建索引      │
                 │  (增量索引，不全量重建)     │
                 └──────────────────────────┘
                        │
                        ▼
                 ┌──────────────────────────┐
                 │  写入 learning-log.md     │
                 │  记录本次更新内容          │
                 └──────────────────────────┘
```

---

## 变更检测策略

### 按内容类型的检测频率

| 内容类型 | 检测频率 | 检测方法 | 理由 |
|----------|----------|----------|------|
| 新闻稿PDF | **每日** | 首页news区域新链接 | 新品发布频繁 |
| 产品页面 | **每周** | HTML hash对比 | 产品上下架 |
| 科普文章 | **每月** | HTML hash对比 | 低频更新 |
| FAQ | **每月** | HTML hash对比 | 偶尔新增 |
| 术语辞典 | **每季度** | HTML hash对比 | 极少变动 |
| 企业信息 | **每季度** | HTML hash对比 | 极少变动 |
| 服务流程 | **每月** | HTML hash对比 | 政策可能调整 |
| 店铺信息 | **每月** | HTML hash对比 | 开店/关店 |

### Hash 计算方式

```python
# 不直接hash整个HTML（广告/时间戳会变）
# 而是提取核心内容区域后hash

def compute_content_hash(html: str) -> str:
    """只hash有意义的内容，忽略导航/广告/时间戳"""
    soup = BeautifulSoup(html, 'html.parser')

    # 移除不稳定区域
    for tag in soup.select('nav, footer, .ad, .timestamp, script, style'):
        tag.decompose()

    # 只取主内容
    main = soup.select_one('main, #content, .main-content, article')
    text = main.get_text(strip=True) if main else soup.get_text(strip=True)

    return hashlib.sha256(text.encode()).hexdigest()[:16]
```

---

## 检索流程详解

### 混合检索架构

```
用户查询: "腰痛におすすめのマットレスは？"
         │
         ▼
    ┌─────────────┐
    │ Router Agent │
    │ 意图: 选购建议 │
    │ → Guide + Product │
    └──────┬──────┘
           │
           ▼
    ┌─────────────────────────────────────┐
    │          Guide Agent                 │
    │                                      │
    │  1. BM25搜索: "腰痛 マットレス"       │
    │     → guides/sleep/back-pain.md ✓    │
    │     → guides/choosing/mattress.md ✓  │
    │                                      │
    │  2. 向量搜索: "腰の痛みに良い寝具"    │
    │     → 类似文章 top-3                  │
    │                                      │
    │  3. 合并+去重 → 提取选购要点:         │
    │     "硬めのマットレス、高反発、        │
    │      体圧分散、寝返りしやすい"         │
    │                                      │
    └──────┬──────────────────────────────┘
           │ 产品需求特征
           ▼
    ┌─────────────────────────────────────┐
    │         Product Agent                │
    │                                      │
    │  1. 在 products/interior/mattresses/ │
    │     中按特征筛选                      │
    │                                      │
    │  2. 读取匹配产品的完整.md文件         │
    │                                      │
    │  3. 返回 top-3 推荐 + 理由            │
    └──────┬──────────────────────────────┘
           │
           ▼
    ┌─────────────────────────────────────┐
    │          最终回答组装                  │
    │                                      │
    │  科普: 腰痛对床垫的要求是...          │
    │  推荐1: XX型号 - 因为...              │
    │  推荐2: YY型号 - 因为...              │
    │  来源: [文件路径 → URL]               │
    └─────────────────────────────────────┘
```

### 精确 vs 语义 检索的切换

```python
def search(query: str, agent_context: dict):
    # 1. 检测是否包含产品型号
    model_match = re.search(r'[A-Z]{2,5}[-\s]?\d{2,5}[A-Z]?', query)
    if model_match:
        # 精确匹配: 直接在 _index.json 中查找
        return exact_lookup(model_match.group(), agent_context['knowledge_dirs'])

    # 2. 混合检索
    bm25_results = bm25_search(query, agent_context['knowledge_dirs'])
    vector_results = vector_search(query, agent_context['knowledge_dirs'])

    # 3. Reciprocal Rank Fusion 合并
    merged = rrf_merge(bm25_results, vector_results, k=60)

    # 4. 读取完整文件内容（不只是chunk）
    full_docs = [read_knowledge_file(r.file_path) for r in merged[:5]]

    return full_docs
```

---

## 维护运维方案

### 日常维护（自动化）

```yaml
# schedule.yaml
daily:
  - task: check_new_press_releases
    target: "www.francebed.co.jp 首页news区域"
    action: "发现新PDF → 下载 → 提取 → 写入 knowledge/press/"

weekly:
  - task: check_product_pages
    target: "medical + interior 产品列表页"
    action: "hash对比 → 更新变更产品 → 增量索引"

monthly:
  - task: check_articles
    target: "nemurinavi/column + special/column"
    action: "发现新文章 → 提取 → 写入 knowledge/guides/"

  - task: check_services
    target: "服务流程页面"
    action: "hash对比 → 更新变更内容"

quarterly:
  - task: full_audit
    action: "全量爬取 → 全量hash对比 → 生成变更报告"

  - task: rebuild_index
    action: "从knowledge/全量重建向量索引（安全网）"
```

### 变更处理决策树

```
检测到变更
    │
    ├─ 新页面出现
    │   ├─ 是产品页？ → transform为产品md → 放入对应products/子目录
    │   ├─ 是科普文章？ → transform为guide md → 放入guides/
    │   ├─ 是FAQ？ → 追加到对应faq/*.md
    │   └─ 其他？ → 记录到learning-log, 人工判断
    │
    ├─ 已有页面内容变更
    │   ├─ 只是措辞调整？ → 更新md文件, 增量索引
    │   ├─ 规格数据变更？ → 更新md文件, 增量索引, ★标记需复核
    │   └─ 大幅重构？ → 重新transform, 可能需要人工确认
    │
    ├─ 页面消失 (404)
    │   ├─ 产品下架？ → md文件加 `archived: true`, 保留但降权
    │   └─ URL变更？ → 检查重定向, 更新source_url
    │
    └─ 新PDF发现
        ├─ 新闻稿？ → 提取 → knowledge/press/{year}/
        └─ 说明书？ → 提取 → 更新对应产品md的manual section
```

### 人工维护触发点

| 场景 | 自动化做什么 | 人需要做什么 |
|------|-------------|-------------|
| 新产品大类出现 | 检测到新URL模式 | 在products/下创建新子目录 |
| 网站改版 | hash全变，触发告警 | 调整爬虫选择器 |
| ActiBook目录更新 | 无法自动检测 | 手动下载/人工确认 |
| 规格重大变更 | 自动更新+标记 | 核实准确性 |
| 新子域名上线 | 无法自动发现 | 添加到domains.yaml |

---

## 技术栈建议

### 最小可行方案 (MVP)

```
爬取: requests + BeautifulSoup (静态页) / Playwright (动态页)
PDF提取: PyMuPDF (pdfplumber备选)
知识文件: Markdown + YAML frontmatter
向量库: ChromaDB (本地文件存储, 零运维)
BM25: rank_bm25 库 (纯Python)
Embedding: multilingual-e5-large (Hugging Face本地)
Agent框架: Claude Agent SDK / LangGraph
调度: APScheduler (Python) 或 cron
```

### 进阶方案

```
向量库: Pinecone (已有MCP集成) 或 Qdrant
Embedding: Cohere multilingual 或 OpenAI text-embedding-3
Agent框架: Claude Agent SDK + MCP
调度: GitHub Actions (定时workflow)
监控: 简单的Slack/飞书通知
```

---

## 启动顺序

### Phase 1: 知识文件建库 (1-2周)
1. 写爬虫爬取 raw/ 数据
2. 写 extract.py 处理 HTML→text, PDF→text
3. 写 transform.py 按模板生成 knowledge/ 文件
4. 先做 glossary → products → guides 的顺序

### Phase 2: 索引 & 检索 (1周)
1. 选定 embedding 模型，构建向量索引
2. 构建 BM25 索引
3. 实现混合检索 + RRF合并
4. 用 qa-test-set.md 验证效果

### Phase 3: Agent系统 (1周)
1. 实现 Router Agent 查询分类
2. 实现各专家 Agent
3. 实现多Agent协作回答
4. 端到端测试

### Phase 4: 更新维护 (持续)
1. 实现 diff_detector.py
2. 配置定时任务
3. 实现增量索引
4. 监控告警
