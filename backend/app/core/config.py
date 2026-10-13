"""全局配置：从环境变量 / .env 读取。"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 应用 ----
    app_name: str = "Multi-Agent Platform"
    api_v1_prefix: str = "/api"
    debug: bool = False

    # ---- CORS ----
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    # ---- 大模型（主：负责生成） ----
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    # 常规生成用 flash（便宜、快、支持工具/JSON/图像，1M 上下文）
    deepseek_model: str = "deepseek-flash"
    # 复杂规划/强推理用 pro（按需调用）
    planner_model: str = "deepseek-v4-pro"
    llm_temperature: float = 0.3
    llm_timeout: int = 60
    # 是否启用思考模式（强制工具调用 required 时必须为 false）
    enable_thinking: bool = False

    # ---- 决策模型（轻量：只做规划/路由/评分，Jev 思路） ----
    decision_model: str = "deepseek-flash"
    decision_temperature: float = 0.0

    # ---- Agent 编排 ----
    agent_max_steps: int = 12
    review_max_revisions: int = 2
    enable_human_in_loop: bool = False
    enable_redis_checkpoint: bool = True

    # ---- 安全：API Key 鉴权 + 限流 ----
    # 配置后，访问 /api 需携带 X-API-Key；为空则不启用（本地开发）
    api_key: str = ""
    # 每客户端每分钟最大请求数（基于 Redis 固定窗口，跨 worker 共享）
    rate_limit_per_minute: int = 60

    # ---- 记忆 ----
    short_term_window: int = 20
    long_term_top_k: int = 5
    vector_db_dir: str = "data/vector_db"

    # ---- Redis / Celery ----
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ---- MCP ----
    mcp_servers_config: str = "app/mcp/servers.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
