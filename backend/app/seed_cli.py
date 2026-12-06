"""预置知识源入库独立子进程：即使本进程被 OOM 杀掉，也不影响主服务进程。

由主服务后台任务以 `python -m app.seed_cli` 方式拉起；
成功后按 embedding 配置写标记，避免重复入库及跨模型复用旧向量。
"""
import sys
import threading
import time
from pathlib import Path

import app.core.sqlite_compat  # noqa: F401  必须先打 sqlite3 补丁


def _memory_sampler(stop: threading.Event) -> None:
    from app.core.logging import logger

    while not stop.is_set():
        try:
            current = int(Path("/sys/fs/cgroup/memory.current").read_text().strip())
            logger.info("seed 进程内存占用：%.0fMB / %sMB", current / 1048576, "4096")
        except Exception:
            pass
        stop.wait(5)


def main() -> int:
    from app.core import backup
    from app.core.config import get_settings
    from app.core.db import SessionLocal
    from app.core.logging import logger
    from app.main import _seed_preset
    from app.services.embeddings import embedding_cache_key

    settings = get_settings()
    Path(settings.chroma_abs).mkdir(parents=True, exist_ok=True)

    backup.restore_if_missing()

    stop = threading.Event()
    threading.Thread(target=_memory_sampler, args=(stop,), daemon=True).start()
    try:
        logger.info("seed 子进程开始：预置知识源入库")
        with SessionLocal() as session:
            _seed_preset(session)
        Path(f"/tmp/data/.seeded-{embedding_cache_key()}").touch()
        logger.info("seed 子进程完成")
        return 0
    except Exception:
        logger.exception("seed 子进程失败")
        return 1
    finally:
        stop.set()


if __name__ == "__main__":
    sys.exit(main())
