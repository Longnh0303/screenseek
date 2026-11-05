"""Sinh thống kê mô tả có thể tái lập và biểu đồ dùng cho báo cáo."""

from collections import Counter
import json
from pathlib import Path
from statistics import mean, median
from typing import Any

from screenseek.db import ScreenDatabase


def write_statistics(config: dict[str, Any], build_summary: dict[str, Any]) -> str:
    """Thống kê toàn bộ caption, UI text, component, ứng dụng và split đã lưu."""
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams["font.family"] = config["figures"]["font_family"]
    from matplotlib import pyplot as plt
    from matplotlib.ticker import MaxNLocator

    caption_lengths: list[int] = []
    main_lengths: list[int] = []
    ui_lengths: list[int] = []
    components: Counter[str] = Counter()
    apps: Counter[str] = Counter()
    rows_per_split: Counter[str] = Counter()
    with ScreenDatabase(config["paths"]["database"]) as database:
        for split in config["dataset"]["splits"]:
            for row in database.iter_split(split):
                rows_per_split[split] += 1
                captions = json.loads(row["captions_json"])
                caption_lengths.extend(len(caption.split()) for caption in captions)
                main_lengths.append(len(row["caption_main"].split()))
                ui_lengths.append(len(row["ui_text"]))
                components.update(json.loads(row["components_json"]))
                apps[row["app_package"]] += 1
    total_rows = sum(rows_per_split.values())
    if not total_rows or not caption_lengths:
        raise ValueError("Cannot compute statistics for an empty dataset or captions")
    figure_config = config["figures"]
    figures_dir = config["paths"]["figures"]
    figures_dir.mkdir(parents=True, exist_ok=True)

    def histogram(values: list[int], title: str, xlabel: str, output_path: Path) -> None:
        """Lưu histogram có nhãn với các tham số hiển thị trong cấu hình."""
        figure, axes = plt.subplots(figsize=figure_config["size"])
        axes.hist(values, bins=figure_config["histogram_bins"], color=figure_config["color"])
        axes.set(title=title, xlabel=xlabel, ylabel="Số lượng")
        axes.yaxis.set_major_locator(MaxNLocator(integer=True))
        figure.tight_layout()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(output_path, dpi=figure_config["dpi"])
        plt.close(figure)

    histogram(
        caption_lengths, "Phân bố độ dài caption (tất cả caption)",
        "Độ dài caption (từ)", config["paths"]["caption_length_figure"],
    )
    histogram(
        ui_lengths, "Phân bố độ dài UI text hiển thị",
        "Độ dài UI text (ký tự)", config["paths"]["ui_text_length_figure"],
    )
    top_components = components.most_common(figure_config["top_components"])
    figure, axes = plt.subplots(figsize=figure_config["size"])
    names, counts = zip(*reversed(top_components)) if top_components else ([], [])
    axes.barh(names, counts, color=figure_config["color"])
    axes.set(
        title="Phân bố component Android hiển thị",
        xlabel="Số node hiển thị", ylabel="Loại component",
    )
    axes.xaxis.set_major_locator(MaxNLocator(integer=True))
    figure.tight_layout()
    component_path = config["paths"]["component_figure"]
    component_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(component_path, dpi=figure_config["dpi"])
    plt.close(figure)
    empty_count = sum(length == 0 for length in ui_lengths)
    lines = [
        "# Thống kê dataset ScreenSeek", "",
        f"- Dataset: `{build_summary['dataset']}` (chuyển hướng đến `{build_summary['resolved_dataset']}`).",
        f"- Revision: `{build_summary['revision']}`.",
        f"- Số bản ghi dataset: **{build_summary['dataset_rows']:,}**.",
        f"- Số bản ghi SQLite: **{build_summary['db_rows']:,}**.", "",
        "## Số bản ghi theo split", "", "| Split | Số bản ghi |", "| --- | ---: |",
    ]
    lines.extend(f"| {split} | {rows_per_split[split]:,} |" for split in config["dataset"]["splits"])
    lines.extend([
        "", "## Thống kê văn bản và ứng dụng", "",
        f"- Số ứng dụng duy nhất (app_package phân biệt): **{len(apps):,}**.",
        f"- Số caption: **{len(caption_lengths):,}** (toàn bộ caption trên mọi split).",
        f"- Độ dài caption trung bình: **{mean(caption_lengths):.2f} từ**.",
        f"- Trung vị độ dài caption: **{median(caption_lengths):.2f} từ**.",
        f"- Độ dài caption đầu tiên trung bình: **{mean(main_lengths):.2f} từ**.",
        f"- Trung vị độ dài caption đầu tiên: **{median(main_lengths):.2f} từ**.",
        f"- Độ dài UI text trung bình: **{mean(ui_lengths):.2f} ký tự**.",
        f"- Trung vị độ dài UI text: **{median(ui_lengths):.2f} ký tự**.",
        f"- UI text rỗng: **{empty_count:,} / {total_rows:,} ({empty_count / total_rows:.2%})**.",
        f"- Tổng số component hiển thị: **{sum(components.values()):,}**.",
        f"- Số cảnh báo view hierarchy sai định dạng trong lần tạo dữ liệu này: **{build_summary['parser_warnings']:,}**.",
        "", "Số từ trong caption được tính bằng cách tách theo khoảng trắng. Độ dài UI text được đo sau",
        "khi strip, loại trùng giữ thứ tự, nối bằng ` | ` và cắt theo giới hạn cấu hình.",
        "Chỉ node có `visible-to-user: true` đóng góp văn bản hoặc số lượng component.",
        "Content-desc có thể là chuỗi hoặc danh sách chuỗi; phần tử null bị bỏ qua.",
        "", f"## {figure_config['top_components']} loại component phổ biến nhất", "",
        f"{len(components)} loại rút gọn được quan sát; hiển thị tối đa theo giới hạn yêu cầu.", "",
        "| Loại component | Số node hiển thị |", "| --- | ---: |",
    ])
    lines.extend(f"| {name} | {count:,} |" for name, count in top_components)
    lines.extend([
        "", f"## {figure_config['top_apps']} ứng dụng có nhiều màn hình nhất", "",
        "| App package | Số màn hình |", "| --- | ---: |",
    ])
    lines.extend(
        f"| `{name}` | {count:,} |" for name, count in apps.most_common(figure_config["top_apps"])
    )
    lines.extend([
        "", "## Biểu đồ", "",
        f"Tệp PNG ở {figure_config['dpi']} dpi, nhãn tiếng Việt, font DejaVu Sans:", "",
        "- `report/figures/caption_length_hist.png` (toàn bộ caption).",
        "- `report/figures/component_distribution.png` (số node hiển thị).",
        "- `report/figures/ui_text_length_hist.png` (UI text đã lưu).", "",
        "## Chuẩn bị ảnh", "",
        f"Ảnh chụp là JPEG RGB, cạnh dài nhất {config['images']['longest_side']} pixel, "
        f"chất lượng {config['images']['jpeg_quality']}, giữ tỷ lệ với sai số làm tròn pixel.",
        "Width và height trong database mô tả ảnh JPEG đã lưu. Ảnh semantic giữ nguyên",
        "kích thước, kênh màu gốc và được lưu dưới dạng PNG không mất dữ liệu.",
    ])
    report = "\n".join(lines) + "\n"
    config["paths"]["stats_report"].parent.mkdir(parents=True, exist_ok=True)
    config["paths"]["stats_report"].write_text(report, encoding="utf-8")
    return report
