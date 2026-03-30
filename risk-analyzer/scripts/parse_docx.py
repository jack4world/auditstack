#!/usr/bin/env python3
"""
Word (.docx) 解析脚本
使用 python-docx 提取文字、表格、批注，转换为 Markdown。
处理嵌套表格、合并单元格、多级标题等非标准格式。
输出：.md 文件
"""

import sys
import argparse
from pathlib import Path


def cell_text(cell) -> str:
    """提取单元格所有段落文字，合并换行。"""
    texts = []
    for para in cell.paragraphs:
        t = para.text.strip()
        if t:
            texts.append(t)
    # 处理嵌套表格（递归提取）
    for nested_table in cell.tables:
        for row in nested_table.rows:
            for nested_cell in row.cells:
                t = cell_text(nested_cell)
                if t:
                    texts.append(f"[{t}]")
    return " ".join(texts)


def table_to_md(table) -> list[str]:
    """将 docx 表格转为 Markdown 表格，处理合并单元格。"""
    lines = []
    rows = table.rows
    if not rows:
        return lines

    # 提取所有行的单元格内容（合并单元格取第一次出现的值）
    seen_cells = set()
    grid = []
    for row in rows:
        row_texts = []
        for cell in row.cells:
            cell_id = id(cell._tc)
            if cell_id in seen_cells:
                row_texts.append("")  # 合并单元格占位
            else:
                seen_cells.add(cell_id)
                row_texts.append(cell_text(cell).replace("|", "｜").replace("\n", " "))
        grid.append(row_texts)

    if not grid:
        return lines

    # 生成 Markdown 表格
    col_count = max(len(r) for r in grid)
    for i, row in enumerate(grid):
        # 补齐列数
        while len(row) < col_count:
            row.append("")
        lines.append("| " + " | ".join(row) + " |")
        if i == 0:
            lines.append("|" + "|".join([" --- "] * col_count) + "|")

    return lines


def heading_level(para) -> int:
    """返回段落的标题级别（0 表示非标题）。"""
    style_name = para.style.name.lower() if para.style else ""
    if "heading 1" in style_name or style_name == "标题 1":
        return 1
    if "heading 2" in style_name or style_name == "标题 2":
        return 2
    if "heading 3" in style_name or style_name == "标题 3":
        return 3
    if "heading" in style_name or "标题" in style_name:
        return 4
    return 0


def parse_docx(docx_path: Path, output_dir: Path) -> Path:
    """
    解析 Word 文档，输出 Markdown。
    按文档顺序处理：段落 + 表格（保持位置关系）。
    """
    try:
        from docx import Document
        from docx.oxml.ns import qn
    except ImportError:
        print("安装依赖: pip install python-docx", file=sys.stderr)
        raise

    output_dir.mkdir(parents=True, exist_ok=True)
    doc = Document(str(docx_path))
    lines = []

    # 按文档顺序遍历（段落和表格交替出现）
    body = doc.element.body
    for child in body:
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag

        if tag == "p":
            # 处理段落
            from docx.text.paragraph import Paragraph
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                lines.append("")
                continue

            level = heading_level(para)
            if level:
                lines.append(f"\n{'#' * level} {text}\n")
            else:
                # 检测列表样式
                style_name = para.style.name.lower() if para.style else ""
                if "list" in style_name or "列表" in style_name:
                    lines.append(f"- {text}")
                else:
                    lines.append(text)

        elif tag == "tbl":
            # 处理表格
            from docx.table import Table
            table = Table(child, doc)
            lines.append("")
            lines.extend(table_to_md(table))
            lines.append("")

    # 提取批注（如有）
    comments = []
    try:
        comments_part = doc.part.comments_part
        if comments_part:
            for comment in comments_part.element.findall(f".//{qn('w:comment')}"):
                author = comment.get(qn("w:author"), "")
                texts = [p.text for p in comment.findall(f".//{qn('w:t')}") if p.text]
                if texts:
                    comments.append(f"- [{author}] {''.join(texts)}")
    except Exception:
        pass

    if comments:
        lines.append("\n\n---\n\n## 批注记录\n")
        lines.extend(comments)

    out_path = output_dir / f"{docx_path.stem}.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  ✅ python-docx → {out_path.name}")
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Word (.docx) → Markdown 解析")
    parser.add_argument("docx", help="Word 文件路径")
    parser.add_argument("output_dir", help="输出目录")
    args = parser.parse_args()

    out = parse_docx(Path(args.docx), Path(args.output_dir))
    print(f"输出: {out}")


if __name__ == "__main__":
    main()
