#!/usr/bin/env python3
"""
批量目录解析脚本
扫描输入目录下所有支持的文件，调用对应解析器，输出 .md 文件，
并生成 _index.md（文件索引 + 摘要），供 Claude 优先读取以节约 Token。

支持格式：.pdf, .docx, .doc, .xlsx, .xls
"""

import sys
import os
import argparse
import time
from pathlib import Path
from datetime import datetime


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".xlsx", ".xls"}
SUMMARY_CHARS = 300       # 每个文件摘要的字符数
AUTO_VECTOR_THRESHOLD = 10       # 文件数超过此值时，自动构建向量索引
AUTO_VECTOR_CHARS     = 100_000  # 解析后总字符数超过此值时，自动构建向量索引（约100页密集文本）


def get_file_summary(md_path: Path) -> str:
    """读取解析后的 .md 文件，提取前 N 个字符作为摘要。"""
    try:
        text = md_path.read_text(encoding="utf-8")
        # 去掉 markdown 语法，取纯文本
        import re
        text = re.sub(r"[|#\-*>`]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:SUMMARY_CHARS] + ("..." if len(text) > SUMMARY_CHARS else "")
    except Exception:
        return "(摘要提取失败)"


def extract_keywords(md_path: Path) -> str:
    """从解析文本中提取高风险关键词。"""
    HIGH_RISK_KEYWORDS = [
        "逾期", "欠款", "催缴", "未发", "超期", "缺失", "未审批", "越权", "事后",
        "未招标", "单一来源", "化整", "廉洁", "罚款", "处罚", "违规", "差异",
        "未签", "未录入", "未盘点", "未报", "未核", "超标", "异常",
    ]
    try:
        text = md_path.read_text(encoding="utf-8")
        found = [kw for kw in HIGH_RISK_KEYWORDS if kw in text]
        return "、".join(found[:8]) if found else "—"
    except Exception:
        return "—"


def infer_category(file_path: Path) -> str:
    """根据路径或文件名推断文件类别。"""
    parts = str(file_path).replace("\\", "/").lower()
    if "合同" in parts:
        return "合同"
    if "审批" in parts or "oa" in parts:
        return "审批流程"
    if "财务" in parts or "应收" in parts or "收款" in parts:
        return "财务报表"
    if "运营" in parts or "出租" in parts or "多经" in parts:
        return "运营报表"
    if "会议" in parts or "纪要" in parts:
        return "会议纪要"
    return "其他"


def parse_file(src: Path, output_dir: Path) -> Path | None:
    """根据扩展名调用对应解析脚本。"""
    scripts_dir = Path(__file__).parent
    ext = src.suffix.lower()

    try:
        if ext == ".pdf":
            from parse_pdf import parse_pdf
            return parse_pdf(src, output_dir)
        elif ext in {".docx", ".doc"}:
            from parse_docx import parse_docx
            return parse_docx(src, output_dir)
        elif ext in {".xlsx", ".xls"}:
            from parse_xlsx import parse_xlsx
            return parse_xlsx(src, output_dir)
    except Exception as e:
        print(f"  ❌ 解析失败: {src.name} — {e}", file=sys.stderr)
        return None


def build_index(results: list[dict], output_dir: Path, input_dir: Path):
    """生成 _index.md 文件索引，供 Claude 优先读取。"""
    lines = [
        "# 文件索引（优先读此文件，按需精读具体文件）\n",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**源目录**：{input_dir}  ",
        f"**文件总数**：{len(results)} 份\n",
        "---\n",
        "## 文件列表\n",
        "| 序号 | 文件名 | 类别 | 大小 | ⚠️ 风险关键词 | 摘要 |",
        "|-----|-------|------|------|-------------|------|",
    ]

    for i, item in enumerate(results, 1):
        size_kb = item["size_kb"]
        size_str = f"{size_kb}KB" if size_kb < 1024 else f"{size_kb/1024:.1f}MB"
        summary_short = item["summary"][:80] + "..." if len(item["summary"]) > 80 else item["summary"]
        lines.append(
            f"| {i} | {item['md_name']} | {item['category']} | {size_str} "
            f"| {item['keywords']} | {summary_short} |"
        )

    # 高风险文件优先提示
    high_risk = [r for r in results if r["keywords"] != "—"]
    if high_risk:
        lines.append("\n---\n\n## ⚠️ 建议优先精读的高风险文件\n")
        for item in high_risk:
            lines.append(f"- **{item['md_name']}** — 关键词：{item['keywords']}")

    lines.append("\n---\n\n## 解析失败文件\n")
    failed = [r for r in results if not r["success"]]
    if failed:
        for item in failed:
            lines.append(f"- {item['src_name']} — {item.get('error', '未知错误')}")
    else:
        lines.append("_无_")

    index_path = output_dir / "_index.md"
    index_path.write_text("\n".join(lines), encoding="utf-8")
    return index_path


def parse_dir(input_dir: Path, output_dir: Path, build_vector_index: bool = False):
    """批量解析目录，输出 .md 文件 + _index.md，可选构建向量索引。

    自动构建向量索引的触发条件（满足任一即触发）：
      - 文件数 > AUTO_VECTOR_THRESHOLD（默认 10）
      - 解析后总字符数 > AUTO_VECTOR_CHARS（默认 100,000）
    可通过 --build-index 显式开启（无论文件数/字符数多少）。
    """
    # ── 解析前：按文件数判断 ──────────────────────────────────────────────────
    _input_dir = Path(input_dir)
    file_count = sum(
        1 for f in _input_dir.rglob("*")
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS and not f.name.startswith("~")
    )
    auto_reason = None
    if not build_vector_index and file_count > AUTO_VECTOR_THRESHOLD:
        build_vector_index = True
        auto_reason = f"文件数 {file_count} > {AUTO_VECTOR_THRESHOLD}"

    _parse_dir_core(input_dir, output_dir)

    # ── 解析后：按总字符数判断（仅在未触发时检查）───────────────────────────
    if not build_vector_index:
        _output_dir = Path(output_dir)
        total_chars = sum(
            f.stat().st_size
            for f in _output_dir.glob("*.md")
            if f.name != "_index.md"
        )
        if total_chars > AUTO_VECTOR_CHARS:
            build_vector_index = True
            auto_reason = f"总文本量 {total_chars // 1000}K 字符 > {AUTO_VECTOR_CHARS // 1000}K"

    if auto_reason:
        print(f"📊 {auto_reason}，自动启用向量索引构建")

    if build_vector_index:
        vector_dir = output_dir.parent / "_vector_index"
        print(f"\n🔍 构建向量索引：{vector_dir}/")
        try:
            scripts_dir = str(Path(__file__).parent)
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)
            from build_index import build_index as _build_index
            _build_index(output_dir, vector_dir)
        except Exception as e:
            print(f"  ⚠️  向量索引构建失败（可选功能）: {e}", file=sys.stderr)
            print(f"  依赖安装: pip install lancedb sentence-transformers", file=sys.stderr)
            print(f"  也可手动运行: python3 build_index.py --docs {output_dir} --index {vector_dir}")
    else:
        vector_dir = output_dir.parent / "_vector_index"
        print(f"\n💡 提示（文件数 ≤ {AUTO_VECTOR_THRESHOLD} 且总字符数 ≤ {AUTO_VECTOR_CHARS // 1000}K，直接读 _index.md 即可）：")
        print(f"  · Claude 请先阅读 _index.md，根据风险关键词选择精读文件")
        print(f"  · 如需语义检索，可手动开启（文件数 > {AUTO_VECTOR_THRESHOLD} 或总字符 > {AUTO_VECTOR_CHARS // 1000}K 时自动触发）：")
        print(f"    python3 build_index.py --docs {output_dir} --index {vector_dir}")
        print(f"    python3 search_index.py --index {vector_dir} --query \"催缴函记录\"")


