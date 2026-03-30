#!/usr/bin/env python3
"""
PDF 解析脚本
默认使用 pdfplumber（无需额外模型权重）。
可选使用 mineru 后端（需安装 mineru 包及模型权重）。
输出：纯文本 Markdown 文件（.md），不含图片引用。

用法:
  python3 parse_pdf.py input.pdf output_dir/            # 默认 pdfplumber
  python3 parse_pdf.py input.pdf output_dir/ --backend mineru          # mineru pipeline
  python3 parse_pdf.py input.pdf output_dir/ --backend mineru --method txt   # 强制文本模式
  python3 parse_pdf.py input.pdf output_dir/ --backend mineru --method ocr --api-url http://...  # OCR 调用 API
"""

import sys
import os
import re
import subprocess
import shutil
import argparse
from pathlib import Path


# ─── 默认后端：pdfplumber ───────────────────────────────────────────────────────

def _strip_image_refs(text: str) -> str:
    """移除 Markdown 中的图片引用行（![](...) 及 <figure> 标签等）。"""
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    text = re.sub(r'<figure>.*?</figure>', '', text, flags=re.DOTALL)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def parse_with_pdfplumber(pdf_path: Path, output_dir: Path) -> Path:
    """使用 pdfplumber 解析 PDF，输出纯文本 Markdown。"""
    try:
        import pdfplumber
    except ImportError:
        raise ImportError("请安装依赖：pip install pdfplumber")

    lines = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        total = len(pdf.pages)
        for i, page in enumerate(pdf.pages, 1):
            lines.append(f"\n<!-- 第 {i}/{total} 页 -->\n")

            # 提取表格
            tables = page.extract_tables()
            table_bboxes = []
            for table in tables:
                if not table:
                    continue
                bbox = page.find_tables()[len(table_bboxes)].bbox if page.find_tables() else None
                if bbox:
                    table_bboxes.append(bbox)
                lines.append("")
                for row in table:
                    cells = [str(c or "").strip().replace("\n", " ") for c in row]
                    lines.append("| " + " | ".join(cells) + " |")
                lines.append("")

            # 提取非表格区域文字
            if table_bboxes:
                try:
                    text_page = page
                    for bbox in table_bboxes:
                        text_page = text_page.outside_bbox(bbox)
                    text = text_page.extract_text(x_tolerance=3, y_tolerance=3) or ""
                except Exception:
                    text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            else:
                text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""

            if text.strip():
                lines.append(text)

    out_path = output_dir / f"{pdf_path.stem}.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


# ─── 可选后端：mineru ──────────────────────────────────────────────────────────

def _mineru_available() -> bool:
    return shutil.which("mineru") is not None


def parse_with_mineru(
    pdf_path: Path,
    output_dir: Path,
    method: str = "txt",
    api_url: str | None = None,
) -> Path | None:
    """
    使用 mineru 解析 PDF。
    method: txt（文本模式，无需 OCR 模型）/ ocr（需模型或 API）/ auto
    api_url: 当 method=ocr 时，指定 OpenAI 兼容的 VLM API 端点（不需要本地模型权重）
    """
    if not _mineru_available():
        print("  [mineru] 未安装或未在 PATH 中，跳过。安装：pip install mineru", file=sys.stderr)
        return None

    tmp_dir = output_dir / f"_mineru_tmp_{pdf_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # 构建命令
    cmd = ["mineru", "-p", str(pdf_path), "-o", str(tmp_dir), "-m", method]

    if api_url:
        # OCR 模式 + API 端点：无需本地模型权重
        cmd += ["-b", "vlm-http-client", "-u", api_url]
    else:
        # 文本模式：使用本地 pipeline（会自动下载 layout 模型）
        cmd += ["-b", "pipeline"]

    try:
        print(f"  [mineru] 命令: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if result.returncode != 0:
            print(f"  [mineru] 解析失败:\n{result.stderr[-500:]}", file=sys.stderr)
            return None

        # 查找输出的 .md 文件（mineru 输出在 tmp_dir/<pdf_stem>/<method>/<pdf_stem>.md）
        md_candidates = list(tmp_dir.rglob("*.md"))
        if not md_candidates:
            print("  [mineru] 未找到输出 .md 文件", file=sys.stderr)
            return None

        # 取最大的 .md 文件
        best = max(md_candidates, key=lambda p: p.stat().st_size)
        content = best.read_text(encoding="utf-8")

        # 移除图片引用（不输出图片）
        content = _strip_image_refs(content)

        out_path = output_dir / f"{pdf_path.stem}.md"
        out_path.write_text(content, encoding="utf-8")
        return out_path

    except subprocess.TimeoutExpired:
        print("  [mineru] 超时（>10分钟）", file=sys.stderr)
        return None
    except Exception as e:
        print(f"  [mineru] 异常: {e}", file=sys.stderr)
        return None
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)


# ─── 统一入口 ──────────────────────────────────────────────────────────────────

def parse_pdf(
    pdf_path: Path,
    output_dir: Path,
    backend: str = "pdfplumber",
    method: str = "txt",
    api_url: str | None = None,
) -> Path:
    """
    解析 PDF，输出纯文本 Markdown（不含图片）。

    backend:
      pdfplumber (默认) — 无需模型权重，速度快，适合文字型 PDF
      mineru             — 更高质量，需安装 mineru 及下载模型权重；
                           method=ocr + api_url 时可免下载本地权重

    method (仅 mineru 有效): txt / ocr / auto
    api_url (仅 mineru + method=ocr 有效): OpenAI 兼容 VLM API 地址
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = Path(pdf_path)

    if backend == "mineru":
        print(f"  [mineru] 解析: {pdf_path.name}  method={method}" +
              (f"  api_url={api_url}" if api_url else ""))
        result = parse_with_mineru(pdf_path, output_dir, method=method, api_url=api_url)
        if result:
            print(f"  ✅ mineru → {result.name}")
            return result
        print("  ⚠️  mineru 失败，回退到 pdfplumber")

    # 默认 / 回退
    print(f"  [pdfplumber] 解析: {pdf_path.name}")
    result = parse_with_pdfplumber(pdf_path, output_dir)
    print(f"  ✅ pdfplumber → {result.name}")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="PDF → Markdown（纯文本，无图片）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 parse_pdf.py report.pdf output/                        # 默认 pdfplumber
  python3 parse_pdf.py report.pdf output/ --backend mineru       # mineru txt 模式
  python3 parse_pdf.py scan.pdf output/ --backend mineru --method ocr --api-url http://localhost:30000
        """
    )
    parser.add_argument("pdf", help="PDF 文件路径")
    parser.add_argument("output_dir", help="输出目录")
    parser.add_argument(
        "--backend",
        choices=["pdfplumber", "mineru"],
        default="pdfplumber",
        help="解析后端（默认 pdfplumber）",
    )
    parser.add_argument(
        "--method",
        choices=["txt", "ocr", "auto"],
        default="txt",
        help="mineru 解析模式（默认 txt；仅 --backend mineru 时有效）",
    )
    parser.add_argument(
        "--api-url",
        dest="api_url",
        default=None,
        help="OCR API 端点（OpenAI 兼容）；仅 --backend mineru --method ocr 时有效，可免下载本地模型",
    )
    args = parser.parse_args()

    out = parse_pdf(
        Path(args.pdf),
        Path(args.output_dir),
        backend=args.backend,
        method=args.method,
        api_url=args.api_url,
    )
    print(f"输出: {out}")


if __name__ == "__main__":
    main()
