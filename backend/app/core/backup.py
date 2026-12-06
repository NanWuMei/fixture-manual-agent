"""SQLite + Chroma 定时备份到 TOS；启动时本地缺失则从云端恢复。

veFaaS 实例磁盘是临时的（/tmp/data），靠这个模块保证"实例重建后数据不丢"。
仅 storage_provider=s3 时生效；local 模式完全 no-op（开发机不需要备份）。
"""
import asyncio
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path

from app.core import storage
from app.core.config import get_settings
from app.core.logging import logger

DB_BACKUP_NAME = "db_backup/app.db"
CHROMA_BACKUP_NAME = "db_backup/chroma.zip"


def _db_path() -> Path:
    url = get_settings().database_abs
    return Path(url[len("sqlite:///"):])  # database_abs 保证是绝对路径形态


def _backup_once() -> None:
    settings = get_settings()
    db_path = _db_path()
    if not db_path.exists():
        return
    with tempfile.TemporaryDirectory() as tmp:
        # SQLite 在线备份 API，避免直接拷文件读到半截页
        tmp_db = Path(tmp) / "app.db"
        src = sqlite3.connect(str(db_path))
        try:
            dst = sqlite3.connect(str(tmp_db))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        storage.put_file(tmp_db, DB_BACKUP_NAME)
        chroma = Path(settings.chroma_abs)
        if chroma.is_dir():
            zip_path = Path(tmp) / "chroma.zip"
            shutil.make_archive(str(zip_path.with_suffix("")), "zip", str(chroma))
            storage.put_file(zip_path, CHROMA_BACKUP_NAME)
    logger.info("备份完成：app.db%s", " + chroma" if Path(settings.chroma_abs).is_dir() else "")


def restore_if_missing() -> None:
    """启动时：本地库缺失而云端有备份 → 恢复数据库与 Chroma 快照。"""
    settings = get_settings()
    if settings.storage_provider != "s3":
        return
    db_path = _db_path()
    if not db_path.exists() and storage.download_to(DB_BACKUP_NAME, db_path):
        logger.info("已从 TOS 恢复数据库备份")
    chroma = Path(settings.chroma_abs)
    zip_local = chroma.parent / "chroma.zip"
    if not chroma.exists() and storage.download_to(CHROMA_BACKUP_NAME, zip_local):
        shutil.unpack_archive(str(zip_local), str(chroma), "zip")
        zip_local.unlink(missing_ok=True)
        logger.info("已从 TOS 恢复 Chroma 快照")


async def backup_loop() -> None:
    """每 backup_interval_seconds 备份一次（首次立即执行）。"""
    settings = get_settings()
    if settings.storage_provider != "s3":
        return
    while True:
        try:
            await asyncio.to_thread(_backup_once)
        except Exception:
            logger.exception("定时备份失败")
        await asyncio.sleep(settings.backup_interval_seconds)
