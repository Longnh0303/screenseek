"""Giao diện Gradio bốn tab dùng chung engine và cô lập trạng thái phiên."""

import html
import json
from pathlib import Path
import time
from typing import Any

import gradio as gr

from screenseek.chatbot import Assistant, new_session
from screenseek.search import SearchEngine, get_engine

CSS = """
.gradio-container {max-width: 1440px !important; margin: auto; font-family: 'Segoe UI', sans-serif !important;}
body {background: #f7f8fa;}
#brand {padding: 12px 0 20px; border-bottom: 1px solid #dfe4ea; margin-bottom: 8px;}
#brand h1 {font-size: 38px; letter-spacing: -1.8px; color: #192d46; margin: 0;}
#brand p {color: #66758a; margin: 5px 0 0; font-size: 14px;}
.gallery {background: #eef1f5 !important;}
.gallery img {object-fit: contain !important;}
.tab-nav {border-bottom: 1px solid #dfe4ea !important; margin-bottom: 15px;}
.tab-nav button {font-weight: 600 !important; padding: 14px 20px !important;}
.inspector {border-left: 1px solid #dfe4ea; padding-left: 20px;}
footer {display: none !important;}
@media (prefers-reduced-motion: no-preference) {.tabitem {animation: appear .18s ease-out;} @keyframes appear {from {opacity: .65; transform: translateY(3px);} to {opacity: 1; transform: translateY(0);}}}
@media (max-width: 760px) {.inspector {border-left: 0; padding-left: 0;} #brand h1 {font-size: 30px;}}
"""


