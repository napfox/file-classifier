# 📁 智能批量文件分类工具

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)]()

一个智能的文件自动分类整理工具，支持按扩展名、文件类型、日期、大小、首字母等多种方式一键分类。

---

## ✨ 特性

| 特性 | 说明 |
|------|------|
| 🗂️ **5 种分类模式** | 扩展名 / 文件类型类别 / 日期 / 大小 / 首字母 |
| 🎯 **智能类型识别** | 自动识别文档、图片、视频、音频、代码、压缩包等 9 大类 |
| 👀 **预览模式** | 先预览分类结果，确认无误后再执行 |
| 🔄 **移动 / 复制** | 可移动（清理）或复制（保留原文件） |
| 📂 **子目录递归** | 一键处理所有子文件夹 |
| 🏗️ **保持目录结构** | 可保留原有目录层级 |
| ↩️ **一键撤销** | 操作日志完整记录，支持一键撤销 |
| 📊 **进度条** | tqdm 进度条，实时显示分类进度 |
| ⚡ **名称冲突处理** | 自动重命名 / 跳过 / 覆盖，三种策略 |
| 🚫 **排除规则** | 可排除指定扩展名，跳过不需要的文件 |
| 💻 **CLI + 交互** | 命令行参数 + 交互式问答双模式 |
| 📝 **操作日志** | JSON 格式记录每次操作，可追溯可撤销 |
| 🌍 **跨平台** | Windows / macOS / Linux 通用 |

---

## 🎯 五种分类模式

| 模式 | 说明 | 示例 |
|------|------|------|
| **extension** | 按文件扩展名分类 | `PDF 文件/` `JPG 文件/` `PY 文件/` |
| **category** | 按文件类型智能归类 | `文档/` `图片/` `视频/` `音频/` `代码/` `压缩包/` |
| **date** | 按创建/修改日期分类 | `2026-05/` `2026/` `2026-05-15/` |
| **size** | 按文件大小分档 | `01_小于1MB/` `02_1MB-10MB/` `03_10MB-100MB/` |
| **name** | 按文件名首字母分类 | `A/` `B/` `C/` `0-9/` `特殊字符/` |

### 类型识别（category 模式）

| 类别 | 包含的扩展名 |
|------|-------------|
| 📄 文档 | doc, docx, pdf, txt, md, xls, xlsx, ppt, pptx, csv, rtf, odt, wps |
| 🖼️ 图片 | jpg, png, gif, bmp, svg, ico, webp, psd, heic, tiff, raw, jfif |
| 🎬 视频 | mp4, avi, mkv, mov, wmv, flv, webm, m4v, mpg, rmvb, 3gp |
| 🎵 音频 | mp3, wav, flac, aac, ogg, wma, m4a, ape, opus, mid |
| 📦 压缩包 | zip, rar, 7z, tar, gz, bz2, iso, cab |
| 💻 代码 | py, js, ts, html, css, java, cpp, go, rs, swift, php, sql, json, yaml, sh |
| ⚙️ 可执行 | exe, msi, apk, dmg, deb, rpm |
| 🔤 字体 | ttf, otf, woff, woff2 |
| 📦 其他 | 以上都不匹配的文件 |

---

## 🔧 环境要求

- **Python 3.8** 及以上版本
- 无额外强制依赖（tqdm 可选，不装也能跑）

---

## 📦 安装

```bash
# 1. 克隆仓库
git clone https://github.com/napfox/file-classifier.git
cd file-classifier

# 2. 安装可选依赖（进度条）
pip install -r requirements.txt
```

---

## 🚀 使用方式

### 方式一：交互式模式（新手推荐）

```bash
python file_classifier.py
```

程序会引导你：选择分类模式 → 指定目录 → 配置选项 → 预览 → 确认执行

### 方式二：命令行模式

```bash
# 按扩展名分类
python file_classifier.py -i ./downloads -m extension

# 按文件类型智能分类（文档/图片/视频/代码...）
python file_classifier.py -i ./downloads -m category

# 按创建日期分类（年月）
python file_classifier.py -i ./documents -m date

# 按年份分类
python file_classifier.py -i ./documents -m date --date-format year

# 按文件大小分类
python file_classifier.py -i ./files -m size

# 按首字母分类
python file_classifier.py -i ./files -m name

# 递归子目录
python file_classifier.py -i ./messy-folder -m category -r

# 复制模式（不移动原文件）
python file_classifier.py -i ./files -m extension --copy

# 先预览，不执行
python file_classifier.py -i ./files -m category --dry-run

# 排除某些文件类型
python file_classifier.py -i ./files -m category --exclude exe,msi,dll

# 撤销上一次操作
python file_classifier.py --undo classify_undo_20260530_230000.json
```

---

## 📖 完整参数

