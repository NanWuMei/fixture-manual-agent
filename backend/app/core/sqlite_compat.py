"""Chroma 需要 sqlite3 >= 3.35；veFaaS 内置运行时过旧时，用 pysqlite3-binary 顶替标准库 sqlite3。

必须在 import chromadb / sqlalchemy 之前导入本模块（main.py 首行即引入）。
本地开发环境装不了 pysqlite3-binary（仅 Linux  wheel）时自动跳过。
"""
import sys

try:
    import pysqlite3 as _sqlite3

    sys.modules["sqlite3"] = _sqlite3
except ImportError:
    pass
