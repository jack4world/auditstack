#!/usr/bin/env python3
"""
向量索引构建脚本
将解析后的 .md 文件分块，使用 sentence-transformers 做本地 embedding，
存入 LanceDB 本地向量库，供 search_index.py 语义检索使用。

文件仍落在磁盘（.md 原文不动），LanceDB 只做索引层。

用法：
  python3 build_index.py --docs "工作底稿/02_解析文本/" --index "工作底稿/_vector_index/"
  python3 build_index.py --docs ./02_解析文本/ --index ./_vector_index/ --model openai

依赖安装：
  pip install lancedb sentence-transformers       # 本地 embedding（默认）
  pip install lancedb openai                       # OpenAI embedding（可选）
"""

import argparse
import os
import re
import sys
from pathlib import Path


# ── 配置 ─────────────────────────────────────────────────────────────────────

DEFAULT_MODEL = "local"  # "local" | "openai"
LOCAL_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"  # 支持中文
OPENAI_MODEL_NAME = "text-embedding-3-small"

CHUNK_SIZE = 400      # 每块约 400 汉字（~500 token）
CHUNK_OVERLAP = 50    # 块间重叠字符数（保持上下文连贯）
TABLE_NAME = "docs"


# ── 分块 ─────────────────────────────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    按段落优先分块，避免在句子中间截断。
    - 先按空行分段
    - 段落过长则按句号/换行继续切割
    - 保持 overlap 个字符的上下文重叠
    """
    # 清理多余空白
    text = re.sub(r"\n{3,}", "\n\n", text.strip())

    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) <= chunk_size:
            current = (current + "\n\n" + para).strip()
        else:
            if current:
                chunks.append(current)
            # 长段落单独切分
            if len(para) > chunk_size:
                for i in range(0, len(para), chunk_size - overlap):
                    chunks.append(para[i : i + chunk_size])
                current = para[-(overlap):]
            else:
                current = para

    if current:
        chunks.append(current)

    return [c for c in chunks if len(c.strip()) > 20]  # 过滤空块


# ── Embedding 工厂 ─────────────────────────────────────────────────────────────

def get_embedder(model_type: str):
    """返回 embed(texts) → list[list[float]] 的函数。"""
    if model_type == "openai":
        try:
            from openai import OpenAI
        except ImportError:
            print("安装依赖: pip install openai", file=sys.stderr)
            raise

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise EnvironmentError("请设置 OPENAI_API_KEY 环境变量")

        client = OpenAI(api_key=api_key)

        def embed(texts: list[str]) -> list[list[float]]:
            response = client.embeddings.create(model=OPENAI_MODEL_NAME, input=texts)
            return [item.embedding for item in response.data]

        return embed, client.embeddings.create(model=OPENAI_MODEL_NAME, input=["test"]).data[0].embedding.__len__()

    else:  # local sentence-transformers
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            print("安装依赖: pip install sentence-transformers", file=sys.stderr)
            raise

        print(f"  加载本地 embedding 模型: {LOCAL_MODEL_NAME}（首次下载约 300MB）")
        model = SentenceTransformer(LOCAL_MODEL_NAME)
        dim = model.get_sentence_embedding_dimension()

        def embed(texts: list[str]) -> list[list[float]]:
            return model.encode(texts, show_progress_bar=False).tolist()

        return embed, dim


# ── 主流程 ────────────────────────────────────────────────────────────────────

def build_index(docs_dir: Path, index_dir: Path, model_type: str = DEFAULT_MODEL, batch_size: int = 32):
    """
    扫描 docs_dir 下所有 .md 文件，分块后建立 LanceDB 向量索引。
    """
    try:
        import lancedb
    except ImportError:
        print("安装依赖: pip install lancedb", file=sys.stderr)
        raise

    md_files = sorted(docs_dir.rglob("*.md"))
    # 跳过索引文件本身
    md_files = [f for f in md_files if f.name != "_index.md"]

    if not md_files:
        print(f"⚠️  {docs_dir} 下未找到 .md 文件，请先运行 parse_dir.py")
        return

    print(f"\n📚 找到 {len(md_files)} 个文档，开始构建向量索引...")

    # 初始化 embedding 函数
    embed_fn, dim = get_embedder(model_type)

    # 分块所有文档
    records = []
    for md_file in md_files:
        text = md_file.read_text(encoding="utf-8")
        chunks = chunk_text(text)
        for i, chunk in enumerate(chunks):
            records.append({
                "file": md_file.name,
                "chunk_id": i,
                "text": chunk,
                "char_count": len(chunk),
            })

    print(f"  共 {len(records)} 个文本块（来自 {len(md_files)} 个文件）")

    # 批量 embedding
    texts = [r["text"] for r in records]
    print(f"  正在生成 embedding（模型: {model_type}，共 {len(texts)} 块）...")

    vectors = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        vecs = embed_fn(batch)
        vectors.extend(vecs)
        print(f"  [{i + len(batch)}/{len(texts)}]", end="\r")

    print()

    # 写入 LanceDB
    index_dir.mkdir(parents=True, exist_ok=True)
    db = lancedb.connect(str(index_dir))

    import pyarrow as pa

    schema = pa.schema([
        pa.field("file", pa.utf8()),
        pa.field("chunk_id", pa.int32()),
        pa.field("text", pa.utf8()),
        pa.field("char_count", pa.int32()),
        pa.field("vector", pa.list_(pa.float32(), dim)),
    ])

    data = [
        {**rec, "vector": vectors[i]}
        for i, rec in enumerate(records)
    ]

    if TABLE_NAME in db.table_names():
        db.drop_table(TABLE_NAME)

    tbl = db.create_table(TABLE_NAME, data=data, schema=schema)
    # 创建向量索引（文件数多时加速检索）
    if len(records) > 256:
        tbl.create_index(metric="cosine")

    print(f"\n✅ 向量索引已构建：{index_dir}/")
    print(f"   文档数：{len(md_files)}  文本块数：{len(records)}  向量维度：{dim}")
    print(f"\n💡 使用 search_index.py 进行语义检索：")
    print(f"   python3 search_index.py --index \"{index_dir}\" --query \"催缴函记录\"")


def main():
    parser = argparse.ArgumentParser(description="构建文档向量索引（LanceDB）")
    parser.add_argument("--docs", required=True, help="解析文本目录（含 .md 文件）")
    parser.add_argument("--index", required=True, help="索引输出目录（_vector_index/）")
    parser.add_argument("--model", choices=["local", "openai"], default=DEFAULT_MODEL,
                        help="embedding 模型（local=sentence-transformers，openai=OpenAI API）")
    parser.add_argument("--batch", type=int, default=32, help="embedding 批次大小")
    args = parser.parse_args()

    build_index(Path(args.docs), Path(args.index), args.model, args.batch)


if __name__ == "__main__":
    main()