```
usage: file_classifier.py [-h] [-i INPUT] [-m MODE] [-r]
                          [--keep-structure] [--copy] [--overwrite]
                          [--no-rename] [--dry-run] [--exclude EXCLUDE]
                          [--date-format {year,month,day}]
                          [--date-type {create,modify}] [--undo UNDO]
                          [--log LOG] [--no-progress] [-v] [-q]

选项:
  -i, --input PATH       目标文件夹路径（不指定则进入交互模式）
  -m, --mode MODE        分类模式: extension / category / date / size / name
  -r, --recursive        递归处理子目录
  --keep-structure       保持原有目录结构（配合 -r 使用）
  --copy                 复制文件而非移动（默认移动）
  --overwrite            覆盖已存在的文件
  --no-rename            冲突时跳过（默认自动重命名）
  --dry-run              仅预览，不执行
  --exclude EXT          排除的扩展名，逗号分隔（如 exe,bat,dll）
  --date-format FMT      日期格式: year / month / day（默认 month）
  --date-type TYPE       日期依据: create / modify（默认 create）
  --undo FILE            撤销指定的操作日志
  --log FILE             指定操作日志路径
  --no-progress          不显示进度条
  -v, --version          显示版本号
  -q, --quiet            静默模式
  -h, --help             显示帮助信息
```

---

## 🔍 使用示例

### 场景 1：整理混乱的下载文件夹

```bash
# 按文件类型一键分类：文档归文档，图片归图片，视频归视频
python file_classifier.py -i ~/Downloads -m category -r

# 执行后 ~/Downloads 变成：
#   Downloads/
#   ├── 文档/    ← 所有 .pdf .docx .xlsx .txt ...
#   ├── 图片/    ← 所有 .jpg .png .gif ...
#   ├── 视频/    ← 所有 .mp4 .avi .mkv ...
#   ├── 压缩包/  ← 所有 .zip .rar .7z ...
#   └── 代码/    ← 所有 .py .js .html ...
```

### 场景 2：按年份归档文档

```bash
python file_classifier.py -i ~/Documents -m date --date-format year -r
# → 2024/  2025/  2026/
```

### 场景 3：清理大文件

```bash
# 先预览，看哪些文件最大
python file_classifier.py -i ~/Videos -m size --dry-run

# 确认后执行，自动分档
python file_classifier.py -i ~/Videos -m size
# → 01_小于1MB/  02_1MB-10MB/  03_10MB-100MB/  04_100MB-1GB/  05_大于1GB/
```

### 场景 4：安全尝试（复制 + 预览）

```bash
# 复制模式：不破坏原文件，放心尝试
python file_classifier.py -i ./test-folder -m category --copy --dry-run

# 预览满意后，去掉 --dry-run 真正执行（仍然只是复制）
python file_classifier.py -i ./test-folder -m category --copy
```

### 场景 5：撤销误操作

```bash
# 操作后不满意？撤销即可（仅限移动/复制操作）
python file_classifier.py --undo classify_undo_20260530_230000.json
```

---

## ❓ 常见问题

<details>
<summary><b>Q: 分类后文件找不到了？</b></summary>

文件按分类规则移到了对应的子文件夹中。用 `--dry-run` 可以先预览目标位置。如果后悔了，用 `--undo` 配合操作日志文件撤销。
</details>

<details>
<summary><b>Q: 移动和复制有什么区别？</b></summary>

- **移动**（默认）：文件从原位置移到分类文件夹，原文件消失 → 适合整理清理
- **复制**：文件复制到分类文件夹，原文件保留 → 适合备份、安全尝试
</details>

<details>
<summary><b>Q: 递归子目录时文件会怎样？</b></summary>

默认行为是**平铺**：所有子目录中的文件都会被提取到分类文件夹中。如果想保持原有的目录层级，加上 `--keep-structure`。
</details>

<details>
<summary><b>Q: 分类后有些文件夹变空了？</b></summary>

移动模式下，如果某个源文件夹中的所有文件都被移走，该空文件夹会被自动清理。复制模式不会清理。
</details>

<details>
<summary><b>Q: 如何自定义文件类型映射？</b></summary>

编辑 `file_classifier.py` 顶部的 `CATEGORY_MAP` 字典即可。例如把 `.md` 从"文档"移到"代码"，或添加新的扩展名。
</details>

---

## 📁 项目结构

```
file-classifier/
├── file_classifier.py    # 主程序
├── README.md             # 说明文档
├── requirements.txt      # Python 依赖（可选）
└── .gitignore            # Git 忽略规则
```

---

## 🤝 贡献

欢迎提 Issue 和 Pull Request！

---

## 📄 许可证

[MIT License](LICENSE) — 自由使用、修改、分发。

---

## ⭐ Star

如果这个工具帮到了你，请给个 Star ⭐ 支持一下！
