from functools import lru_cache
import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/（config.py 位于 app/core/ 下）


def _abs(p: str) -> str:
    path = Path(p)
    return str(path if path.is_absolute() else (BASE_DIR / path).resolve())


class Settings(BaseSettings):
    # 显式指定的 .env 优先于进程环境变量（本机存在全局 LLM_API_KEY，会覆盖 .env，导致密钥错乱）
    model_config = SettingsConfigDict(
        env_file=os.environ.get("FIXTURE_ENV_FILE", BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

    # LLM（OpenAI 兼容协议）
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-v4.1-flash"
    llm_timeout_seconds: int = 180
    llm_max_retries: int = 3
    # 千问推理模型关闭思维链，降低首 token 延迟
    llm_enable_thinking: bool = False

    # Embedding
    embedding_provider: str = "dashscope"  # local | dashscope
    embedding_model: str = "qwen3.7-text-embedding-flash"

    # 运行环境（dev / prod）
    env: str = "dev"

    # 存储（相对路径基于 backend/ 解析；veFaaS 上 DATABASE_URL 指到 /tmp/data/app.db）
    database_url: str = "sqlite:///./data/app.db"
    chroma_dir: str = "./data/chroma"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 100

    # 登录：逗号分隔的邀请码列表；token 签名密钥（prod 必须通过环境变量注入）
    invite_codes: str = ""
    token_secret: str = "dev-only-secret-change-me"
    token_ttl_seconds: int = 7 * 24 * 3600

    # 监控
    sentry_dsn: str = ""

    # 文件/备份对象存储：local=本地磁盘；s3=火山 TOS（S3 兼容）
    storage_provider: str = "local"  # local | s3
    s3_endpoint: str = "https://tos-s3-cn-beijing.volces.com"
    s3_region: str = "cn-beijing"
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_prefix: str = "fixture-manual"
    backup_interval_seconds: int = 300

    @property
    def invite_code_list(self) -> list[str]:
        return [c.strip() for c in self.invite_codes.split(",") if c.strip()]

    @property
    def is_prod(self) -> bool:
        return self.env.lower() == "prod"

    # 出厂预置知识源
    seed_exemplar_md: str = ""
    # 成品模板参考目录（docx/md 全部入库为范文，作为大纲结构与写作参考）
    seed_template_dir: str = ""

    @property
    def upload_dir_path(self) -> Path:
        p = Path(self.upload_abs)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def chroma_abs(self) -> str:
        return _abs(self.chroma_dir)

    @property
    def upload_abs(self) -> str:
        return _abs(self.upload_dir)

    @property
    def database_abs(self) -> str:
        url = self.database_url
        prefix = "sqlite:///"
        if url.startswith(prefix):
            rest = url[len(prefix):]
            if rest.startswith("/"):  # 已是绝对路径
                return url
            p = Path(_abs(rest))
            return "sqlite:///" + p.as_posix()
        return url

    @property
    def seed_exemplar_md_abs(self) -> str:
        return _abs(self.seed_exemplar_md) if self.seed_exemplar_md else ""

    @property
    def seed_template_dir_abs(self) -> str:
        return _abs(self.seed_template_dir) if self.seed_template_dir else ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
