# 风险本体定义（Ontology）

> 定义 risk-analyzer Skill 的核心概念体系，确保术语一致性，支撑知识图谱构建。

---

## 核心实体

### 1. 项目（Project）
被审计的单个经营主体（项目级别）。

```
属性：
- 项目名称（name）
- 业态类型（type）：购物中心 | 写字楼 | 酒店 | 长租公寓 | 商办综合体
- 所属公司（company）
- 检查期间（period）
- 地理位置（location）
```

### 2. 管理环节（ManagementArea）
风险归属的功能分类，对应 risk_taxonomy.md 的 18 类。

```
属性：
- 环节名称（name）：如"合同管理"
- 适用业态（applicableTo）：["全业态"] | ["购物中心","写字楼"]
- 高发风险类型（commonRisks）：[RiskType]
- 相关制度（relatedPolicies）：[Policy]
```

### 3. 风险点（RiskIssue）
识别到的具体问题实例。

```
属性：
- 序号（id）
- 管理环节（area）：→ ManagementArea
- 问题点标题（title）：简短标题（10字内）
- 涉及业态（businessType）
- 问题描述（description）：具体、可追溯
- 问题原因（rootCause）：制度层面 or 执行层面
- 证据来源（evidence）：[EvidenceItem]
- 核实状态（status）：待核实 | 已确认 | 已消项
- 风险等级（severity）：高 | 中 | 低
```

### 4. 证据项（EvidenceItem）
支撑问题认定的具体材料引用。

```
属性：
- 文件名（filename）：原始文件名
- 解析文件名（parsedFile）：对应 02_解析文本/ 中的 .md 文件
- 具体位置（location）：页码 | 行号 | 表格名称
- 引用内容（excerpt）：关键原文片段（≤100字）
- 证据类型（type）：合同 | 审批记录 | 财务数据 | 会议纪要 | 运营报表
```

### 5. 制度（Policy）
分析依据中引用的规范或制度文件。

```
属性：
- 制度名称（name）：如"《合同管理指引》"
- 层级（level）：国家级 | 行业级 | 企业内控 | 公司制度
- 相关条款（clause）：具体条款引用
- 来源（source）：官方网址 or 文件路径
```

### 6. 整改建议（Recommendation）
针对风险点提出的整改要求。

```
属性：
- 对总部建议（toHeadquarters）：制度/流程层面的系统性建议
- 整改方案（plan）：
  - 立行立改（immediate）：立即可执行的措施
  - 梳理排查（review）：需要系统排查的范围
  - 长效机制（longTerm）：制度建设建议
- 预计完成时间（dueDate）
```

---

## 核心关系

```
Project ──has many──► ManagementArea
ManagementArea ──has many──► RiskIssue
RiskIssue ──supported by──► EvidenceItem
RiskIssue ──violates──► Policy
RiskIssue ──addressed by──► Recommendation
EvidenceItem ──extracted from──► ParsedFile
ParsedFile ──generated from──► OriginalFile
```

---

## 风险等级定义

| 等级 | 判断标准 | 处理优先级 |
|------|---------|----------|
| **高** | 涉及违规金额较大、重复性问题、廉洁风险、监管处罚风险 | 优先纳入清单，必须整改 |
| **中** | 流程不规范但无明显损失、单次偶发性问题 | 纳入清单，限期整改 |
| **低** | 轻微程序瑕疵、已自行纠正或影响微小 | 视情况纳入或作为管理建议 |

---

## 核实状态流转

```
识别 → [待核实] → 证据充分？
                    ├── 是 → [已确认] → 纳入问题清单
                    └── 否 → 请求补充材料 → 补充后重评估
                                               ├── 证实 → [已确认]
                                               └── 证伪 → [已消项]（记录消项原因）
```
