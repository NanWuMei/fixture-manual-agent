"""文件与备份的对象存储抽象：local=本地磁盘；s3=火山 TOS（S3 兼容，boto3）。

约定：所有上传/导出产物本地先落盘（/tmp 或 data/），再 put 到对象存储；
读取时 ensure_local() 保证本地有副本（缺失则从云端拉回），解析/导出逻辑不用改。
"""
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import logger


def _s3_client():
    import boto3
    from botocore.config import Config

    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


def _key(name: str) -> str:
    return f"{get_settings().s3_prefix}/{name}"


def put_file(local_path: str | Path, name: str) -> None:
    """把本地文件上传到对象存储（provider=local 时为 no-op）。"""
    settings = get_settings()
    if settings.storage_provider != "s3":
        return
    try:
        _s3_client().upload_file(str(local_path), settings.s3_bucket, _key(name))
        logger.info("已上传对象存储：%s", name)
    except Exception:
        logger.exception("上传对象存储失败：%s", name)


def ensure_local(name: str, local_path: str | Path) -> Path:
    """确保本地存在该文件；缺失且云端有时自动恢复。返回本地路径。"""
    local = Path(local_path)
    if local.exists():
        return local
    settings = get_settings()
    local.parent.mkdir(parents=True, exist_ok=True)
    if settings.storage_provider == "s3":
        try:
            _s3_client().download_file(settings.s3_bucket, _key(name), str(local))
            logger.info("已从对象存储恢复：%s", name)
            return local
        except Exception:
            logger.exception("从对象存储恢复失败：%s", name)
    raise FileNotFoundError(f"文件不存在：{local}")


def download_to(name: str, dest: str | Path) -> bool:
    """显式从云端下载到指定位置；local provider 或无对象时返回 False。"""
    settings = get_settings()
    if settings.storage_provider != "s3":
        return False
    try:
        _s3_client().download_file(settings.s3_bucket, _key(name), str(dest))
        return True
    except Exception:
        return False


def exists_remote(name: str) -> bool:
    settings = get_settings()
    if settings.storage_provider != "s3" or not settings.s3_bucket:
        return False
    try:
        _s3_client().head_object(Bucket=settings.s3_bucket, Key=_key(name))
        return True
    except Exception:
        return False
