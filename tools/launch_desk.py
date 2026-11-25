#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Unified launcher used by 启动学习台.bat.

The .bat itself is deliberately pure ASCII: Chinese batch text is misread by
cmd.exe when the file is UTF-8 while the console code page is GBK.  All Chinese
messages, dependency checks, first-time build and server start live here.

Usage:
    python -X utf8 tools/launch_desk.py [server.py args]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

DATA_VERSION = 'figure-fix-20261125c'
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))


def log(msg: str = "") -> None:
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(msg.encode("utf-8", "replace").decode("utf-8", "replace"), flush=True)


def fail(msg: str) -> int:
    log("")
    log("[错误] " + msg)
    return 1


def ensure_pymupdf() -> bool:
    """Import once; only install when it is actually missing."""
    try:
        import pymupdf  # noqa: F401
        return True
    except Exception:
        pass

    log("首次运行：正在安装 PDF 解析依赖 pymupdf ...")
    req = ROOT / "requirements.txt"
    cmd = [sys.executable, "-m", "pip", "install"]
    if req.is_file():
        cmd += ["-r", str(req)]
    else:
        # 旧版工具目录没有 requirements.txt，只装当前唯一必需依赖
        cmd += ["pymupdf"]
    try:
        rc = subprocess.call(cmd, cwd=str(ROOT), env=child_env())
    except Exception as exc:
        fail("安装依赖失败：" + str(exc))
        return False
    if rc != 0:
        fail("pip 安装失败，请检查网络或 Python 环境。")
        return False
    try:
        import pymupdf  # noqa: F401
        return True
    except Exception as exc:
        fail("pymupdf 安装后仍无法导入：" + str(exc))
        return False


def file_ok(path: Path, min_size: int = 200) -> bool:
    try:
        return path.is_file() and path.stat().st_size >= min_size
    except OSError:
        return False


def single_book_ready() -> bool:
    """Quickly validate data/book.json without doing heavy work."""
    p = ROOT / "data" / "book.json"
    if not file_ok(p, 500):
        return False
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        if not data.get("parts"):
            return False
        marker = ROOT / "data" / "_build_version.txt"
        expected = marker.read_text(encoding="utf-8").strip() if marker.is_file() else ""
        if expected == DATA_VERSION:
            return True
        # 数据由旧版提取器生成：只有还能重新构建时才强制更新一次。
        if (ROOT / "book.pdf").is_file() or (ROOT / "config.json").is_file():
            return False
        return True
    except Exception:
        return False


def is_generic() -> bool:
    return (ROOT / "tools" / "add_book.py").is_file()


def generic_books_ready() -> bool:
    return file_ok(ROOT / "data" / "books.json", 50)


def child_env():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def build_single_book() -> int:
    log("")
    log("=" * 62)
    log("  首次运行：正在从 PDF 构建教材数据")
    log("  这一步会逐页提取正文、图表、公式和习题，通常需要 1-3 分钟；")
    log("  构建过程中会显示章节进度，请不要关闭窗口。")
    log("=" * 62)
    t0 = time.time()
    try:
        rc = subprocess.call(
            [sys.executable, "-X", "utf8", str(ROOT / "tools" / "build_book.py")],
            cwd=str(ROOT), env=child_env()
        )
    except KeyboardInterrupt:
        log("")
        log("已取消构建。")
        return 1
    except Exception as exc:
        return fail("构建脚本启动失败：" + str(exc))
    if rc != 0:
        return fail("教材数据构建失败，请查看上面的报错。")
    if not single_book_ready():
        return fail("构建结束后仍未找到有效的 data/book.json，请检查写入权限或构建日志。")
    log("")
    log("教材数据构建完成，用时 %.1f 秒。" % (time.time() - t0))
    log("以后启动会直接复用这份数据，不会再重复构建。")
    return 0


def print_generic_help() -> None:
    log("")
    log("=" * 62)
    log("  还没有教材数据（data/books.json）。")
    log("  请先按 README 添加一本教材，例如：")
    log('    python tools/add_book.py --pdf "D:\\path\\book.pdf" --id mybook --title "书名" --subject "学科" --language zh')
    log("    python tools/build_book.py --book mybook")
    log("=" * 62)


def main() -> int:
    args = sys.argv[1:]
    log("=" * 62)
    log("  学习台启动器")
    log("  项目目录: " + str(ROOT))
    log("=" * 62)

    if not ensure_pymupdf():
        return 1

    if is_generic():
        # Multi-book project: never auto-build, because a new book needs
        # user-provided PDF/title/profile first.
        if not generic_books_ready():
            print_generic_help()
            return 1
    else:
        # Single-book share project: build once, then reuse data/book.json.
        if not single_book_ready():
            if not (ROOT / "book.pdf").is_file() and not (ROOT / "config.json").is_file():
                log("")
                log("=" * 62)
                log("  没有找到教材 PDF。")
                log("  本项目不附带教材，请使用你自己合法获得的 PDF：")
                log("    1) 把 PDF 放到项目目录并命名为 book.pdf")
                log("    2) 或复制 config.example.json 为 config.json，把 pdf 改成你的路径")
                log("  准备好后重新双击本文件。")
                log("=" * 62)
                return 1
            rc = build_single_book()
            if rc:
                return rc

    log("")
    log("正在启动本地服务 ...")
    try:
        import server  # noqa: F401  (server.py reads sys.argv in main())
        sys.argv = ["server.py"] + args
        server.main()
    except KeyboardInterrupt:
        log("")
        log("已停止。")
    except Exception:
        import traceback
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
