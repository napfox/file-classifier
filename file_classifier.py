#!/usr/bin/env python3
"""
智能批量文件分类工具 v2.0
===========================
支持按扩展名、文件类型、创建/修改日期、文件大小等多种方式自动分类整理文件。

特性：
  - 多种分类模式：扩展名 / 类型类别 / 日期 / 大小 / 首字母
  - 双模式：交互式问答 + CLI 命令行参数
  - 移动或复制：可保留原文件或移走
  - 保持目录结构：递归子目录时可保持原有层级
  - 名称冲突处理：自动重命名或跳过
  - 撤销支持：记录操作日志，支持一键撤销
  - 进度条：实时显示分类进度
  - 日志记录：自动保存详细操作日志
  - 预览模式：先预览分类结果，确认后再执行
  - 扩展名排除：可排除不需要处理的文件类型
"""

import os
import sys
import shutil
import argparse
import logging
import json
import time
import textwrap
from pathlib import Path
from typing import Optional, List, Tuple, Dict, Any, Set
from collections import defaultdict
from datetime import datetime
from dataclasses import dataclass, field

# ── 可选依赖 ──────────────────────────────────────────────────────────
try:
    from tqdm import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False

# ── 常量 ──────────────────────────────────────────────────────────────
VERSION = "2.0.0"

# 文件类型 → 扩展名映射（用于 category 模式）
CATEGORY_MAP: Dict[str, Set[str]] = {
    "文档":   {'.doc', '.docx', '.pdf', '.txt', '.md', '.xls', '.xlsx', '.ppt', '.pptx',
               '.csv', '.rtf', '.odt', '.wps', '.pages', '.key', '.numbers', '.tex', '.log'},
    "图片":   {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.ico', '.webp', '.tiff',
               '.tif', '.psd', '.ai', '.raw', '.heic', '.heif', '.jfif'},
    "视频":   {'.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v', '.mpg',
               '.mpeg', '.3gp', '.rmvb', '.ts'},
    "音频":   {'.mp3', '.wav', '.flac', '.aac', '.ogg', '.wma', '.m4a', '.ape', '.opus',
               '.mid', '.midi'},
    "压缩包": {'.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz', '.iso', '.cab', '.arj'},
    "代码":   {'.py', '.js', '.ts', '.html', '.htm', '.css', '.scss', '.java', '.cpp', '.c',
               '.h', '.hpp', '.cs', '.go', '.rs', '.swift', '.kt', '.rb', '.php', '.sql',
               '.json', '.xml', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.sh', '.bat',
               '.ps1', '.ipynb'},
    "可执行": {'.exe', '.msi', '.apk', '.dmg', '.pkg', '.deb', '.rpm', '.AppImage',
               '.com', '.scr', '.gadget'},
    "字体":   {'.ttf', '.otf', '.woff', '.woff2', '.eot', '.ttc'},
    "其他":   set(),
}

# ── 日志配置 ──────────────────────────────────────────────────────────

def setup_logging(log_file: Optional[Path] = None, verbose: bool = False) -> logging.Logger:
    """配置日志，同时输出到控制台和文件"""
    logger = logging.getLogger("FileClassifier")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(ch)

    if log_file:
        fh = logging.FileHandler(log_file, encoding='utf-8')
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(fh)

    return logger

log = setup_logging()

# ── 数据结构 ──────────────────────────────────────────────────────────

@dataclass
class FileInfo:
    """文件信息"""
    path: Path
    size: int
    ctime: float   # 创建时间戳
    mtime: float   # 修改时间戳
    extension: str  # 小写扩展名，不含点

@dataclass
class ClassifyTask:
    """单个分类任务"""
    source: Path
    target: Path

@dataclass
class ClassifyResult:
    """分类结果"""
    task: ClassifyTask
    success: bool
    error: str = ""
    action: str = ""  # "moved", "copied", "skipped"

