# France Bed 网站架构全景图

## 域名体系

### 主域名
| 域名 | 定位 | 内容类型 |
|------|------|----------|
| `www.francebed.co.jp` | 企业官网/集团入口 | 公司信息、历史、酒店事业、亚麻供应、安全对策、招聘 |
| `interior.francebed.co.jp` | 家居/寝具BtoC | 产品目录、品牌页、睡眠科普、展厅信息 |
| `medical.francebed.co.jp` | 医疗/福祉/介护 | 介护用品租赁&销售、产品说明书、专题科普 |
| `pet.francebed.co.jp` | 宠物家具品牌 | 宠物用品产品页 |
| `rehatech.francebed.co.jp` | 康复科技网店 | 老年/残障人士辅助产品EC |
| `kaigoyouhinonline.francebed.co.jp` | 介护用品在线商城 | 产品购买EC |

### 关联域名
| 域名 | 定位 |
|------|------|
| `bederabi.com` | 床品展销会活动信息 |
| `kaigo-takuhai.com` | 介护用品配送服务 |
| `kaigo-rental.com` | 介护用品租赁门户 |
| `francebed-bijyutsu.qloba.com` | 影视道具支援（艺术协力） |

---

## www.francebed.co.jp 主站结构

### 公司信息 `/company/`
- `/company/greeting.html` - 社长致辞
- `/company/about.html` - 公司概要/财务
- `/company/service.html` - 事业/产品介绍
- `/company/office_all.html` - 全国事务所
- `/company/office/` - 展厅/店铺
- `/company/cm.html` - 电视广告/媒体
- `/company/related.html` - 关联企业
- `/company/contact.html` - 联系方式
- `/company/recruit.html` - 招聘总览

### 酒店事业 `/hotel/`
- `/hotel/works/` - 施工实绩
- `/hotel/works/orders/` - 订单案例
- `/hotel/works/construction/` - 施工案例
- `/hotel/worklist/` - 纳入一览
- `/hotel/rental/` - 酒店租赁
- `/hotel/planning/` - 规划设计
- `/hotel/history/` - 酒店事业历史
- `/hotel/contact/` - 联系方式

### 亚麻供应 `/linen/`
- 单页结构（锚点导航）
- 服务: 寝具供应、客房用品、制服租赁、床垫清洗、毛巾、窗帘、个人洗衣、纸尿裤

### 医疗福祉设施 `/iryofukushi/`
- `/iryofukushi/products/` - 产品一览
- `/iryofukushi/special/` - 专题
- `/iryofukushi/planning/` - 空间规划
- `/iryofukushi/anzen/` - 安全信息
- `/iryofukushi/linen/` - 亚麻服务
- `/iryofukushi/shoplist/` - 店铺一览

### 安全对策 `/anzentaisaku/`
- `/anzentaisaku/target/` - 对策对象
- `/anzentaisaku/notes-accident/` - 事故注意
- `/anzentaisaku/contact/` - 联系方式

### 品牌特设 (Sitemap中的Brand Sites)
- BCM, Bioness, ERPO, Jooryu, Liftware, Loopermove, Prowall, RECO, SAFETY
- Sanrio, SLFB, SLM, SLUM, Spring, Negaeri

### 招聘 `/recruit/`
- `/recruit/fresh.html` - 应届毕业生
- `/recruit/career.html` - 中途采用
- `/recruit/jobreturn.html` - 回归计划
- `/recruit/group_company.html` - 集团公司
- `/recruit/post.html` - 工作概要
- `/recruit/training_welfare.html` - 培训福利

### 其他
- `/eng/` - 英文版
- `/philosophy/` - 企业理念/命名由来
- `/history/` - 企业历史
- `/craftmanship-and-service/` - 匠心与服务
- `/reclining_bed/` - 电动床专题
- `/privacy.html` - 隐私政策
- `/multi-stakeholder.html` - 多利益相关方方针
- `/userentry/` - 用户注册

---

