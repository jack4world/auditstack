# auditstack

经济责任审计 Claude Code 技能套件。覆盖审计全流程，从范围界定到报告出具。

## 审计流程

```
范围界定 → 财务收支 → 重大决策 → 资产管理 → 运营内控 → 廉政合规 → 审计报告
/scope    /financial  /decision   /asset     /operation  /compliance  /report
           -review     -review     -review    -review     -review
```

## 技能一览

| 技能 | 角色 | 职责 |
|------|------|------|
| `/scope` | 审计组长 | 界定审计范围、任期、职责边界、审计方案 |
| `/financial-review` | 财务审计师 | 财务收支真实性、合规性、预算执行 |
| `/decision-review` | 决策审计师 | 重大经济决策程序合规性、决策效果 |
| `/asset-review` | 资产审计师 | 国有资产保值增值、资产处置、对外投资 |
| `/operation-review` | 运营审计师 | 运营内控合规（租赁、合同、多经等 8 类管理环节） |
| `/compliance-review` | 合规审计师 | 廉政风险、利益冲突、违规违纪线索 |
| `/report` | 报告撰写人 | 审计报告、责任界定、评价意见 |

## 快速开始

### 安装依赖

```bash
pip install pdfplumber python-docx openpyxl
```

### 使用方式

1. 将 `auditstack` 目录放入 `~/.claude/skills/` 或项目的 `.claude/skills/` 下
2. 在 Claude Code 中调用对应技能，如 `/scope`、`/operation-review`

### 运营内控审查示例

```bash
# 1. 初始化工作底稿
/operation-review 初始化工作底稿

# 2. 将原始文件放入 .auditstack/operation/原始资料/

# 3. 解析文件
python3 risk-analyzer/scripts/parse_dir.py \
  ".auditstack/operation/原始资料/" \
  ".auditstack/operation/解析文本/"

# 4. 运行风险识别
/operation-review 开始风险识别

# 5. 输出问题清单
/operation-review 输出问题清单
```

## 项目结构

```
auditstack/
├── SKILL.md                    # 根技能（路由调度）
├── TODOS.md                    # 待办事项
├── scope/SKILL.md              # 范围界定
├── financial-review/SKILL.md   # 财务收支审计
├── decision-review/SKILL.md    # 重大决策审计
├── asset-review/SKILL.md       # 资产管理审计
├── operation-review/SKILL.md   # 运营内控审查
├── compliance-review/SKILL.md  # 廉政合规审查
├── report/SKILL.md             # 审计报告
└── risk-analyzer/              # 文件解析与风险识别引擎
    ├── SKILL.md                # 风险识别技能定义
    ├── scripts/                # Python 解析脚本
    │   ├── parse_dir.py        # 批量解析入口
    │   ├── parse_pdf.py        # PDF → Markdown
    │   ├── parse_docx.py       # Word → Markdown
    │   ├── parse_xlsx.py       # Excel → Markdown
    │   ├── setup_workpaper.py  # 工作底稿目录初始化
    │   ├── build_index.py      # 向量索引构建
    │   └── search_index.py     # 语义检索
    ├── risk_taxonomy.md        # 18 类管理环节风险分类
    ├── analysis_framework.md   # 四层分析框架
    ├── output_format.md        # 问题清单输出规范
    ├── ontology.md             # 风险本体定义
    ├── examples.md             # 使用示例
    └── references/             # 审计依据
        ├── internal_control_standards.md
        ├── esg_controls.md
        ├── industry_standards.md
        └── company_policies.md
```

## 跨技能协作

各技能的输出存储在 `.auditstack/` 目录下，后续技能自动读取前序技能的产出：

```
.auditstack/
├── scope/          # 审计方案
├── financial/      # 财务审计底稿
├── decision/       # 决策审计底稿
├── asset/          # 资产审计底稿
├── operation/      # 运营审计底稿
├── compliance/     # 合规审查底稿
└── report/         # 审计报告
```

## 文件解析

支持三种文档格式，解析为 Markdown 供 Claude 分析：

| 格式 | 工具 | 说明 |
|------|------|------|
| PDF（文字版） | pdfplumber | 提取文本和表格 |
| Word (.docx) | python-docx | 保留段落、表格、批注结构 |
| Excel (.xlsx/.xls) | openpyxl / xlrd | 处理合并单元格，大表自动截断 |

## 风险分类体系

基于实际审计样本提炼的 18 类管理环节，覆盖四大业态：

| 类别 | 管理环节 |
|------|---------|
| 财务合规类 | 信贷管理、应收清欠、招待费管理、营销策划 |
| 合同与采购类 | 招标采购、合同管理、中介佣金管理 |
| 运营管理类 | 租赁管理、多经管理、资产管理、运营管理、进退场管理、停车场管理、公区管理 |
| 流程合规类 | 审批程序、廉洁协议签署、制度建设 |
| 外部合规类 | 行政处罚 |

## 分析框架

四层递进式分析依据：

```
第一层：企业内部控制规范（国家级）
第二层：ESG 内控要求（治理级）
第三层：行业管理规范（行业级）
第四层：公司制度流程（执行级）← 优先适用
```

## 依赖

- [Claude Code](https://claude.ai/code) (Opus 4.6 with 1M context recommended)
- Python 3.8+
- pdfplumber
- python-docx
- openpyxl

可选依赖（向量索引，大量文件时使用）：
- lancedb
- sentence-transformers

## 许可

MIT