@dataclass
class ClassifyStats:
    """分类统计"""
    total: int = 0
    moved: int = 0
    copied: int = 0
    skipped: int = 0
    failed: int = 0
    created_dirs: int = 0
    failed_tasks: List[ClassifyTask] = field(default_factory=list)
    start_time: float = 0.0
    end_time: float = 0.0

    @property
    def elapsed(self) -> float:
        return self.end_time - self.start_time

# ── 操作日志（用于撤销）───────────────────────────────────────────────

class OperationLog:
    """记录所有文件操作，支持撤销"""

    def __init__(self, log_path: Optional[Path] = None):
        self.entries: List[Dict] = []
        self.log_path = log_path

    def record(self, action: str, source: Path, target: Path, success: bool):
        entry = {
            "action": action,
            "source": str(source),
            "target": str(target),
            "success": success,
            "time": datetime.now().isoformat(),
        }
        self.entries.append(entry)
        if self.log_path:
            self._persist()

    def _persist(self):
        try:
            with open(self.log_path, 'w', encoding='utf-8') as f:
                json.dump(self.entries, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def load(cls, log_path: Path) -> "OperationLog":
        oplog = cls(log_path)
        if log_path.exists():
            with open(log_path, 'r', encoding='utf-8') as f:
                oplog.entries = json.load(f)
        return oplog

    def undo(self) -> Tuple[int, int]:
        """撤销所有操作，返回 (成功数, 失败数)"""
        success, failed = 0, 0
        for entry in reversed(self.entries):
            if not entry["success"]:
                continue
            try:
                source = Path(entry["source"])
                target = Path(entry["target"])
                action = entry["action"]

                if action == "moved":
                    # 撤销移动：把文件移回去
                    if target.exists() and not source.exists():
                        source.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(target), str(source))
                        success += 1
                    else:
                        failed += 1
                elif action == "copied":
                    # 撤销复制：删除目标文件
                    if target.exists():
                        target.unlink()
                        success += 1
                    else:
                        failed += 1
            except Exception:
                failed += 1
        return success, failed

# ── 分类逻辑 ──────────────────────────────────────────────────────────

def get_file_info(file_path: Path) -> FileInfo:
    """获取文件信息"""
    stat = file_path.stat()
    ext = file_path.suffix.lower().lstrip('.')
    return FileInfo(
        path=file_path,
        size=stat.st_size,
        ctime=stat.st_ctime,
        mtime=stat.st_mtime,
        extension=ext,
    )

def get_category(extension: str) -> str:
    """根据扩展名判断文件类别"""
    ext = f".{extension}" if not extension.startswith('.') else extension
    for category, exts in CATEGORY_MAP.items():
        if ext.lower() in exts:
            return category
    return "其他" if not extension else extension.upper() + " 文件"

def get_target_folder(file_info: FileInfo, mode: str, params: Dict[str, Any]) -> str:
    """
    根据分类模式计算目标子文件夹名称。

    Args:
        file_info: 文件信息
        mode: 分类模式 (extension, category, date, size, name)
        params: 分类参数

    Returns:
        目标子文件夹名称（相对于根目录）
    """
    if mode == "extension":
        if not file_info.extension:
            return "无扩展名文件"
        return file_info.extension.upper() + " 文件"

    elif mode == "category":
        ext = f".{file_info.extension}" if file_info.extension else ""
        return get_category(ext)

    elif mode == "date":
        use_mtime = params.get("use_mtime", False)
        date_format = params.get("date_format", "%Y-%m")
        ts = file_info.mtime if use_mtime else file_info.ctime
        return datetime.fromtimestamp(ts).strftime(date_format)

    elif mode == "size":
        size = file_info.size
        size_ranges = params.get("size_ranges", [
            (1024 * 1024,       "01_小于1MB"),
            (10 * 1024 * 1024,  "02_1MB-10MB"),
            (100 * 1024 * 1024, "03_10MB-100MB"),
            (1024 * 1024 * 1024,"04_100MB-1GB"),
            (float("inf"),      "05_大于1GB"),
        ])
        for threshold, folder_name in size_ranges:
            if size < threshold:
                return folder_name
        return "未知大小"

    elif mode == "name":
        first_char = file_info.path.stem[0].upper() if file_info.path.stem else "_"
        if first_char.isalpha():
            return first_char
        elif first_char.isdigit():
            return "0-9"
        else:
            return "特殊字符"

    return "未分类"