def gallery_items(engine: SearchEngine, screens: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Bổ sung đường dẫn từ metadata cho kết quả tool chi tiết/so sánh."""
    items = []
    for rank, screen in enumerate(screens, 1):
        row = engine.metadata[screen["screen_id"]]
        path = engine.config["paths"]["project_root"] / row["image_path"]
        score = f"{screen['score']:.3f}" if "score" in screen else f"ID {screen['screen_id']}"
        items.append((str(path), f"#{screen.get('rank', rank)} · {score} · {row['caption_main']}"))
    return items


def about_markdown(engine: SearchEngine) -> str:
    """Đọc bảng số liệu có sẵn, không tính lại hoặc sửa kết quả Phase 2."""
    path = engine.config["paths"]["evaluation"] / "results.json"
    lines = ["## Từ ý tưởng đến màn hình tham khảo", "",
             f"ScreenSeek truy hồi **{len(engine.rows):,} màn hình di động** từ RICO-Screen2Words.",
             "BM25 khai thác văn bản UI và tên ứng dụng; CLIP L-14 pad kết nối mô tả và ảnh.",
             f"Hybrid dùng weighted fusion với α={engine.alpha:g}, được chọn chỉ trên val.", "",
             "### Kết quả Text → Screenshot", "",
             "Gallery đánh giá: 4.310 màn hình test; 21.550 caption truy vấn. Gallery ứng dụng: toàn bộ dữ liệu.", "",
             "| Phương pháp | R@1 | R@5 | R@10 | MRR |", "| --- | --- | --- | --- | --- |"]
    if path.exists():
        values = json.loads(path.read_text(encoding="utf-8"))["text_to_image"]
        for key, label in [("bm25", "BM25"), ("l14_pad", "CLIP L-14 pad"), ("hybrid", "RRF"), ("weighted", "Weighted / Hybrid ứng dụng")]:
            lines.append(f"| {label} | " + " | ".join(f"{values[key][metric]:.4f}" for metric in ("R@1", "R@5", "R@10", "MRR")) + " |")
    lines.extend(["", "### Sử dụng có trách nhiệm", "",
                  "Kết quả là ứng viên tham khảo, không phải xác nhận chức năng. Trợ lý dựa trên view hierarchy và trích dẫn ID màn hình.",
                  "Ảnh/văn bản gửi trong tab Trợ lý được chuyển đến OpenAI. Không tải ảnh chứa dữ liệu nhạy cảm.",
                  "Tìm bằng văn bản và ảnh chạy cục bộ; vẫn dùng được khi API trợ lý bị lỗi."])
    return "\n".join(lines)


def create_app(engine: SearchEngine | None = None, assistant: Assistant | None = None) -> gr.Blocks:
    """Tạo app có thể kiểm thử với engine/client giả lập mà không gọi mạng."""
    engine = engine or get_engine()
    assistant = assistant or Assistant(engine)
    settings = engine.config["app"]
    categories = [("Tất cả danh mục", "")] + [(name, name) for name in assistant.categories]

    def inspect(screens: list[dict[str, Any]], event: gr.SelectData) -> tuple[Any, str, list[list[Any]], str]:
        """Hiển thị đầy đủ metadata và điểm hai nhánh cho màn hình được chọn."""
        if not screens or not isinstance(event.index, int) or event.index >= len(screens):
            return None, "Chọn một màn hình để xem chi tiết.", [], ""
        screen = screens[event.index]
        row = engine.metadata[screen["screen_id"]]
        detail = assistant.detail(screen["screen_id"])
        escape = lambda value: html.escape(str(value)).replace("\n", " ")
        score_bm25 = f"{screen['score_bm25']:.4f}" if screen.get("score_bm25") is not None else "—"
        score_clip = f"{screen['score_clip']:.4f}" if screen.get("score_clip") is not None else "—"
        captions = "\n".join(f"{rank}. {escape(caption)}" for rank, caption in enumerate(detail["captions"], 1))
        markdown = (f"### [#{screen['screen_id']}] · Hạng {event.index + 1}\n"
                    f"**Ứng dụng:** {escape(detail['play_store_name'])} · `{escape(detail['app'])}`\n\n"
                    f"**Danh mục:** {escape(detail['category'])} · **Cụm {detail['cluster_id']}:** {escape(detail['cluster_name'])}\n\n"
                    f"**{detail['n_components']} node hiển thị** · Components bên dưới đã bỏ Layout/Other.\n\n"
                    f"**Hạng BM25 / CLIP:** {screen.get('rank_bm25') or '—'} / {screen.get('rank_clip') or '—'}  \n"
                    f"**Điểm BM25 / CLIP:** {score_bm25} / {score_clip}\n\n"
                    f"**Năm caption gốc**\n\n{captions}")
        return str(engine.config["paths"]["project_root"] / row["image_path"]), markdown, list(map(list, detail["components"].items())), row["ui_text"]

    def text_search(query: str, mode: str, count: int, category: str, app: str) -> tuple[Any, Any, str, Any, str, Any, str]:
        """Tìm văn bản và dọn inspector để không hiển thị nhầm lượt trước."""
        if not query or not query.strip():
            raise gr.Error("Vui lòng nhập mô tả giao diện cần tìm.")
        started = time.perf_counter()
        screens = engine.search_text(query.strip(), int(count), mode, category=category or None, app=app.strip() or None)
        return gallery_items(engine, screens), screens, f"{len(screens)} kết quả · {(time.perf_counter() - started) * 1000:.0f} ms · Gallery {len(engine.rows):,}", None, "Chọn màn hình để xem chi tiết.", [], ""

    def image_search(image: str | None, count: int, category: str) -> tuple[Any, Any, str, Any, str, Any, str]:
        """Truy hồi ảnh cục bộ bằng cùng model L-14 pad."""
        if image is None:
            raise gr.Error("Vui lòng tải lên hoặc chọn một ảnh ví dụ.")
        started = time.perf_counter()
        screens = engine.search_image(image, int(count), category=category or None)
        return gallery_items(engine, screens), screens, f"{len(screens)} kết quả · {(time.perf_counter() - started) * 1000:.0f} ms · CLIP {engine.model_name}", None, "Chọn màn hình để xem chi tiết.", [], ""

    def chat(message: dict[str, Any], history: list[dict[str, Any]], session: dict[str, Any]) -> tuple[Any, Any, Any, Any, str]:
        """Chuyển ảnh multimodal vào phiên riêng và cập nhật gallery lượt này."""
        message = message or {}
        text = message.get("text") or ""
        files = message.get("files") or []
        if not text.strip() and not files:
            raise gr.Error("Nhập câu hỏi hoặc đính kèm ảnh giao diện.")
        image = files[0] if files else None
        if isinstance(image, dict):
            image = image.get("path")
        result = assistant.chat(session, text, image)
        history = list(history or [])
        if image:
            history.append({"role": "user", "content": {"path": image}})
        if text:
            history.append({"role": "user", "content": text})
        history.append({"role": "assistant", "content": result["answer"]})
        names = ", ".join(call["name"] for call in result["tool_calls"]) or "Không gọi tool"
        return history, session, gallery_items(engine, result["screens"]), None, f"{names} · {result['latency_ms'] / 1000:.1f} giây · {result['usage']['total_tokens']} token"

    def inspector() -> tuple[Any, Any, Any, Any]:
        """Dùng chung bố cục inspector cho hai tab tìm kiếm."""
        with gr.Column(scale=1, min_width=330, elem_classes="inspector"):
            preview = gr.Image(label="Màn hình đã chọn", height=220, interactive=False, buttons=["fullscreen"])
            description = gr.Markdown("Chọn màn hình để xem chi tiết.")
            with gr.Accordion("Components và văn bản UI", open=False):
                components = gr.Dataframe(headers=["Component", "Số lượng"], datatype=["str", "number"], interactive=False)
                ui_text = gr.Textbox(label="Văn bản từ view hierarchy", lines=6, interactive=False)
        return preview, description, components, ui_text

    with gr.Blocks(title="ScreenSeek · Khám phá giao diện", analytics_enabled=False) as demo:
        gr.HTML('<header id="brand"><h1>ScreenSeek<span style="color:#5279b6">.</span></h1><p>THƯ VIỆN GIAO DIỆN DI ĐỘNG &nbsp; / &nbsp; Tìm ý tưởng. Hiểu cấu trúc. Khám phá thiết kế.</p></header>')
        with gr.Tabs():
            with gr.Tab("Tìm bằng văn bản"):
                with gr.Row():
                    with gr.Column(scale=3):
                        with gr.Row():
                            query = gr.Textbox(label="Mô tả giao diện", placeholder="login screen with google button", scale=5)
                            submit = gr.Button("Tìm màn hình", variant="primary", scale=1)
                        with gr.Row():
                            mode = gr.Dropdown([("Hybrid · Weighted", "hybrid"), ("RRF", "rrf"), ("BM25", "bm25"), ("CLIP", "clip")], value="hybrid", label="Phương pháp")
                            count = gr.Slider(settings["min_k"], settings["max_k"], value=settings["default_k"], step=1, label="Số kết quả")
                            category = gr.Dropdown(categories, value="", label="Danh mục")
                            app = gr.Textbox(label="Ứng dụng", placeholder="Package hoặc tên chính xác")
                        status = gr.Markdown("Gallery toàn bộ màn hình · L-14 pad · α=0,6")
                        results = gr.Gallery(label="Màn hình phù hợp", columns=4, height=475, object_fit="contain", allow_preview=False)
                        state = gr.State([])
                        gr.Examples([[value] for value in engine.config["search"]["demo_queries"]], inputs=query, label="Thử một mô tả")
                    preview, description, components, ui_text = inspector()
                outputs = [results, state, status, preview, description, components, ui_text]
                submit.click(text_search, [query, mode, count, category, app], outputs)
                query.submit(text_search, [query, mode, count, category, app], outputs)
                results.select(inspect, state, [preview, description, components, ui_text])
            with gr.Tab("Tìm bằng ảnh"):
                with gr.Row():
                    with gr.Column(scale=3):
                        with gr.Row():
                            image = gr.Image(type="filepath", label="Ảnh giao diện truy vấn", height=200, sources=["upload"])
                            with gr.Column():
                                image_count = gr.Slider(settings["min_k"], settings["max_k"], value=settings["default_k"], step=1, label="Số kết quả ảnh")
                                image_category = gr.Dropdown(categories, value="", label="Danh mục ảnh")
                                image_submit = gr.Button("Tìm ảnh tương tự", variant="primary")
                        image_status = gr.Markdown("CLIP L-14 pad · Không dùng OCR hoặc caption để tìm bằng ảnh")
                        image_results = gr.Gallery(label="Giao diện tương tự", columns=4, height=370, object_fit="contain", allow_preview=False)
                        image_state = gr.State([])
                        test_rows = [row for row in engine.rows if row["split"] == "test"]
                        selected = [engine.metadata[screen_id] for screen_id in settings["image_example_ids"] if screen_id in engine.metadata and engine.metadata[screen_id]["split"] == "test"]
                        selected = (selected + [row for row in test_rows if row not in selected])[:3]
                        gr.Examples([[str(engine.config["paths"]["project_root"] / row["image_path"])] for row in selected], inputs=image, label="Ba ảnh ví dụ từ tập test")
                    image_preview, image_description, image_components, image_ui_text = inspector()
                image_outputs = [image_results, image_state, image_status, image_preview, image_description, image_components, image_ui_text]
                image_submit.click(image_search, [image, image_count, image_category], image_outputs)
                image_results.select(inspect, image_state, [image_preview, image_description, image_components, image_ui_text])
            with gr.Tab("Trợ lý"):
                session = gr.State(new_session)
                with gr.Row():
                    with gr.Column(scale=3):
                        conversation = gr.Chatbot(label="Trợ lý thiết kế", height=470, placeholder="Bạn muốn khám phá giao diện nào?", buttons=["copy"])
                        message = gr.MultimodalTextbox(label="Nhắn cho ScreenSeek", placeholder="Mô tả giao diện hoặc đính kèm ảnh…", file_types=["image"], file_count="single", sources=["upload"])
                        chat_status = gr.Markdown("Ảnh và câu hỏi ở tab này được gửi đến OpenAI. Không gửi dữ liệu nhạy cảm.")
                        reset = gr.Button("Cuộc trò chuyện mới")
                    with gr.Column(scale=2):
                        chat_results = gr.Gallery(label="Màn hình trong lượt gần nhất", columns=3, height=500, object_fit="contain", allow_preview=True)
                        gr.Examples([[{"text": value, "files": []}] for value in ["Tìm cho tôi vài màn hình đăng nhập bằng Google", "Màn hình thứ 2 có những thành phần gì?", "So sánh màn hình 1 và 3", "Tìm màn hình giỏ hàng của ứng dụng mua sắm"]], inputs=message, label="Gợi ý hội thoại")
                message.submit(chat, [message, conversation, session], [conversation, session, chat_results, message, chat_status], concurrency_limit=1)
                reset.click(lambda: ([], new_session(), [], None, "Đã bắt đầu cuộc trò chuyện mới."), outputs=[conversation, session, chat_results, message, chat_status])
            with gr.Tab("Giới thiệu"):
                gr.Markdown(about_markdown(engine))
    return demo.queue(default_concurrency_limit=1)
