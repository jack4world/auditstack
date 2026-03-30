#!/usr/bin/env python3
"""
Excel (.xlsx/.xls) 解析脚本
- .xlsx：使用 openpyxl（支持合并单元格）
- .xls：使用 xlrd（旧格式，openpyxl 不支持）
每个 Sheet 转为 Markdown 表格，处理多表头、合并单元格、多 Sheet 等非标准格式。
输出：.md 文件（每个 Sheet 作为一个 section）
"""

import sys
import argparse
from pathlib import Path


# ─── openpyxl 路径（.xlsx） ────────────────────────────────────────────────────

def unmerge_cells(ws):
    """展开合并单元格：将合并区域的值填充到所有从属单元格。返回 {(row, col): value}"""
    from openpyxl.utils import range_boundaries

    merged_map: dict[tuple[int, int], object] = {}
    for merged_range in ws.merged_cells.ranges:
        min_col, min_row, max_col, max_row = range_boundaries(str(merged_range))
        master_value = ws.cell(min_row, min_col).value
        for r in range(min_row, max_row + 1):
            for c in range(min_col, max_col + 1):
                merged_map[(r, c)] = master_value
    return merged_map


def cell_value(ws, row: int, col: int, merged_map: dict) -> str:
    """获取单元格值，合并单元格取主值。"""
    if (row, col) in merged_map:
        v = merged_map[(row, col)]
    else:
        v = ws.cell(row, col).value

    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:g}"
    return str(v).strip().replace("\n", " ").replace("|", "｜")


def sheet_to_md(ws) -> list[str]:
    """将单个 openpyxl Sheet 转换为 Markdown 表格。"""
    merged_map = unmerge_cells(ws)

    min_row = ws.min_row
    max_row = ws.max_row
    min_col = ws.min_column
    max_col = ws.max_column

    if not max_row or not max_col:
        return []

    lines = []
    first_data_row = True

    for r in range(min_row, max_row + 1):
        row_values = [cell_value(ws, r, c, merged_map) for c in range(min_col, max_col + 1)]

        if not any(v.strip() for v in row_values):
            continue

        lines.append("| " + " | ".join(row_values) + " |")

        if first_data_row:
            col_count = max_col - min_col + 1
            lines.append("|" + "|".join([" --- "] * col_count) + "|")
            first_data_row = False

    return lines


def _parse_xlsx_openpyxl(xlsx_path: Path, output_dir: Path, max_rows_per_sheet: int) -> Path:
    """使用 openpyxl 解析 .xlsx 文件。"""
    import openpyxl

    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True, read_only=False)
    lines = [f"# {xlsx_path.name}\n"]

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        lines.append(f"\n## Sheet: {sheet_name}\n")

        total_rows = ws.max_row or 0
        if total_rows > max_rows_per_sheet:
            lines.append(
                f"> ⚠️ 本 Sheet 共 {total_rows} 行，仅展示前 {max_rows_per_sheet} 行（节约 Token）。\n"
            )
            ws.max_row = max_rows_per_sheet

        sheet_lines = sheet_to_md(ws)
        lines.extend(sheet_lines if sheet_lines else ["_（空 Sheet）_"])
        lines.append("")

    out_path = output_dir / f"{xlsx_path.stem}.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  ✅ openpyxl → {out_path.name}（{len(wb.sheetnames)} 个 Sheet）")
    return out_path


# ─── xlrd 路径（.xls） ─────────────────────────────────────────────────────────

def _fmt_xls_value(v) -> str:
    """格式化 xlrd 读取的单元格值。"""
    if v is None or v == "":
        return ""
    if isinstance(v, float):
        # 整数值去掉小数点
        if v == int(v):
            return str(int(v))
        return f"{v:g}"
    return str(v).strip().replace("\n", " ").replace("|", "｜")


def _parse_xlsx_xlrd(xls_path: Path, output_dir: Path, max_rows_per_sheet: int) -> Path:
    """使用 xlrd 解析旧版 .xls 文件。"""
    import xlrd

    wb = xlrd.open_workbook(str(xls_path))
    lines = [f"# {xls_path.name}\n"]

    for sheet_name in wb.sheet_names():
        ws = wb.sheet_by_name(sheet_name)
        lines.append(f"\n## Sheet: {sheet_name}\n")

        nrows = ws.nrows
        ncols = ws.ncols

        if nrows == 0 or ncols == 0:
            lines.append("_（空 Sheet）_")
            lines.append("")
            continue

        if nrows > max_rows_per_sheet:
            lines.append(
                f"> ⚠️ 本 Sheet 共 {nrows} 行，仅展示前 {max_rows_per_sheet} 行（节约 Token）。\n"
            )
            nrows = max_rows_per_sheet

        first_data_row = True
        for r in range(nrows):
            row_values = [_fmt_xls_value(ws.cell_value(r, c)) for c in range(ncols)]

            if not any(v.strip() for v in row_values):
                continue

            lines.append("| " + " | ".join(row_values) + " |")

            if first_data_row:
                lines.append("|" + "|".join([" --- "] * ncols) + "|")
                first_data_row = False

        lines.append("")

    out_path = output_dir / f"{xls_path.stem}.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  ✅ xlrd → {out_path.name}（{wb.nsheets} 个 Sheet）")
    return out_path


# ─── 统一入口 ──────────────────────────────────────────────────────────────────

def parse_xlsx(xlsx_path: Path, output_dir: Path, max_rows_per_sheet: int = 2000) -> Path:
    """
    解析 Excel 文件（.xlsx 或 .xls），每个 Sheet 输出为 Markdown section。
    - .xlsx → openpyxl（支持合并单元格）
    - .xls  → xlrd（旧版格式）
    max_rows_per_sheet：超过此行数的 Sheet 只取前 N 行并提示截断（节约 Token）。
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = xlsx_path.suffix.lower()

    if suffix == ".xls":
        try:
            import xlrd  # noqa: F401
        except ImportError:
            print("安装依赖: pip install xlrd", file=sys.stderr)
            raise
        return _parse_xlsx_xlrd(xlsx_path, output_dir, max_rows_per_sheet)
    else:
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            print("安装依赖: pip install openpyxl", file=sys.stderr)
            raise
        return _parse_xlsx_openpyxl(xlsx_path, output_dir, max_rows_per_sheet)


def main():
    parser = argparse.ArgumentParser(description="Excel (.xlsx/.xls) → Markdown 解析")
    parser.add_argument("xlsx", help="Excel 文件路径（.xlsx 或 .xls）")
    parser.add_argument("output_dir", help="输出目录")
    parser.add_argument("--max-rows", type=int, default=2000, help="每个 Sheet 最大行数（默认 2000）")
    args = parser.parse_args()

    out = parse_xlsx(Path(args.xlsx), Path(args.output_dir), args.max_rows)
    print(f"输出: {out}")


if __name__ == "__main__":
    main()
