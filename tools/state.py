#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
状态管理模块 — 记录已处理文件、断点续做、防并发。
"""

import json
import hashlib
import fcntl
from pathlib import Path
from datetime import datetime
from typing import Optional


class StateManager:
    """管理编译状态：断点续做、增量检测、费用记录。"""

    def __init__(self, state_dir: str = ".state"):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)

        self.checkpoints_file = self.state_dir / "checkpoints.json"
        self.processed_file = self.state_dir / "processed_files.json"
        self.compile_log_file = self.state_dir / "compile_log.json"
        self.errors_dir = self.state_dir / "compile_errors"
        self.errors_dir.mkdir(exist_ok=True)

        # 初始化文件
        for f in [self.checkpoints_file, self.processed_file, self.compile_log_file]:
            if not f.exists():
                f.write_text("{}")

    def _read_json(self, path: Path) -> dict:
        """加锁读取 JSON 文件。"""
        with open(path, "r", encoding="utf-8") as fh:
            fcntl.flock(fh, fcntl.LOCK_SH)
            try:
                content = fh.read().strip()
                return json.loads(content) if content else {}
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def _write_json(self, path: Path, data: dict):
        """加锁写入 JSON 文件。"""
        with open(path, "w", encoding="utf-8") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    # ── 断点管理 ────────────────────────────────────────────────

    def get_checkpoint(self, phase: str) -> Optional[dict]:
        data = self._read_json(self.checkpoints_file)
        return data.get(phase)

    def set_checkpoint(self, phase: str, data: dict):
        all_data = self._read_json(self.checkpoints_file)
        all_data[phase] = {
            **data,
            "_updated_at": datetime.now().isoformat()
        }
        self._write_json(self.checkpoints_file, all_data)

    def clear_checkpoint(self, phase: str):
        all_data = self._read_json(self.checkpoints_file)
        all_data.pop(phase, None)
        self._write_json(self.checkpoints_file, all_data)

    # ── 已处理文件管理 ──────────────────────────────────────────

    def get_processed_files(self) -> dict:
        return self._read_json(self.processed_file)

    def mark_file_processed(self, filepath: str, hash: str, outputs: list):
        data = self._read_json(self.processed_file)
        data[filepath] = {
            "hash": hash,
            "outputs": outputs,
            "processed_at": datetime.now().isoformat()
        }
        self._write_json(self.processed_file, data)

    def is_file_processed(self, filepath: str) -> bool:
        data = self._read_json(self.processed_file)
        if filepath not in data:
            return False
        stored_hash = data[filepath].get("hash", "")
        current_hash = self.file_hash(filepath)
        return stored_hash == current_hash

    def get_unprocessed_files(self, raw_dir: str) -> list:
        raw_path = Path(raw_dir)
        if not raw_path.exists():
            return []
        all_md = list(raw_path.rglob("*.md"))
        unprocessed = []
        for f in sorted(all_md):
            fp = str(f)
            if not self.is_file_processed(fp):
                unprocessed.append(fp)
        return unprocessed

    # ── 文件哈希 ────────────────────────────────────────────────

    def file_hash(self, filepath: str) -> str:
        try:
            h = hashlib.sha256()
            with open(filepath, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    h.update(chunk)
            return h.hexdigest()
        except FileNotFoundError:
            return ""

    # ── 错误记录 ────────────────────────────────────────────────

    def record_error(self, filepath: str, error: str):
        safe_name = Path(filepath).name + ".txt"
        error_file = self.errors_dir / safe_name
        with open(error_file, "w", encoding="utf-8") as f:
            f.write(f"File: {filepath}\n")
            f.write(f"Time: {datetime.now().isoformat()}\n")
            f.write(f"Error:\n{error}\n")

    def get_error_files(self) -> list:
        return [
            f.stem
            for f in self.errors_dir.iterdir()
            if f.suffix == ".txt"
        ]

    # ── 费用日志 ────────────────────────────────────────────────

    def append_compile_log(self, entry: dict):
        data = self._read_json(self.compile_log_file)
        logs = data.get("logs", [])
        logs.append({**entry, "logged_at": datetime.now().isoformat()})
        data["logs"] = logs
        self._write_json(self.compile_log_file, data)

    def get_total_cost(self) -> float:
        data = self._read_json(self.compile_log_file)
        return sum(e.get("cost_usd", 0) for e in data.get("logs", []))