def discover_tasks(
    directory: Path,
    mode: str,
    params: Dict[str, Any],
    include_subdirs: bool = False,
    exclude_extensions: Optional[Set[str]] = None,
    flatten: bool = True,
) -> List[ClassifyTask]:
    """
    扫描目录，生成分类任务列表。

    Args:
        directory: 根目录
        mode: 分类模式
        params: 分类参数
        include_subdirs: 是否递归子目录
        exclude_extensions: 排除的扩展名集合
        flatten: 是否平铺到根目录（False 则保持子目录结构）

    Returns:
        分类任务列表
    """
    tasks = []

    if include_subdirs:
        files = directory.rglob("*")
    else:
        files = directory.glob("*")

    for f in sorted(files):
        if not f.is_file():
            continue
        # 跳过隐藏文件
        if f.name.startswith('.'):
            continue

        info = get_file_info(f)

        # 排除指定扩展名
        if exclude_extensions and info.extension in exclude_extensions:
            continue

        # 计算目标子文件夹
        subfolder = get_target_folder(info, mode, params)

        # 构建完整目标路径
        if flatten:
            target = directory / subfolder / f.name
        else:
            # 保持相对目录结构
            try:
                rel = f.relative_to(directory)
                target = directory / subfolder / rel
            except ValueError:
                target = directory / subfolder / f.name

        # 跳过原地不动的文件
        if f == target:
            continue

        # 跳过已在目标文件夹中的文件
        if str(directory / subfolder) in str(f.parent):
            continue

        tasks.append(ClassifyTask(source=f, target=target))

    return tasks

# ── 分类执行器 ────────────────────────────────────────────────────────

