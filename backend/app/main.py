from contextlib import asynccontextmanager
import asyncio
import uuid
from pathlib import Path

import app.core.sqlite_compat  # noqa: F401  必须在 chromadb/sqlalchemy 之前打 sqlite3 补丁

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from app.api import auth, documents, events, manuals
from app.core.config import BASE_DIR, get_settings
from app.core.errors import AppError, ErrorCode, app_error_handler, error_body, unhandled_error_handler
from app.core.logging import logger, trace_id_var


def _run_migrations() -> None:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    command.upgrade(cfg, "head")


def _seed_one(session, path: Path, owner: str) -> None:
    """单个预置文件入库（幂等：同名已解析则跳过；失败残留软删后重试）。"""
    from app.models import Document
    from app.services.ingest.service import ingest_document

    existing = (
        session.query(Document)
        .filter(Document.filename == path.name, Document.is_preset.is_(True), Document.deleted.is_(False))
        .first()
    )
    if existing is not None and existing.status == "parsed" and existing.chunks:
        from app.services.rag.store import get_store

        if get_store().has_document(existing.chunks[0].collection, f"doc{existing.id}"):
            return
    if existing is not None:
        existing.deleted = True
        session.commit()
    if not path.exists():
        logger.warning("预置知识源不存在：%s", path)
        return
    file_type = path.suffix.lower().lstrip(".")
    logger.info("开始入库预置知识源：%s", path.name)
    try:
        ingest_document(
            session,
            file_path=str(path),
            filename=path.name,
            file_type=file_type,
            content_category="范文",
            is_preset=True,
            owner=owner,
        )
        logger.info("预置知识源入库完成：%s", path.name)
    except Exception:
        logger.exception("预置知识源入库失败：%s", path.name)


def _seed_preset(session) -> None:
    """出厂预置：教材范例库 + 成品模板参考（真实说明书，供大纲结构对齐与写作参照）。"""
    settings = get_settings()
    if settings.seed_exemplar_md_abs:
        _seed_one(session, Path(settings.seed_exemplar_md_abs), "教研室-资料组")
    tpl_dir = settings.seed_template_dir_abs
    if tpl_dir and Path(tpl_dir).is_dir():
        for p in sorted(Path(tpl_dir).iterdir()):
            if p.suffix.lower() in (".docx", ".md", ".pdf"):
                _seed_one(session, p, "教研室-题目组")


async def _startup(app: FastAPI) -> None:
    settings = get_settings()
    from app.core.db import SessionLocal
    from app.core.logging import logger

    # 先恢复云端快照再迁移，避免新空库占位导致旧数据无法恢复
    from app.core import backup

    try:
        Path(settings.chroma_abs).mkdir(parents=True, exist_ok=True)
        settings.upload_dir_path.mkdir(parents=True, exist_ok=True)
        await run_in_threadpool(backup.restore_if_missing)
        await run_in_threadpool(_run_migrations)
    except Exception:
        logger.exception("启动初始化失败")
        raise

    async def _background_init():
        # 预置入库放独立子进程：模型下载/向量化即使把子进程 OOM 掉，主服务进程也存活
        import sys

        from app.services.embeddings import embedding_cache_key

        marker = Path(f"/tmp/data/.seeded-{embedding_cache_key()}")

        async def _seed_subprocess():
            while not marker.exists():
                logger.info("启动：预置知识源入库（子进程）")
                try:
                    proc = await asyncio.create_subprocess_exec(
                        sys.executable, "-m", "app.seed_cli",
                        stdout=sys.stderr, stderr=sys.stderr,
                    )
                    rc = await proc.wait()
                    if rc == 0:
                        break
                    logger.warning("预置入库子进程退出码 %s，60s 后重试", rc)
                except Exception:
                    logger.exception("预置入库子进程启动失败，60s 后重试")
                await asyncio.sleep(60)

        asyncio.create_task(_seed_subprocess())
        await backup.backup_loop()

    task = asyncio.create_task(_background_init())
    yield
    task.cancel()


app = FastAPI(title="机械夹具说明书生成 Agent", lifespan=_startup)


@app.middleware("http")
async def trace_middleware(request, call_next):
    trace_id = request.headers.get("X-Trace-Id") or uuid.uuid4().hex[:16]
    token = trace_id_var.set(trace_id)
    try:
        response = await call_next(request)
    finally:
        trace_id_var.reset(token)
    response.headers["X-Trace-Id"] = trace_id
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content=error_body(ErrorCode.INVALID_PARAM, f"参数校验失败：{exc.errors()[:2]}"))


app.include_router(auth.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(manuals.router, prefix="/api/v1")
app.include_router(events.router, prefix="/api/v1")

_settings = get_settings()
if _settings.sentry_dsn:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=_settings.sentry_dsn, environment=_settings.env, traces_sample_rate=0.2)
    except Exception:
        from app.core.logging import logger

        logger.exception("Sentry 初始化失败")


@app.get("/api/v1/health")
def health():
    return {"ok": True}


static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
def index():
    from fastapi.responses import RedirectResponse

    return RedirectResponse("/static/index.html")
