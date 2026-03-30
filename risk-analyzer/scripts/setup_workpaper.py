#!/usr/bin/env python3
"""
工作底稿初始化脚本
为新项目建立标准审计工作底稿目录结构，同时生成项目基本信息模板。

用法：
  python3 setup_workpaper.py --dir "XX购物中心_2024内控检查"
  python3 setup_workpaper.py --dir "2025年某项目审计" --type 写字楼
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime


STRUCTURE = [
    "00_项目概况",
    "01_原始资料/合同类",
    "01_原始资料/审批流程类",
    "01_原始资料/财务报表类",
    "01_原始资料/运营报表类",
    "02_解析文本",
    "03_风险识别",
    "04_核实补充",
    "05_问题清单",
    "06_整改跟踪",
]

PROJECT_INFO_TEMPLATE = """\
# 项目基本信息

**项目名称**：{project_name}
**业态类型**：{business_type}（购物中心 / 写字楼 / 酒店 / 长租公寓 / 商办综合体）
**所属公司**：
**检查期间**：
**检查小组成员**：
**工作底稿建立日期**：{date}

---

## 检查范围

- 主要检查内容：
- 重点关注环节：

---

## 项目背景

（简要描述项目情况、本次检查背景）

---

## 文件清单

（列出收集到的原始文件，解析后由脚本自动维护 _index.md）
"""

INITIAL_RISK_LIST = """\
# 初步风险清单

**项目**：{project_name}
**状态**：进行中
**更新日期**：{date}

---

| 序号 | 管理环节 | 疑点描述 | 证据文件 | 位置 | 核实状态 | 所需补充材料 |
|------|---------|---------|---------|------|---------|------------|
| | | | | | 待核实 | |

---

## 消项记录

| 序号 | 原疑点 | 消项原因 | 消项日期 |
|------|-------|---------|---------|
| | | | |
"""


def setup_workpaper(target_dir: str, business_type: str = ""):
    base = Path(target_dir)

    if base.exists():
        print(f"⚠️  目录已存在：{base}")
        answer = input("是否继续（在现有目录中补充缺失子目录）？[y/N] ").strip().lower()
        if answer != "y":
            print("已取消。")
            sys.exit(0)

    # 创建目录结构
    created = []
    for subdir in STRUCTURE:
        path = base / subdir
        if not path.exists():
            path.mkdir(parents=True)
            created.append(str(path))

    project_name = base.name
    date_str = datetime.now().strftime("%Y-%m-%d")

    # 生成项目基本信息模板
    info_path = base / "00_项目概况" / "项目基本信息.md"
    if not info_path.exists():
        info_path.write_text(
            PROJECT_INFO_TEMPLATE.format(
                project_name=project_name,
                business_type=business_type or "（待填写）",
                date=date_str,
            ),
            encoding="utf-8",
        )

    # 生成初步风险清单模板
    risk_path = base / "03_风险识别" / "初步风险清单.md"
    if not risk_path.exists():
        risk_path.write_text(
            INITIAL_RISK_LIST.format(project_name=project_name, date=date_str),
            encoding="utf-8",
        )

    # 生成问题清单模板（正式版 + 沟通版）
    formal_path = base / "05_问题清单" / "正式版.md"
    if not formal_path.exists():
        formal_path.write_text(
            f"# {project_name} 内控合规检查问题清单\n\n"
            f"**检查期间**：  **业态**：  **生成日期**：{date_str}\n\n"
            "---\n\n"
            "| 序号 | 管理环节 | 问题点 | 涉及业态 | 问题描述 | 问题产生的原因 | "
            "对总部的建议 | 整改方案 | 预计完成整改时间 | 证据来源 |\n"
            "|-----|---------|-------|---------|---------|-------------|"
            "----------|--------|--------------|--------|\n",
            encoding="utf-8",
        )

    comms_path = base / "05_问题清单" / "沟通版.md"
    if not comms_path.exists():
        comms_path.write_text(
            f"# {project_name} 内控合规检查问题清单（沟通版）\n\n"
            f"**检查期间**：  **业态**：  **生成日期**：{date_str}\n\n"
            "---\n\n"
            "| 序号 | 管理环节 | 问题点 | 涉及业态 | 问题描述 | 问题产生的原因 | "
            "对总部的建议 | 整改方案 | 预计完成整改时间 | 证据来源 | "
            "项目修订建议 | 检查小组采纳结果 | 考虑地区意见后的问题描述 | 对整改方案的反馈深化意见 |\n"
            "|-----|---------|-------|---------|---------|-------------|"
            "----------|--------|--------------|--------|-----------|"
            "--------------|---------------------|---------------------|\n",
            encoding="utf-8",
        )

    # 打印结果
    print(f"\n✅ 工作底稿目录已创建：{base}/\n")
    print("目录结构：")
    for subdir in STRUCTURE:
        marker = "（新建）" if (base / subdir) in [Path(p) for p in created] else "（已存在）"
        print(f"  ├── {subdir}/")
    print(f"\n已生成文件：")
    print(f"  · {info_path.relative_to(base)}  ← 请填写项目基本信息")
    print(f"  · {risk_path.relative_to(base)}")
    print(f"  · {formal_path.relative_to(base)}")
    print(f"  · {comms_path.relative_to(base)}")
    print(f"\n下一步：")
    print(f"  1. 将原始文件放入 01_原始资料/ 对应子目录")
    print(f"  2. 运行批量解析：")
    print(f"     python3 parse_dir.py \"{base}/01_原始资料/\" \"{base}/02_解析文本/\"")


def main():
    parser = argparse.ArgumentParser(description="初始化审计工作底稿目录")
    parser.add_argument("--dir", required=True, help="工作底稿目录名称（自定义）")
    parser.add_argument("--type", default="", dest="business_type", help="业态类型（可选）")
    args = parser.parse_args()

    setup_workpaper(args.dir, args.business_type)


if __name__ == "__main__":
    main()