# 内部实现函数（原 parse_dir 逻辑）
def _parse_dir_core(input_dir: Path, output_dir: Path):
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = [
        f for f in sorted(input_dir.rglob("*"))
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
        and not f.name.startswith("~")
    ]

    if not files:
        print(f"⚠️  未找到支持的文件（{', '.join(SUPPORTED_EXTENSIONS)}）")
        return

    print(f"📁 找到 {len(files)} 份文件，开始解析...\n")

    scripts_dir = str(Path(__file__).parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    results = []
    for i, src in enumerate(files, 1):
        print(f"[{i}/{len(files)}] {src.name}")
        t0 = time.time()

        md_path = parse_file(src, output_dir)
        elapsed = time.time() - t0

        if md_path and md_path.exists():
            size_kb = round(md_path.stat().st_size / 1024)
            summary = get_file_summary(md_path)
            keywords = extract_keywords(md_path)
            results.append({
                "src_name": src.name,
                "md_name": md_path.name,
                "category": infer_category(src),
                "size_kb": size_kb,
                "keywords": keywords,
                "summary": summary,
                "success": True,
            })
            print(f"  → {md_path.name} ({size_kb}KB, {elapsed:.1f}s)\n")
        else:
            results.append({
                "src_name": src.name,
                "md_name": src.stem + ".md",
                "category": infer_category(src),
                "size_kb": 0,
                "keywords": "—",
                "summary": "",
                "success": False,
                "error": "解析失败",
            })

    index_path = build_index(results, output_dir, input_dir)

    success = sum(1 for r in results if r["success"])
    print(f"\n✅ 解析完成：{success}/{len(files)} 成功")
    print(f"📄 文件索引：{index_path}")
    return index_path


def main():
    parser = argparse.ArgumentParser(description="批量解析目录下的 PDF/Word/Excel 文件")
    parser.add_argument("input_dir", help="输入目录（含原始文件）")
    parser.add_argument("output_dir", help="输出目录（存放 .md 文件）")
    parser.add_argument("--build-index", action="store_true", help="解析完成后自动构建向量索引（需安装 lancedb）")
    args = parser.parse_args()

    parse_dir(Path(args.input_dir), Path(args.output_dir), build_vector_index=args.build_index)


if __name__ == "__main__":
    main()
