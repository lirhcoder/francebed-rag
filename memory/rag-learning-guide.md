# France Bed RAG 系统学习指南

## 学习策略总览

### 阶段一：核心知识库构建（优先）

#### Step 1: 介护用语辞典 ★★★★★
- **URL**: `medical.francebed.co.jp/special/glossary/`
- **理由**: 这是整个RAG的术语基础，介护/福祉领域的专业用语解释
- **处理**: 每个词条独立Chunk，包含日文原文+解释
- **Embedding策略**: 词条名作为metadata，支持精确匹配

#### Step 2: 产品说明书PDF ★★★★★
- **URL**: `medical.francebed.co.jp/product/manual/`
- **理由**: 最权威的产品技术细节，包含规格、使用方法、注意事项
- **处理**: 按产品型号分Chunk，保留表格结构
- **注意**: PDF可能含图表，需要OCR或表格提取

#### Step 3: 新闻稿PDF ★★★★☆
- **URL模式**: `www.francebed.co.jp/release_pdf/*.pdf`
- **理由**: 包含产品发布详情、市场调查数据、规格对比
- **处理**: 按发布日期+产品名索引，提取关键数据点
- **爬取**: 需要从新闻列表页提取所有PDF链接

#### Step 4: 产品目录页 ★★★★☆
- **medical站**: `/product/{各分类}/` 下所有产品页
- **interior站**: `/products/category_list.php?k={1-61}` + 详情页
- **处理**: 产品名、型号、特征、价格区间、适用场景

---

### 阶段二：知识科普内容

#### Step 5: 睡眠科普 `/nemurinavi/`
- 所有column文章
- 4类FAQ（睡眠/选购/寝具/枕头）
- 弹簧技术科普 `/spring/`

#### Step 6: 介护科普 `/special/`
- 12+分类专题文章
- 认知症、褥疮、打鼾等专题
- 介护小知识集
- 全部FAQ

#### Step 7: 沙发知识
- CASA Mondo knowledge页面

---

### 阶段三：品牌与服务信息

#### Step 8: 品牌特设页
- interior站 10+ brand_site
- medical站 4+ brand_site
- 主站品牌页（Sitemap中列出的15个）

#### Step 9: 企业信息
- 理念、历史、匠心服务
- 公司概要、关联企业
- 英文版内容

#### Step 10: 服务流程
- 租赁/购买/改造流程
- 酒店事业（施工案例+规划）
- 亚麻供应服务详情
- 安全对策

#### Step 11: 店铺/展厅
- 全国营业所信息
- 展厅详情

---

## 技术实施建议

### 爬取策略

```
# 静态HTML页面
- requests + BeautifulSoup 即可
- 注意日文编码 (通常UTF-8)

# 动态页面 (PHP产品列表)
- interior站产品列表是PHP动态页
- 可能需要Selenium/Playwright处理分页

# PDF下载
- 直接HTTP GET下载
- 使用PyMuPDF/pdfplumber提取文本

# ActiBook数码目录
- 第三方平台，可能需要API或特殊爬取
- 备选：跳过ActiBook，依赖产品详情页获取同等信息

# 注意robots.txt
- 检查各子域名的robots.txt规则
```

### Chunking策略

| 内容类型 | 建议Chunk大小 | 分割策略 |
|----------|--------------|----------|
| 用语辞典 | 每词条1 chunk | 按词条分 |
| 产品说明书PDF | 500-800 tokens | 按章节(使用方法/注意/规格) |
| 新闻稿PDF | 800-1000 tokens | 全文+摘要双层 |
| 产品详情页 | 每产品1 chunk | 保持完整性 |
| 科普文章 | 500-800 tokens | 按段落/小节 |
| FAQ | 每QA对1 chunk | 问答配对 |
| 品牌页 | 800-1000 tokens | 按品牌整页 |

### Metadata设计

```json
{
  "source_domain": "medical.francebed.co.jp",
  "content_type": "product_manual | press_release | article | faq | glossary | product_page | brand | company",
  "category": "介护床 | 轮椅 | 床垫 | 沙发 | ...",
  "product_model": "FBN-640",
  "language": "ja",
  "publish_date": "2024-12-16",
  "url": "原始URL",
  "title": "页面标题",
  "target_audience": "consumer | professional | hotel | medical_facility"
}
```

### 检索优化建议

1. **混合检索**: 向量检索 + BM25关键词检索
   - 日文产品型号（如FBN-640）需要精确匹配
   - 介护用语需要语义理解

2. **查询改写**:
   - 用户可能用口语问，需要映射到专业术语
   - 用语辞典可作为Query Expansion的基础

3. **多语言支持**:
   - 主体内容为日文
   - 英文版可辅助非日语用户
   - Embedding模型推荐: multilingual-e5-large 或日文专用模型

4. **分层检索**:
   - 第一层: 判断查询领域(介护/家居/酒店/企业)
   - 第二层: 在对应域内检索
   - 第三层: 跨域补充

---

## 质量保证

### 数据验证checklist
- [ ] PDF文本提取完整性（无乱码/遗漏）
- [ ] 产品型号一致性（同一产品跨页面匹配）
- [ ] 日期信息准确提取
- [ ] 表格数据结构化保留
- [ ] 图片alt文本提取（产品外观描述）

### 定期更新
- 新闻稿: 月度检查新PDF
- 产品页: 季度全量更新
- 科普文章: 季度增量检查
- 用语辞典: 半年检查

### 测试问题集(验证RAG效果)
1. 「FBN-640とはどんなベッドですか？」（产品型号查询）
2. 「介護ベッドのレンタル方法を教えてください」（服务流程）
3. 「褥瘡を防ぐマットレスはありますか？」（症状→产品推荐）
4. 「フランスベッドの高密度連続スプリングの特徴は？」（技术特征）
5. 「ホテル向けのベッド導入事例を教えてください」（酒店案例）
6. 「認知症の方の徘徊対策製品はありますか？」（专题查询）
7. 「スランバーランドとは何ですか？」（品牌知识）
8. 「電動ベッドの停電時の対応方法は？」（安全/操作指南）
