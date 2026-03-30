#!/usr/bin/env python3
"""
语义检索脚本（Claude 主要调用接口）
从 LanceDB 向量索引中检索与查询语义最相关的文档片段。
供 Claude 在风险识别阶段使用，替代全文阅读，大幅节约 Token。

用法：
  python3 search_index.py --index "_vector_index/" --query "催缴函记录是否完整"
  python3 search_index.py --index "_vector_index/" --query "招标审批" --top 5 --file "保洁合同.md"
  python3 search_index.py --index "_vector_index/" --query "OA审批流程" --top 3 --format json

输出：按相关度排列的文档片段（含文件名、内容、相关度分数）
"""

import argparse
import json
import sys
from pathlib import Path


def load_embedder(index_dir: Path):
    """
    自动检测索引时使用的 embedding 模型（读取 meta.json），
    加载对应的 embed 函数。
    """
    meta_path = index_dir / "meta.json"
    model_type = "local"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        model_type = meta.get("model", "local")

    if model_type == "openai":
        import os
        from openai import OpenAI
        client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
        def embed(text: str) -> list[float]:
            return client.embeddings.create(
                model="text-embedding-3-small", input=[text]
            ).data[0].embedding
        return embed
    else:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        def embed(text: str) -> list[float]:
            return model.encode(text, show_progress_bar=False).tolist()
        return embed


def search(
    index_dir: Path,
    query: str,
    top_k: int = 5,
    filter_file: str | None = None,
    min_score: float = 0.3,
) -> list[dict]:
    """
    语义检索，返回最相关的文档片段列表。

    Args:
        index_dir: LanceDB 索引目录
        query: 检索查询（中文自然语言）
        top_k: 返回结果数量
        filter_file: 限定在某个文件内检索
        min_score: 最低相关度阈值（cosine similarity）

    Returns:
        [{file, chunk_id, text, score}, ...]
    """
    try:
        import lancedb
    except ImportError:
        print("安装依赖: pip install lancedb sentence-transformers", file=sys.stderr)
        raise

    if not (index_dir / "docs.lance").exists() and not any(index_dir.iterdir() if index_dir.exists() else []):
        print(f"⚠️  向量索引不存在：{index_dir}", file=sys.stderr)
        print(f"   请先运行：python3 build_index.py --docs <解析目录> --index {index_dir}", file=sys.stderr)
        return []

    embed = load_embedder(index_dir)
    query_vec = embed(query)

    db = lancedb.connect(str(index_dir))
    tbl = db.open_table("docs")

    # 构建查询
    result = (
        tbl.search(query_vec)
        .metric("cosine")
        .limit(top_k * 3)  # 多取一些，后续过滤
    )

    if filter_file:
        result = result.where(f"file = '{filter_file}'", prefilter=True)

    rows = result.to_list()

    # 过滤低相关度，计算 cosine similarity（LanceDB 返回的 _distance 是距离，需转换）
    results = []
    for row in rows:
        score = 1.0 - row.get("_distance", 1.0)  # cosine distance → similarity
        if score >= min_score:
            results.append({
                "file": row["file"],
                "chunk_id": row["chunk_id"],
                "text": row["text"],
                "score": round(score, 4),
            })

    # 去重（同文件相邻块合并）
    deduped = []
    seen = set()
    for r in sorted(results, key=lambda x: -x["score"]):
        key = (r["file"], r["chunk_id"])
        if key not in seen:
            seen.add(key)
            deduped.append(r)
        if len(deduped) >= top_k:
            break

    return deduped


def format_results_text(results: list[dict], query: str) -> str:
    """格式化为 Claude 可直接阅读的文本输出。"""
    if not results:
        return f"未找到与「{query}」相关的内容。\n请尝试不同关键词，或直接阅读 _index.md 确认文件范围。"

    lines = [f"## 语义检索结果：「{query}」\n", f"找到 {len(results)} 个相关片段：\n", "---"]

    for i, r in enumerate(results, 1):
        lines.append(f"\n### [{i}] 文件：{r['file']}  相关度：{r['score']:.2%}")
        lines.append(f"\n{r['text']}\n")
        lines.append("---")

    lines.append(
        f"\n💡 提示：如需精读完整文件，请直接读取 `02_解析文本/{results[0]['file']}`"
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="语义检索文档索引（Claude 调用接口）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 检索催缴相关内容
  python3 search_index.py --index ./_vector_index/ --query "催缴函发送记录"

  # 限定在某个文件内检索
  python3 search_index.py --index ./_vector_index/ --query "合同金额" --file "保洁合同.md"

  # 输出 JSON（程序化使用）
  python3 search_index.py --index ./_vector_index/ --query "招标" --format json
        """,
    )
    parser.add_argument("--index", required=True, help="LanceDB 索引目录路径")
    parser.add_argument("--query", required=True, help="检索查询（自然语言）")
    parser.add_argument("--top", type=int, default=5, help="返回结果数量（默认 5）")
    parser.add_argument("--file", default=None, help="限定检索的文件名（可选）")
    parser.add_argument("--min-score", type=float, default=0.3, help="最低相关度（0-1，默认 0.3）")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="输出格式")
    args = parser.parse_args()

    results = search(
        index_dir=Path(args.index),
        query=args.query,
        top_k=args.top,
        filter_file=args.file,
        min_score=args.min_score,
    )

    if args.format == "json":
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print(format_results_text(results, args.query))


if __name__ == "__main__":
    main()
