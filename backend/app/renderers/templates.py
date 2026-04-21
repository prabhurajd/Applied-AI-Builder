"""Inline Jinja2 templates for the DDR report."""

from __future__ import annotations

from jinja2 import Environment


_env = Environment(autoescape=True)


def _default_select_images(image_ids, _images_map=None):
    # Placeholder; overridden per-render by pdf_renderer.
    return []


_env.filters["select_images"] = _default_select_images


DDR_HTML_TEMPLATE = _env.from_string("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Detailed Diagnostic Report</title>
<style>
  @page {
    size: A4;
    margin: 20mm 18mm 22mm 18mm;
    @bottom-right {
      content: "Page " counter(page) " of " counter(pages);
      font-size: 9pt;
      color: #777;
    }
    @bottom-left {
      content: "DDR — {{ metadata.inspection_date or 'Not Available' }}";
      font-size: 9pt;
      color: #777;
    }
  }
  * { box-sizing: border-box; }
  body {
    font-family: "Helvetica", "Arial", sans-serif;
    color: #1f2937;
    font-size: 10.5pt;
    line-height: 1.5;
  }
  h1 {
    font-size: 22pt;
    color: #0f172a;
    margin: 0 0 2pt 0;
    letter-spacing: -0.02em;
  }
  h2 {
    font-size: 14pt;
    color: #0f172a;
    border-bottom: 2px solid #e5e7eb;
    padding-bottom: 6pt;
    margin-top: 24pt;
    margin-bottom: 12pt;
    page-break-after: avoid;
  }
  h3 {
    font-size: 12pt;
    color: #111827;
    margin-top: 14pt;
    margin-bottom: 6pt;
    page-break-after: avoid;
  }
  .cover {
    padding: 20pt 0 0 0;
    border-bottom: 3px solid #ef4444;
    padding-bottom: 18pt;
    margin-bottom: 18pt;
  }
  .cover .subtitle {
    color: #6b7280;
    font-size: 11pt;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 4pt;
  }
  .meta-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 6pt 24pt;
    margin-top: 14pt;
  }
  .meta-grid .label {
    color: #6b7280;
    font-size: 9pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }
  .meta-grid .value {
    color: #111827;
    font-size: 10.5pt;
    font-weight: 500;
  }
  .severity-badge {
    display: inline-block;
    padding: 4pt 10pt;
    border-radius: 4pt;
    font-weight: 600;
    font-size: 10pt;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .severity-Low    { background: #dcfce7; color: #166534; }
  .severity-Medium { background: #fef3c7; color: #92400e; }
  .severity-High   { background: #fee2e2; color: #991b1b; }
  .severity-Critical { background: #fecaca; color: #7f1d1d; border: 1px solid #b91c1c; }
  .severity-NotAvailable { background: #e5e7eb; color: #374151; }

  .area {
    margin-bottom: 16pt;
    page-break-inside: avoid;
  }
  .area-header {
    background: #f9fafb;
    border-left: 3px solid #ef4444;
    padding: 8pt 12pt;
    margin-bottom: 8pt;
  }
  .area-title {
    font-size: 11.5pt;
    font-weight: 600;
    color: #0f172a;
  }
  .area p { margin: 4pt 0; }
  .tag {
    display: inline-block;
    background: #eff6ff;
    color: #1e40af;
    padding: 1pt 6pt;
    border-radius: 3pt;
    font-size: 8.5pt;
    margin-right: 4pt;
  }
  .tag-thermal { background: #fef2f2; color: #991b1b; }

  .image-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 6pt;
    margin-top: 8pt;
  }
  .image-grid img {
    width: 100%;
    height: 90pt;
    object-fit: cover;
    border-radius: 3pt;
    border: 1px solid #e5e7eb;
  }
  .image-grid .cap {
    font-size: 7.5pt;
    color: #6b7280;
    text-align: center;
    margin-top: 2pt;
  }
  .not-available {
    color: #9ca3af;
    font-style: italic;
  }
  ul { padding-left: 18pt; margin: 6pt 0; }
  li { margin-bottom: 3pt; }
  .callout {
    background: #fffbeb;
    border: 1px solid #fde68a;
    padding: 8pt 12pt;
    border-radius: 4pt;
    margin-top: 8pt;
  }
  .callout-red {
    background: #fef2f2;
    border: 1px solid #fecaca;
    padding: 8pt 12pt;
    border-radius: 4pt;
    margin-top: 8pt;
  }
  .footer-note {
    margin-top: 18pt;
    padding-top: 10pt;
    border-top: 1px solid #e5e7eb;
    color: #6b7280;
    font-size: 9pt;
    font-style: italic;
  }
</style>
</head>
<body>

<div class="cover">
  <div class="subtitle">Detailed Diagnostic Report</div>
  <h1>Property Assessment Summary</h1>
  <div class="meta-grid">
    <div><div class="label">Property Type</div><div class="value">{{ metadata.property_type or 'Not Available' }}</div></div>
    <div><div class="label">Floors</div><div class="value">{{ metadata.floors or 'Not Available' }}</div></div>
    <div><div class="label">Inspection Date</div><div class="value">{{ metadata.inspection_date or 'Not Available' }}</div></div>
    <div><div class="label">Inspected By</div><div class="value">{{ metadata.inspected_by or 'Not Available' }}</div></div>
    <div><div class="label">Impacted Rooms</div><div class="value">{{ metadata.impacted_rooms or 'Not Available' }}</div></div>
    <div><div class="label">Severity</div><div class="value"><span class="severity-badge severity-{{ (ddr.severity_level or 'NotAvailable')|replace(' ', '') }}">{{ ddr.severity_level }}</span></div></div>
  </div>
</div>

<h2>1. Property Issue Summary</h2>
<p>{{ ddr.property_issue_summary }}</p>

<h2>2. Area-wise Observations</h2>
{% for area in ddr.area_observations %}
<div class="area">
  <div class="area-header">
    <div class="area-title">{{ loop.index }}. {{ area.area_name }}</div>
  </div>

  <p><strong>What we observed:</strong> {{ area.impacted_description }}</p>
  {% if area.probable_source and area.probable_source != 'Not Available' %}
    <p><strong>Probable source:</strong> {{ area.probable_source }}</p>
  {% else %}
    <p><strong>Probable source:</strong> <span class="not-available">Not Available</span></p>
  {% endif %}
  {% if area.thermal_evidence and area.thermal_evidence != 'Not Available' %}
    <p><span class="tag tag-thermal">THERMAL</span>{{ area.thermal_evidence }}</p>
  {% endif %}

  {% set visible_images = area.image_ids | select_images(images_map) | list %}
  {% if visible_images %}
    <div class="image-grid">
      {% for img in visible_images[:6] %}
        <div>
          <img src="file://{{ img.file_path }}" alt="{{ img.label }}">
          <div class="cap">{{ img.label }}</div>
        </div>
      {% endfor %}
    </div>
    {% if area.image_ids|length > 6 %}
      <p style="font-size:8.5pt;color:#6b7280;margin-top:4pt;">+ {{ area.image_ids|length - 6 }} more photo(s) on file.</p>
    {% endif %}
  {% else %}
    <p class="not-available">Image Not Available</p>
  {% endif %}
</div>
{% endfor %}

<h2>3. Probable Root Cause</h2>
<p>{{ ddr.probable_root_cause }}</p>

<h2>4. Severity Assessment</h2>
<p>
  <span class="severity-badge severity-{{ (ddr.severity_level or 'NotAvailable')|replace(' ', '') }}">{{ ddr.severity_level }}</span>
</p>
<p>{{ ddr.severity_assessment }}</p>

<h2>5. Recommended Actions</h2>
{% if ddr.recommended_actions %}
<ol>
  {% for a in ddr.recommended_actions %}<li>{{ a }}</li>{% endfor %}
</ol>
{% else %}
<p class="not-available">Not Available</p>
{% endif %}

<h2>6. Additional Notes</h2>
{% if ddr.additional_notes %}
<ul>
  {% for a in ddr.additional_notes %}<li>{{ a }}</li>{% endfor %}
</ul>
{% else %}
<p class="not-available">None.</p>
{% endif %}

<h2>7. Missing or Unclear Information</h2>
{% if ddr.missing_or_unclear %}
<div class="callout-red">
  <ul>
    {% for m in ddr.missing_or_unclear %}<li>{{ m }}</li>{% endfor %}
  </ul>
</div>
{% else %}
<p class="not-available">No gaps identified.</p>
{% endif %}

<div class="footer-note">
This report was generated automatically from the provided inspection and thermal documents. Nothing has been inferred beyond what those sources stated explicitly.
</div>

</body>
</html>
""")
