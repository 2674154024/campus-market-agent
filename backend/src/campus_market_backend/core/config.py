"""应用配置。

配置优先从环境变量读取；backend/.env 存在时也会加载，便于本地开发。
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "校园二手交易系统 API"
    app_env: str = "development"
    api_prefix: str = "/api"

    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'campus_market.db').as_posix()}"

    jwt_secret: str = "dev-secret-change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    bcrypt_rounds: int = 12

    upload_dir: Path = PROJECT_ROOT / "uploads"
    max_upload_size_mb: int = 5

    # M5 校园交易知识库（Markdown，按二级标题切块）
    knowledge_dir: Path = PROJECT_ROOT / "knowledge"

    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost,https://localhost,capacitor://localhost"
    )

    # 统一大模型接口：deepseek（云端）或 local（本地 OpenAI 兼容服务）
    llm_provider: str = "deepseek"
    llm_temperature: float = 0.2

    # DeepSeek 云端（沿用 M3/M4 已使用的 LLM_* 配置）
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-chat"

    # 本地模型，例如 Ollama 的 OpenAI 兼容端点 http://127.0.0.1:11434/v1
    llm_local_base_url: str = "http://127.0.0.1:11434/v1"
    llm_local_model: str = "qwen2.5:7b"
    llm_local_api_key: str = ""

    llm_timeout_seconds: float = 30.0
    llm_max_tokens: int = 1200

    # M4 供需匹配：优先使用本地 BGE 模型与 ChromaDB，不可用时自动降级
    embedding_provider: str = "auto"  # auto / bge / hash
    embedding_model_dir: Path = PROJECT_ROOT / "models" / "bge-small-zh-v1.5"
    vector_store_backend: str = "auto"  # auto / chroma / memory
    vector_db_dir: Path = PROJECT_ROOT / "data" / "chroma"

    match_recall_limit: int = 30
    match_max_candidates: int = 200
    match_llm_rerank: bool = True
    match_llm_rerank_top_k: int = 5
    match_max_results: int = 10

    @property
    def embedding_model_path(self) -> Path:
        """本地 Embedding 模型目录；相对路径按 backend 目录解析。"""
        if self.embedding_model_dir.is_absolute():
            return self.embedding_model_dir
        return PROJECT_ROOT / self.embedding_model_dir

    @property
    def vector_db_path(self) -> Path:
        """ChromaDB 持久化目录；相对路径按 backend 目录解析。"""
        if self.vector_db_dir.is_absolute():
            return self.vector_db_dir
        return PROJECT_ROOT / self.vector_db_dir

    @property
    def knowledge_path(self) -> Path:
        """知识库目录的绝对路径；相对路径按 backend 目录解析。"""
        if self.knowledge_dir.is_absolute():
            return self.knowledge_dir
        return PROJECT_ROOT / self.knowledge_dir

    @property
    def upload_path(self) -> Path:
        """上传目录的绝对路径；相对路径按 backend 目录解析。"""
        if self.upload_dir.is_absolute():
            return self.upload_dir
        return PROJECT_ROOT / self.upload_dir

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "production"


settings = Settings()