## interior.francebed.co.jp 结构

### 产品分类 `/products/`
| 参数 k= | 分类 |
|---------|------|
| 1 | 床架 (Bed Frames) |
| 2 | 床垫 (Mattresses) |
| 3 | 床+床垫套装 |
| 4 | 介护床架 |
| 10 | 沙发 |
| 11 | 个人椅 |
| 12 | 茶几 |
| 13 | 沙发床 |
| 16 | 家具/床头柜 |
| 17 | 羽绒被 |
| 19 | 被套 |
| 20 | 寝具套装 |
| 21 | 枕头/垫子 |
| 37 | 按摩器 |
| 38 | 医疗器械 |
| 61 | 其他 |

### 品牌网站 `/brand_site/`
- `reclining_bed/` - 电动床
- `thefrancebed/` - THE FRANCEBED 旗舰
- `SLUM/` - Slumberland (英国御用达品牌)
- `moreliy/` - MORELIY 环保系列
- `jooryu/` - 羽绒被系列
- `casamondo/` - CASA Mondo 欧洲家具
- `sofabed_moveinterior/` - MOVEin'terior 沙发床
- `culiess/` - Culiess AG
- `Prowall/` - Pro-Wall
- `sokuteiki/` - 睡姿测定

### 睡眠科普 `/nemurinavi/`
- `/nemurinavi/column/` - 睡眠专栏文章
- `/nemurinavi/faq/sleep/` - 睡眠FAQ
- `/nemurinavi/faq/bedding-choose/` - 选购FAQ
- `/nemurinavi/faq/bedding/` - 寝具FAQ
- `/nemurinavi/faq/pillow/` - 枕头FAQ

### 其他
- `/catalog.html` - 数码目录入口
- `/showroom/` - 展厅
- `/gallery/` - 店铺展示
- `/umoureform/` - 羽绒翻新
- `/support/` - 售后支持
- `/official_ec/` - 官方合作EC

---

## medical.francebed.co.jp 结构

### 产品 `/product/`
- `/product/kaigobed/` - 介护床
- `/product/kurumaisu/` - 轮椅
- `/product/hokouki/` - 步行器
- `/product/tsue/` - 拐杖
- `/product/tesuri/` - 扶手
- `/product/suroopu/` - 坡道
- `/product/taiihenkanki/` - 体位变换器
- `/product/tokozure/` - 褥疮预防
- `/product/idouyou-lift/` - 移乘升降机
- `/product/tokushu-shindai-fuzokuhin/` - 特殊寝台附属品
- `/product/haikai-kanchikiki/` - 徘徊检知器
- `/product/manual/` - **说明书PDF下载** ★重要

### 服务
- `/service/rental/` - 介护用品租赁
- `/service/sell/` - 购买服务
- `/service/reform/` - 住宅改造

### 科普专题 `/special/`
- `/special/dementia/` - 认知症
- `/special/kaigobed/` - 介护床知识
- `/special/senior_car/` - 电动代步车
- `/special/snoring/` - 打鼾
- `/special/nichijouseikatsuyougu/` - 日常生活用具

### 分类科普 `/special/column/category/`
- `kaigobed/` | `walker/` | `bedsore/` | `portable-toilet/`
- `cane/` | `handrail/` | `wheelchair/`
- `snoring/` | `bedridden/` | `haikai/`
- `symptom_ninchisho/` | `hemiplegia/`

### 其他
- `/special/glossary/` - 介护用语辞典 ★RAG重要
- `/faq/` - 常见问题
- `/special/mimiyori/` - 介护小知识
- `/office_medical/` - 营业所一览
- `/fratt-rental/` - 快速租赁
- `/manoma/` - MANOMA平台

### 品牌特设
- `/brand_site/multi_position/` - 多功能位置床
- `/brand_site/multi_fit/` - MultiiFit系列
- `/brand_site/SLFB/` - 超低床
- `/brand_site/negaeri/` - 自动翻身支援床
