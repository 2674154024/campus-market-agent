"""下载 M4 本地语义模型 bge-small-zh-v1.5（ModelScope）。

用法：
    python -m campus_market_backend.scripts.download_embedding_model

模型默认保存到 backend/models/bge-small-zh-v1.5。已存在的文件会跳过。
不下载模型时，匹配服务会自动使用哈希向量降级，功能仍可运行。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import httpx

from campus_market_backend.core.config import settings

MODEL_BASE_URL = "https://www.modelscope.cn/models/BAAI/bge-small-zh-v1.5/resolve/master"
MODEL_FILES = (
    "config.json",
    "modules.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
    "model.safetensors",
    "1_Pooling/config.json",
)


def download_embedding_model(target: Path) -> list[Path]:
    """下载缺失的模型文件，返回本次下载的文件列表。"""
    target.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []
    timeout = httpx.Timeout(180.0, connect=30.0)
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for name in MODEL_FILES:
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.is_file() and destination.stat().st_size > 0:
                print(f"跳过 {name}（{destination.stat().st_size} 字节）")
                continue

            partial = destination.with_suffix(destination.suffix + ".part")
            url = f"{MODEL_BASE_URL}/{name}"
            print(f"下载 {name} ...")
            with client.stream("GET", url) as response:
                response.raise_for_status()
                with partial.open("wb") as handle:
                    for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                        handle.write(chunk)
            partial.replace(destination)
            downloaded.append(destination)
            print(f"完成 {name}（{destination.stat().st_size} 字节）")
    return downloaded


def main() -> None:
    parser = argparse.ArgumentParser(description="下载 bge-small-zh-v1.5 语义模型")
    parser.add_argument(
        "--target",
        type=Path,
        default=settings.embedding_model_path,
        help="模型目录，默认为 EMBEDDING_MODEL_DIR",
    )
    args = parser.parse_args()
    downloaded = download_embedding_model(args.target)
    if downloaded:
        print(f"模型已下载到 {args.target}")
    else:
        print(f"模型文件已齐全：{args.target}")


if __name__ == "__main__":
    main()
