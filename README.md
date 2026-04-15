# fgo-rag

基于 [Mooncell（FGO 中文 Wiki）](https://fgo.wiki) 公开 **MediaWiki API** 抓取从者相关文本，整理为 JSON 数据集，供后续向量检索与问答（RAG）使用。

数据来源：`https://fgo.wiki/api.php`（不直接爬取普通网页 HTML 作为正文来源）。

---

## 项目结构

```
fgo-rag/
├── crawler/
│   ├── character_list.py   # 从者列表（分类成员 API）
│   └── crawl_character.py  # 单名从者：资料、语音、牵绊礼装等
├── data/
│   ├── raw/                # 原始抓取结果（如 fgo.json）
│   └── processed/          # 可选：清洗/切块后的中间数据
├── rag/
│   ├── build_vector_db.py  # 构建向量库（占位，待实现）
│   └── chat.py             # 对话入口（占位，待实现）
├── utils/
│   └── cleaner.py          # 文本清洗（解锁条件、日语段落截断等）
├── build_dataset.py        # 一键拉取全部分类从者并写入 data/raw/
├── merge_one_character.py  # 单独补抓一名从者并合并进 fgo.json
├── prompts.txt             # 提示词等（可选）
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 功能说明

### 1. 从者列表 — `crawler/character_list.py`

- 调用 `action=query` + `list=categorymembers`，分类：`分类:从者`
- 分页拉取主命名空间（`cmnamespace=0`）条目标题，得到全部从者页面名列表

### 2. 单从者抓取 — `crawler/crawl_character.py`

通过 API 拉取页面 **wikitext** 或 **parse 后的 HTML**，解析 Mooncell 常用模板（如 Tab、语音表、牵绊礼装表），输出为多条记录，每条包含：

| 字段 | 说明 |
|------|------|
| `character` | 从者名；若页面标记「真名解放」且存在 `中文名`，会替换为中文真名 |
| `type` | 数据类型（见下表） |
| `text` | 正文文本 |

**`type` 取值概览：**

| type | 含义 |
|------|------|
| `profile` | 信息表中「个人资料」整块 |
| `profile_1` … `profile_6` | Tab「个人资料 1～6」 |
| `detail` | 「角色详情」Tab 或对应章节 |
| `voice_summon_strengthen` | 语音页中「召唤与强化」相关中文台词（wikitext 解析） |
| `voice_room` | 语音页中「个人空间」相关中文台词 |
| `bond_ce_explain` | 牵绊礼装表格内「解说」正文（可选带 `source` 礼装标题） |

语音台词优先从 **`xxx/语音` 页 wikitext** 解析，避免页面播放器占位文案混入。

### 3. 文本清洗 — `utils/cleaner.py`

- **`drop_unlock_prefix`**：去掉以「解锁条件：…后开放」开头的前置说明（常见于个人资料分段）。
- **`strip_japanese`**：按规则去掉日语段落——从**第一个假名之前的那次换行**起删除其后全部内容；若首行内才出现假名，则只保留该行假名之前的部分。

### 4. 构建数据集 — `build_dataset.py`

- 调用 `get_character_list()` 得到全部从者
- 对每个从者调用 `crawl_character(name)`，合并为列表
- 使用 `tqdm` 显示进度（成功数、失败数、当前从者）
- 结果写入 **`data/raw/fgo.json`**（UTF-8，`ensure_ascii=False`）

### 5. RAG 模块 — `rag/`

- 当前为占位文件，用于后续：**向量化（如 FAISS + sentence-transformers）**、**LangChain 检索与对话**，依赖见 `requirements.txt`。

---

## 环境准备

```bash
cd fgo-rag
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

主要依赖：`requests`、`beautifulsoup4`、`lxml`、`tqdm`，以及 RAG 相关：`langchain`、`langchain-community`、`faiss-cpu`、`sentence-transformers`。

---

## 运行抓取

在项目根目录执行（需能访问 `fgo.wiki`）：

```bash
python build_dataset.py
```

输出：`data/raw/fgo.json`。

如需先小规模测试，可临时修改 `build_dataset.py` 中的循环，例如只处理 `chars[:10]`。

---

## Git 版本管理

仓库根目录已提供 `.gitignore`（忽略 `.venv/`、`__pycache__/` 等）。若 `data/raw/fgo.json` 体积过大，可在 `.gitignore` 中取消对应注释或改用 [Git LFS](https://git-lfs.com)。

首次初始化并提交示例：

```bash
git init
git add .
git commit -m "Initial commit: FGO wiki crawler and dataset pipeline"
git branch -M main
# 关联远程后：git remote add origin <你的仓库 URL>
# git push -u origin main
```

---

## 注意事项

- 请合理控制请求频率，避免对 Wiki 造成压力；大量抓取时可自行加 `time.sleep` 或降低并发。
- 词条内容版权归 Mooncell 与相关方所有，本项目仅作学习与技术演示用途，请遵守站点使用条款与版权说明。
- 从者页面结构若随 Wiki 模板变更，解析逻辑可能需要同步调整。

---

## 许可证

若对外发布代码，请单独确认 Mooncell 内容的使用许可；本仓库代码部分请按你采用的许可证声明（未在仓库内默认附带 LICENSE 时，由维护者自行补充）。
