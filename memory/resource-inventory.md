# France Bed RAG 资源清单

## 一、文档类资源 (PDF/可下载)

### 1. 新闻稿/Press Release PDF
**路径模式**: `www.francebed.co.jp/release_pdf/*.pdf`
**也存在**: `francebed.co.jp/sougou/release_pdf/*.pdf`

**已知文档** (示例):
- `palmloop_lt101_francebed20220317.pdf` - PalmLoop LT101产品
- `tiltbed.190510.pdf` - 倾斜电动床
- `Jrest_190902.pdf` - 与LOWYA共同开发床垫
- `hotelramidus_20241216.pdf` - 酒店按摩床租赁
- `zukanpillow_francebed20240228.pdf` - 图�的枕头
- `talordlinen_francebed20230216.pdf` - 免烫床单
- `ibikityousa_francebed2020304.pdf` - 打鼾调查
- `compact_one_200108.pdf` - Compact One折叠床
- `roppongihyonbin_francebed20241101r3.pdf` - JAKOMO沙发品牌
- `twinwave_francebed20241031.pdf` - BreathAir床垫
- `fratrental_francebed20250228.pdf` - 新租赁服务
- `swimmycustom_francebed20250307.pdf` - Swimmy沙发床
- `M2R_francebed20250918.pdf` - 见守系统M-2R

**命名规则**: `{产品名}_{francebed}{YYYYMMDD}.pdf`
**时间跨度**: 2019～2025+
**内容价值**: ★★★★★ 产品详细规格、市场数据、调查结果

### 2. 产品说明书/取扱説明書 PDF
**入口**: `medical.francebed.co.jp/product/manual/`
**分类**:
- 电动床 / 半电动床
- 床周附属品（护栏、安全柵）
- 床垫（气垫、泡沫等）
- 移乘设备（升降机、移乘板）
- 轮椅（手动/电动）
- 拐杖
- 卫生间设备
- 介护用品
- 康复设备

**内容价值**: ★★★★★ 产品操作细节、安全注意事项、规格参数

### 3. 数码目录 (ActiBook Online)
**平台**: `saas.actibookone.com`
**已知目录**:
| 目录名 | 内容 |
|--------|------|
| BED & BEDWEAR COLLECTION 2025 | 综合床品/寝具 |
| LIFE TREATMENT | 床垫专集 |
| CASA Mondo | 欧洲家具/品牌 |
| Slumberland | 英国高端品牌 |
| BedWear | 寝具总览 |
| RECLININGBED Collection 2025 | 电动床 |
| MOVE in'terior | 沙发床 |
| Memorina | 佛坛家具 |
| Hotel Bed Collection | 酒店用床 |
| Slumberland Hotel Beds | 酒店用Slumberland |

**注意**: ActiBook为在线翻页目录，需要特殊爬取方式

### 4. 其他PDF
- `www.francebed.co.jp/catalog/howto_activebook.pdf` - ActiBook使用说明

---

## 二、网页类资源

### 优先级 P0 - 核心产品信息（RAG必须）

#### interior站产品页
- **全部产品**: `interior.francebed.co.jp/products/category_list.php?k={N}`
- **品牌页**: `interior.francebed.co.jp/brand_site/{brand}/`
- **产品详情**: `interior.francebed.co.jp/products/model.php?k={}&b={}&t={}&m={}`
- 覆盖: 床架、床垫、沙发、椅子、茶几、寝具、按摩器等16大类

#### medical站产品页
- **所有产品**: `medical.francebed.co.jp/product/{category}/`
- 覆盖: 介护床、轮椅、步行器、拐杖、扶手、坡道等12+类

#### 酒店事业
- `www.francebed.co.jp/hotel/` 全部子页面
- 施工案例、产品规划、租赁方案

### 优先级 P1 - 知识科普（RAG高价值）

#### 睡眠科普 (interior站)
- `interior.francebed.co.jp/nemurinavi/column/*.html` - 睡眠专栏
- `interior.francebed.co.jp/nemurinavi/faq/` - 4类FAQ
- `interior.francebed.co.jp/spring/` - 弹簧技术科普
- `interior.francebed.co.jp/spring/faq/` - 技术FAQ

#### 介护科普 (medical站)
- `medical.francebed.co.jp/special/column/category/` - 12+分类专题
- `medical.francebed.co.jp/special/glossary/` - 介护用语辞典 ★★★
- `medical.francebed.co.jp/special/dementia/` - 认知症专题
- `medical.francebed.co.jp/special/mimiyori/` - 介护小知识
- `medical.francebed.co.jp/faq/` - 常见问题

#### 沙发知识 (interior站)
- `interior.francebed.co.jp/brand_site/casamondo/knowledge/` - 沙发选购知识

### 优先级 P2 - 公司/品牌信息

- `www.francebed.co.jp/philosophy/` - 企业理念
- `www.francebed.co.jp/history/` - 企业历史
- `www.francebed.co.jp/craftmanship-and-service/` - 匠心服务
- `www.francebed.co.jp/company/about.html` - 公司概要
- `www.francebed.co.jp/company/service.html` - 事业介绍
- `www.francebed.co.jp/company/related.html` - 关联企业
- `www.francebed.co.jp/eng/` - 英文介绍

### 优先级 P3 - 服务/店铺信息

- `medical.francebed.co.jp/service/rental/` - 租赁服务流程
- `medical.francebed.co.jp/service/sell/` - 购买流程
- `medical.francebed.co.jp/service/reform/` - 住宅改造
- `www.francebed.co.jp/linen/` - 亚麻供应
- `medical.francebed.co.jp/office_medical/` - 营业所
- `interior.francebed.co.jp/showroom/` - 展厅
- `www.francebed.co.jp/company/office_all.html` - 全国事务所
- `www.francebed.co.jp/anzentaisaku/` - 安全对策

### 优先级 P4 - 宠物/特殊

- `pet.francebed.co.jp/products/` - 9个宠物产品页
- `rehatech.francebed.co.jp` - 康复科技产品（需登录）
- `bederabi.com` - 展销会信息

### 不建议爬取
- `kaigoyouhinonline.francebed.co.jp` - EC商城(动态价格/库存)
- `kaigo-takuhai.com` - 配送服务
- `kaigo-rental.com` - 租赁门户(可能与medical站重复)
- `francebed-bijyutsu.qloba.com` - 影视道具(边缘内容)

---

## 三、资源统计估算

| 类别 | 估算数量 | 格式 |
|------|----------|------|
| Press Release PDF | 100-200+ | PDF |
| 产品说明书 PDF | 200-500+ | PDF |
| 数码目录 | 10+ | ActiBook在线 |
| 产品详情页 | 1000-2000+ | HTML |
| 科普文章 | 100-200+ | HTML |
| FAQ页面 | 50-100+ | HTML |
| 案例/实绩页 | 50-100+ | HTML |
| 公司/品牌页 | 50+ | HTML |