class FileClassifier:
    """文件分类执行器"""

    def __init__(
        self,
        move_files: bool = True,
        overwrite: bool = False,
        auto_rename: bool = True,
        show_progress: bool = True,
        dry_run: bool = False,
        op_log: Optional[OperationLog] = None,
    ):
        self.move_files = move_files
        self.overwrite = overwrite
        self.auto_rename = auto_rename
        self.show_progress = show_progress and HAS_TQDM
        self.dry_run = dry_run
        self.op_log = op_log or OperationLog()
        self._created_dirs: Set[Path] = set()
        self.log = logging.getLogger("FileClassifier")

    def execute(self, tasks: List[ClassifyTask]) -> ClassifyStats:
        """执行所有分类任务"""
        stats = ClassifyStats(total=len(tasks), start_time=time.time())

        if not tasks:
            self.log.info("没有需要分类的文件。")
            stats.end_time = time.time()
            return stats

        self._print_header(tasks)

        if self.dry_run:
            self._preview(tasks, stats)
            return stats

        # 执行分类
        task_iter = tqdm(
            tasks, desc="分类进度", unit="个", ncols=80
        ) if self.show_progress else tasks

        for i, task in enumerate(task_iter, 1):
            result = self._process_one(task)
            self._update_stats(result, stats)

            if not self.show_progress:
                icon = {"moved": "📦", "copied": "📋", "skipped": "⏭️", "failed": "❌"}.get(result.action, "  ")
                self.log.info(f"  [{i}/{len(tasks)}] {icon} {task.source.name}")

        # 清理空目录
        self._cleanup_empty_dirs(tasks)

        stats.end_time = time.time()
        self._print_summary(stats)
        return stats

    def _process_one(self, task: ClassifyTask) -> ClassifyResult:
        """处理单个分类任务"""
        # 创建目标目录
        target_dir = task.target.parent
        if target_dir not in self._created_dirs:
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                self._created_dirs.add(target_dir)
            except Exception as e:
                return ClassifyResult(task=task, success=False, error=f"创建目录失败: {e}", action="failed")

        # 处理目标文件已存在的情况
        if task.target.exists():
            if self.overwrite:
                try:
                    task.target.unlink()
                except Exception as e:
                    return ClassifyResult(task=task, success=False, error=str(e), action="skipped")
            elif self.auto_rename:
                task.target = self._make_unique_path(task.target)
            else:
                self.log.warning(f"  ⚠️  跳过（已存在）: {task.target.name}")
                return ClassifyResult(task=task, success=True, error="文件已存在", action="skipped")

        # 执行移动或复制
        try:
            if self.move_files:
                shutil.move(str(task.source), str(task.target))
                action = "moved"
            else:
                shutil.copy2(str(task.source), str(task.target))
                action = "copied"

            self.op_log.record(action, task.source, task.target, True)
            return ClassifyResult(task=task, success=True, action=action)
        except Exception as e:
            self.op_log.record("moved" if self.move_files else "copied", task.source, task.target, False)
            return ClassifyResult(task=task, success=False, error=str(e), action="failed")

    @staticmethod
    def _make_unique_path(path: Path) -> Path:
        """为已存在的文件生成不重名的路径（添加序号）"""
        stem = path.stem
        ext = path.suffix
        counter = 1
        while path.exists():
            path = path.with_name(f"{stem}_{counter}{ext}")
            counter += 1
        return path

    def _cleanup_empty_dirs(self, tasks: List[ClassifyTask]):
        """移动模式：清理源目录中的空文件夹"""
        if not self.move_files:
            return
        source_dirs = {task.source.parent for task in tasks}
        for d in sorted(source_dirs, key=lambda x: len(str(x)), reverse=True):
            try:
                if d.exists() and not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass

    def _update_stats(self, result: ClassifyResult, stats: ClassifyStats):
        if result.action == "moved":
            stats.moved += 1
        elif result.action == "copied":
            stats.copied += 1
        elif result.action == "skipped":
            stats.skipped += 1
        else:
            stats.failed += 1
            stats.failed_tasks.append(result.task)

    def _preview(self, tasks: List[ClassifyTask], stats: ClassifyStats):
        """预览模式"""
        # 统计各目标文件夹
        folder_counts: Dict[str, int] = defaultdict(int)
        for task in tasks:
            folder_name = task.target.parent.name
            folder_counts[folder_name] += 1

        self.log.info("\n📁 分类预览 — 将创建以下文件夹：")
        self.log.info("-" * 50)
        for folder, count in sorted(folder_counts.items()):
            self.log.info(f"  {folder:30} {count} 个文件")
        self.log.info("-" * 50)
        self.log.info(f"共 {len(tasks)} 个文件将被{'移动' if self.move_files else '复制'}到 {len(folder_counts)} 个文件夹")
        stats.end_time = time.time()

    def _print_header(self, tasks: List[ClassifyTask]):
        total_size = sum(t.source.stat().st_size for t in tasks if t.source.exists())
        size_mb = total_size / (1024 * 1024)
        folder_count = len({t.target.parent for t in tasks})
        self.log.info(f"\n{'=' * 60}")
        self.log.info(f"  文件总数: {len(tasks)}")
        self.log.info(f"  总大小:   {size_mb:.1f} MB")
        self.log.info(f"  目标文件夹数: {folder_count}")
        self.log.info(f"  操作方式: {'📦 移动' if self.move_files else '📋 复制'}")
        self.log.info(f"{'=' * 60}")

    def _print_summary(self, stats: ClassifyStats):
        self.log.info("")
        self.log.info(f"{'=' * 60}")
        self.log.info("  分类完成！")
        if stats.moved > 0:
            self.log.info(f"  📦 已移动: {stats.moved} 个")
        if stats.copied > 0:
            self.log.info(f"  📋 已复制: {stats.copied} 个")
        if stats.skipped > 0:
            self.log.info(f"  ⏭️  已跳过: {stats.skipped} 个")
        if stats.failed > 0:
            self.log.info(f"  ❌ 失败:   {stats.failed} 个")
        self.log.info(f"  📁 创建文件夹: {self._created_dirs.__len__()} 个")
        self.log.info(f"  ⏱️  耗时: {stats.elapsed:.1f} 秒")
        self.log.info(f"{'=' * 60}")

        if stats.failed_tasks:
            self.log.info("\n失败文件列表：")
            for t in stats.failed_tasks:
                self.log.info(f"  ❌ {t.source}")

