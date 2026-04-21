"""Render a DDRReport to PDF via WeasyPrint (HTML → PDF)."""

from __future__ import annotations

from pathlib import Path

from weasyprint import HTML

from app.models.schema import DDRReport, ImageRef
from app.renderers.templates import DDR_HTML_TEMPLATE


def _install_filter(images_map: dict[str, ImageRef]):
    def select_images(image_ids, _images_map=None):
        return [images_map[i] for i in image_ids if i in images_map]
    return select_images


def render_ddr_html(ddr: DDRReport, images_map: dict[str, ImageRef], metadata: dict) -> str:
    # Register the filter on the template environment
    DDR_HTML_TEMPLATE.environment.filters["select_images"] = _install_filter(images_map)
    return DDR_HTML_TEMPLATE.render(ddr=ddr, images_map=images_map, metadata=metadata)


def render_ddr_pdf(ddr: DDRReport, images_map: dict[str, ImageRef], metadata: dict, out_path: Path) -> Path:
    html_str = render_ddr_html(ddr, images_map, metadata)
    HTML(string=html_str, base_url=str(Path("/").resolve())).write_pdf(str(out_path))
    return out_path
