FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# sentence-transformers / PyTorch CPU 运行时依赖
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend

ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ARG TORCH_INDEX_URL=https://mirrors.nju.edu.cn/pytorch/whl/cpu
ARG TORCH_VERSION=2.16.0+cpu
ENV PIP_INDEX_URL=${PIP_INDEX_URL}

COPY pyproject.toml ./
COPY src ./src

# 先安装 CPU 版 PyTorch，避免拉取 CUDA 依赖导致镜像过大；
# PyPI 与 PyTorch 均使用国内镜像加速，可通过 --build-arg 覆盖。
RUN pip install --index-url "${TORCH_INDEX_URL}" \
        --extra-index-url "${PIP_INDEX_URL}" \
        "torch==${TORCH_VERSION}" \
    && pip install -e ".[embeddings]"

# 大文件放在依赖安装之后，便于复用构建缓存
COPY knowledge ./knowledge
COPY models ./models

RUN mkdir -p /data/uploads /data/chroma

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=8)" || exit 1

CMD ["python", "-m", "uvicorn", "campus_market_backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