# ── 交互式模式 ────────────────────────────────────────────────────────

def interactive_mode():
    """交互式问答模式"""
    print("=" * 60)
    print(f"  智能批量文件分类工具 v{VERSION}")
    print("  按扩展名 | 类型类别 | 日期 | 大小 | 首字母")
    print("=" * 60)

    # ── 选择分类模式 ──
    mode_options = [
        ("1", "extension", "按文件扩展名分类", "如: PDF 文件, JPG 文件"),
        ("2", "category",   "按文件类型分类",   "如: 文档, 图片, 视频, 音频, 代码"),
        ("3", "date",       "按文件日期分类",   "如: 2026-05, 2026-05-15"),
        ("4", "size",       "按文件大小分类",   "如: 小于1MB, 1MB-10MB"),
        ("5", "name",       "按文件名首字母分类", "如: A, B, C, 0-9"),
    ]

    print("\n请选择分类模式：")
    for key, _, title, desc in mode_options:
        print(f"  [{key}] {title} — {desc}")

    while True:
        choice = input("\n请输入 (1/2/3/4/5): ").strip()
        mode_map = {opt[0]: opt[1] for opt in mode_options}
        if choice in mode_map:
            mode = mode_map[choice]
            break
        print("  输入无效，请输入 1-5")

    # ── 日期模式参数 ──
    params: Dict[str, Any] = {}
    if mode == "date":
        print("\n日期分类依据：")
        print("  [1] 按创建日期（默认）")
        print("  [2] 按修改日期")
        date_base = input("请输入 (1/2): ").strip()
        params["use_mtime"] = date_base == "2"

        print("\n日期格式：")
        print("  [1] 按年 (如 2026)")
        print("  [2] 按年月 (如 2026-05)（默认）")
        print("  [3] 按年月日 (如 2026-05-15)")
        df_choice = input("请输入 (1/2/3): ").strip()
        df_map = {"1": "%Y", "2": "%Y-%m", "3": "%Y-%m-%d"}
        params["date_format"] = df_map.get(df_choice, "%Y-%m")

    # ── 目标目录 ──
    default_dir = os.getcwd()
    dir_input = input(f"\n目标文件夹路径（回车 = 当前目录 {default_dir}）: ").strip()
    directory = Path(dir_input) if dir_input else Path(default_dir)
    if not directory.is_dir():
        print(f"❌ 目录不存在: {directory}")
        sys.exit(1)

    # ── 子目录 ──
    sub_choice = input("\n是否包含子目录中的文件？(y/n，默认 n): ").strip().lower()
    include_subdirs = sub_choice == "y"

    # ── 保持目录结构 ──
    flatten = True
    if include_subdirs:
        flat_choice = input("是否保持原有目录结构？(y/n，默认 n — 即所有文件平铺): ").strip().lower()
        flatten = flat_choice != "y"

    # ── 排除扩展名 ──
    exclude_input = input("\n排除的文件类型（逗号分隔，如 exe,bat,dll，回车不排除）: ").strip()
    exclude_extensions: Optional[Set[str]] = None
    if exclude_input:
        exclude_extensions = {ext.strip().lower() for ext in exclude_input.split(',')}

    # ── 操作方式 ──
    print("\n操作方式：")
    print("  [1] 移动文件（原文件将被移走）")
    print("  [2] 复制文件（原文件保留）")
    op_choice = input("请输入 (1/2，默认 1): ").strip()
    move_files = op_choice != "2"

    # ── 冲突处理 ──
    print("\n目标文件已存在时的处理：")
    print("  [1] 自动重命名（添加序号，如 file_1.pdf）")
    print("  [2] 跳过（默认）")
    print("  [3] 覆盖")
    conflict_choice = input("请输入 (1/2/3): ").strip()
    overwrite = conflict_choice == "3"
    auto_rename = conflict_choice == "1"

    # ── 显示配置 ──
    mode_names = {"extension": "按扩展名", "category": "按文件类型", "date": "按日期", "size": "按大小", "name": "按首字母"}
    print("\n" + "=" * 60)
    print("当前配置：")
    print(f"  分类模式: {mode_names[mode]}")
    print(f"  目标目录: {directory.resolve()}")
    print(f"  包含子目录: {'是' if include_subdirs else '否'}")
    if include_subdirs:
        print(f"  保持目录结构: {'是' if not flatten else '否（平铺）'}")
    if exclude_extensions:
        print(f"  排除类型: {', '.join(sorted(exclude_extensions))}")
    print(f"  操作方式: {'移动' if move_files else '复制'}")
    print(f"  冲突处理: {'自动重命名' if auto_rename else '覆盖' if overwrite else '跳过'}")
    print("=" * 60)

    # ── 生成任务 ──
    tasks = discover_tasks(
        directory=directory,
        mode=mode,
        params=params,
        include_subdirs=include_subdirs,
        exclude_extensions=exclude_extensions,
        flatten=flatten,
    )

    if not tasks:
        print("\n✅ 没有需要分类的文件。")
        return

    # ── 预览 ──
    folder_counts: Dict[str, int] = defaultdict(int)
    for t in tasks:
        folder_counts[t.target.parent.name] += 1
    print(f"\n📁 预览：{len(tasks)} 个文件 → {len(folder_counts)} 个文件夹")
    print("-" * 50)
    for folder, count in sorted(folder_counts.items()):
        print(f"  {folder:30} {count} 个")
    print("-" * 50)
    if len(tasks) <= 15:
        for t in tasks:
            print(f"  {t.source.name:40} → {t.target.parent.name}/")
    print()

    # ── 确认执行 ──
    confirm = input("确认执行分类？(y/n): ").strip().lower()
    if confirm != "y":
        print("已取消。")
        return

    # ── 执行 ──
    log_file = directory / f"classify_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    global log
    log = setup_logging(log_file=Path(str(directory) + f"/classify_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"))

    op_log = OperationLog(log_file)
    classifier = FileClassifier(
        move_files=move_files,
        overwrite=overwrite,
        auto_rename=auto_rename,
        show_progress=True,
        op_log=op_log,
    )
    stats = classifier.execute(tasks)

    if stats.failed == 0 and stats.total > 0:
        print(f"\n🎉 全部分类完成！")
        undo_choice = input("要撤销本次操作吗？(y/n，默认 n): ").strip().lower()
        if undo_choice == "y":
            ok, bad = op_log.undo()
            print(f"已撤销: {ok} 个成功, {bad} 个失败")
    elif stats.failed > 0:
        print(f"\n⚠️  部分文件失败，可查看日志。撤销文件: {log_file}")

