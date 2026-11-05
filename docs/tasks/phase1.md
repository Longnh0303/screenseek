# TASK SPEC — ScreenSeek Phase 1: Project setup + data pipeline

## Context
ScreenSeek is a master's mini-project (Data Mining & Machine Learning course): an image
information retrieval system for mobile UI screenshots with an LLM chatbot.
Final system (later phases, DO NOT implement now): hybrid search = BM25 over UI text +
CLIP image embeddings (FAISS) fused with Reciprocal Rank Fusion; Gradio UI; GPT-4o-mini
chatbot with function calling.
Machine: Windows 11, RTX 3060 12GB, 32GB RAM. Use Python 3.11 via uv (system Python is 3.13).
Dataset: HuggingFace `rootsautomation/RICO-Screen2Words` (splits train/val/test,
~15.7k/2.4k/4.3k screens, ~2.5GB download). Each row should contain screenId, image,
captions (list of 5), app_package_name, and possibly view_hierarchy (JSON string) and
image_semantic. VERIFY, do not assume.

## Step 1 — Repo & environment
- Structure (.gitignore excludes data/, .venv/, *.index, *.db, .env):
  screenseek/
    AGENTS.md            # project overview, architecture, conventions, phase log
    README.md            # setup + how to run
    requirements.txt
    .env.example         # OPENAI_API_KEY=
    configs/config.yaml  # all paths/params here, no hard-coded paths
    src/screenseek/__init__.py, config.py, vh_parser.py, data.py, db.py
    scripts/01_inspect_dataset.py, 02_build_dataset.py
    tests/
    data/ (raw/, images/, images_semantic/, db/)   # gitignored
    docs/  eval/  report/figures/  slides/
- `uv venv --python 3.11`; install torch+torchvision from
  https://download.pytorch.org/whl/cu126, then: open_clip_torch faiss-cpu rank_bm25
  datasets gradio openai python-dotenv pyyaml pandas scikit-learn matplotlib tqdm pillow pytest.
  Pin versions in requirements.txt. Verify `torch.cuda.is_available()` is True.

## Step 2 — Inspect dataset (scripts/01_inspect_dataset.py)
- Stream a few rows per split. Report exact field names and types, whether
  view_hierarchy exists and its JSON structure (top-level keys; node keys such as class,
  text, content-desc, visible-to-user, children, bounds, ancestors), whether
  image_semantic exists, and the image size.
- Write findings to docs/data_inspection.md.
- **If view_hierarchy is missing or empty: STOP after this step and report.**

## Step 3 — Build dataset (scripts/02_build_dataset.py)
- Load all splits (HF cache under data/raw).
- Save screenshots to data/images/{screen_id}.jpg resized so the longer side = 1024
  (keep aspect, quality 90). Save the semantic image to data/images_semantic/ if present.
- vh_parser.py: recursively traverse the view hierarchy, only nodes visible to the user:
  - ui_text: collect `text` and `content-desc` strings, strip, dedupe preserving order,
    join with " | ", truncate to 2000 chars.
  - components: map Android class names to simplified types (Button, ImageButton,
    TextView, EditText, ImageView, CheckBox, RadioButton, Switch/Toggle,
    ListView/RecyclerView, WebView, ProgressBar, Toolbar, Other) using the class name and
    `ancestors` if available; return counts as a dict.
  - Robust: malformed JSON → empty outputs + warning counter, never crash.
  - Unit tests on 3 real samples (tests/test_vh_parser.py).
- db.py: SQLite at data/db/screenseek.db, table
  screens(screen_id INTEGER PRIMARY KEY, split TEXT, app_package TEXT,
          captions_json TEXT, caption_main TEXT, ui_text TEXT, components_json TEXT,
          n_components INTEGER, image_path TEXT, semantic_image_path TEXT,
          width INTEGER, height INTEGER)
  + indexes on split and app_package. caption_main = first caption.
  Helpers: get_screen(id), get_screens(ids), iter_split(split).
- Idempotent (skip existing images, upsert rows), tqdm progress.

## Step 4 — EDA stats (for the report)
Write docs/data_stats.md and save figures to report/figures/:
- rows per split, number of unique apps, avg/median caption length (words),
  avg ui_text length, % screens with empty ui_text, top-20 component types,
  top-15 apps by #screens.
- Figures (PNG, 300 dpi, English labels): caption_length_hist.png,
  component_distribution.png, ui_text_length_hist.png.

## Rules
- Do NOT implement embeddings, FAISS, BM25, search, chatbot or UI in this phase.
- Clean, typed Python with docstrings; pathlib for Windows paths; logging, not prints
  (except script summaries); random seed 42 where relevant.
- Update AGENTS.md: architecture overview, folder layout, conventions, and a
  "Phase log" entry for Phase 1.

## Acceptance criteria
- `python scripts/02_build_dataset.py` runs end-to-end; DB row count == total dataset rows.
- pytest passes.
- docs/data_inspection.md, docs/data_stats.md and the 3 figures exist.

## Report back
1. Field list found + whether view_hierarchy / image_semantic exist
2. Row counts per split; DB row count
3. Contents of docs/data_stats.md
4. 2 sample rows from the DB (caption_main, ui_text truncated to 300 chars, components)
5. Any errors, warnings, deviations from this spec

## Quy ước ngôn ngữ (bổ sung — áp dụng cho Phase 1 và mọi phase sau)
> Phần này thay thế mọi chỉ dẫn ngôn ngữ trước đó trong spec (ví dụ "English labels" ở Step 4).

- Tài liệu (AGENTS.md, README.md, docs/*) và mọi báo cáo gửi lại: viết bằng tiếng Việt.
- Docstring và comment trong code: tiếng Việt.
- Nhãn trục, tiêu đề, chú thích biểu đồ: tiếng Việt; dùng font "DejaVu Sans" để hiển thị đủ dấu.
- Tên biến, hàm, file, commit message, log: tiếng Anh.
- Thuật ngữ chuyên môn (embedding, BM25, view hierarchy, ...) giữ nguyên tiếng Anh.
- Báo cáo cuối cùng gửi tôi (mục 1–7): viết bằng tiếng Việt.