# ── CLI 模式 ──────────────────────────────────────────────────────────

def cli_mode():
    """命令行参数模式"""
    parser = argparse.ArgumentParser(
        description=f"智能批量文件分类工具 v{VERSION}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
        示例:
          %(prog)s                                              # 交互式模式
          %(prog)s -i ./downloads -m extension                  # 按扩展名分类
          %(prog)s -i ./downloads -m category                   # 按文件类型分类
          %(prog)s -i ./documents -m date --date-format year    # 按年份分类
          %(prog)s -i ./files -m size -r                        # 按大小分类+递归子目录
          %(prog)s -i ./files -m name                           # 按首字母分类
          %(prog)s -i ./files -m category --copy                # 复制模式（不移动）
          %(prog)s -i ./files -m extension --dry-run            # 预览模式
          %(prog)s -i ./files -m category --exclude exe,msi     # 排除指定类型
          %(prog)s --undo classify_log.json                     # 撤销操作
        """),
    )
    parser.add_argument("-i", "--input", type=str, help="目标文件夹路径")
    parser.add_argument("-m", "--mode", choices=["extension", "category", "date", "size", "name"],
                        help="分类模式")
    parser.add_argument("-r", "--recursive", action="store_true", help="递归处理子目录")
    parser.add_argument("--keep-structure", action="store_true", help="保持原有目录结构（需配合 -r）")
    parser.add_argument("--copy", action="store_true", help="复制文件（默认移动）")
    parser.add_argument("--overwrite", action="store_true", help="覆盖已存在的文件")
    parser.add_argument("--no-rename", action="store_true", help="冲突时跳过而非自动重命名")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不实际执行")
    parser.add_argument("--exclude", type=str, help="排除的文件扩展名，逗号分隔（如 exe,bat）")
    parser.add_argument("--date-format", choices=["year", "month", "day"], default="month",
                        help="日期分类格式（默认 month）")
    parser.add_argument("--date-type", choices=["create", "modify"], default="create",
                        help="日期依据（默认 create）")
    parser.add_argument("--undo", type=str, help="撤销指定的操作日志文件")
    parser.add_argument("--log", type=str, help="操作日志文件路径")
    parser.add_argument("--no-progress", action="store_true", help="不显示进度条")
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s v{VERSION}")
    parser.add_argument("-q", "--quiet", action="store_true", help="静默模式")

    args = parser.parse_args()

    # ── 撤销模式 ──
    if args.undo:
        log_path = Path(args.undo)
        if not log_path.exists():
            print(f"❌ 日志文件不存在: {log_path}")
            sys.exit(1)
        op_log = OperationLog.load(log_path)
        if not op_log.entries:
            print("日志为空，无需撤销。")
            sys.exit(0)
        print(f"即将撤销 {len(op_log.entries)} 条操作记录...")
        confirm = input("确认？(y/n): ").strip().lower()
        if confirm == "y":
            ok, bad = op_log.undo()
            print(f"撤销完成: {ok} 个成功, {bad} 个失败")
        else:
            print("已取消。")
        sys.exit(0)

    # 无参数 → 交互模式
    if args.input is None:
        interactive_mode()
        return

    # ── 配置日志 ──
    global log
    log_file = Path(args.log) if args.log else None
    log = setup_logging(log_file=log_file, verbose=not args.quiet)

    # ── 检查路径 ──
    directory = Path(args.input).resolve()
    if not directory.is_dir():
        log.error(f"❌ 目录不存在: {directory}")
        sys.exit(1)

    # ── 解析模式 ──
    mode = args.mode or "extension"

    # ── 解析参数 ──
    params: Dict[str, Any] = {}
    if mode == "date":
        df_map = {"year": "%Y", "month": "%Y-%m", "day": "%Y-%m-%d"}
        params["date_format"] = df_map[args.date_format]
        params["use_mtime"] = args.date_type == "modify"

    # ── 排除扩展名 ──
    exclude_extensions: Optional[Set[str]] = None
    if args.exclude:
        exclude_extensions = {ext.strip().lower() for ext in args.exclude.split(',')}

    # ── 生成任务 ──
    tasks = discover_tasks(
        directory=directory,
        mode=mode,
        params=params,
        include_subdirs=args.recursive,
        exclude_extensions=exclude_extensions,
        flatten=not args.keep_structure,
    )

    if not tasks:
        log.info("✅ 没有需要分类的文件。")
        sys.exit(0)

    # ── 执行 ──
    op_log = OperationLog(
        log_path=directory / f"classify_undo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    classifier = FileClassifier(
        move_files=not args.copy,
        overwrite=args.overwrite,
        auto_rename=not args.no_rename,
        show_progress=not args.no_progress,
        dry_run=args.dry_run,
        op_log=op_log,
    )
    stats = classifier.execute(tasks)
    sys.exit(0 if stats.failed == 0 else 1)

# ── 入口 ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    try:
        cli_mode()
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断操作。")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ 发生未预期的错误: {e}")
        sys.exit(1)
