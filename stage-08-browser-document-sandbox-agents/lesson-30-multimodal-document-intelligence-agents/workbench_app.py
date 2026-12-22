#!/usr/bin/env python3
"""FastAPI Document-Intelligence Workbench & MCP Inspector GUI (http://127.0.0.1:8030)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from doc_intel_mcp import (
    extract_pdf_tables,
    extract_pdf_text,
    inspect_image_document,
    validate_invoice_schema,
)
from run_agent_demo import parse_invoice_from_tables

ROOT = Path(__file__).parent
app = FastAPI(title="Document-Intelligence Workbench & MCP Inspector")
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
app.mount("/samples", StaticFiles(directory=str(ROOT / "samples")), name="samples")

AUDIT_TRAIL: list[dict[str, Any]] = []


def _run_pipeline(filename: str) -> dict[str, Any]:
    calls: list[dict[str, Any]] = []
    if filename.endswith(".pdf"):
        t0 = time.perf_counter()
        txt = extract_pdf_text(filename)
        calls.append({"tool": "extract_pdf_text", "target": filename, "ms": round((time.perf_counter() - t0) * 1000, 1), "sha256": txt["sha256_16"]})

        t1 = time.perf_counter()
        tbl = extract_pdf_tables(filename)
        calls.append({"tool": "extract_pdf_tables", "target": filename, "ms": round((time.perf_counter() - t1) * 1000, 1), "sha256": tbl["sha256_16"]})

        parsed = parse_invoice_from_tables(tbl, txt)
        t2 = time.perf_counter()
        val = validate_invoice_schema(**parsed)
        calls.append({"tool": "validate_invoice_schema", "target": parsed["invoice_id"], "ms": round((time.perf_counter() - t2) * 1000, 1), "sha256": "PASS" if val["passed"] else "FAIL"})

        stem = filename.removesuffix(".pdf")
        previews = sorted(f"/static/{p.name}" for p in (ROOT / "static").glob(f"{stem}-*.png"))
        result = {
            "kind": "pdf",
            "filename": filename,
            "previews": previews,
            "summary": {
                "pages": txt["page_count"],
                "tables": tbl["table_count"],
                "chars": txt["total_chars"],
                "sha256": txt["sha256_16"],
            },
            "tables": tbl["tables"],
            "structured_json": parsed,
            "validation": val,
            "calls": calls,
        }
    elif filename.endswith(".png"):
        t0 = time.perf_counter()
        img = inspect_image_document(filename)
        calls.append({"tool": "inspect_image_document", "target": filename, "ms": round((time.perf_counter() - t0) * 1000, 1), "sha256": img["sha256_16"]})

        f = img["extracted_fields"]
        parsed = {
            "invoice_id": f["invoice_id"],
            "vendor": f["vendor"],
            "line_items": f["line_items"],
            "subtotal": f["subtotal"],
            "tax": f["tax"],
            "total": f["total"],
        }
        t1 = time.perf_counter()
        val = validate_invoice_schema(**parsed)
        calls.append({"tool": "validate_invoice_schema", "target": parsed["invoice_id"], "ms": round((time.perf_counter() - t1) * 1000, 1), "sha256": "PASS" if val["passed"] else "FAIL"})

        result = {
            "kind": "image",
            "filename": filename,
            "previews": [f"/samples/{filename}"],
            "summary": {
                "dimensions": f"{img['width']}x{img['height']}",
                "dpi": f"{img['dpi'][0]} DPI",
                "contrast": img["contrast_stddev"],
                "sha256": img["sha256_16"],
            },
            "tables": [
                {
                    "page": 1,
                    "table_index": 1,
                    "headers": ["SKU", "Description", "Qty", "Unit Price", "Amount"],
                    "rows": [
                        [li["sku"], li["description"], str(li["qty"]), f"${li['unit_price']:.2f}", f"${li['amount']:.2f}"]
                        for li in parsed["line_items"]
                    ],
                }
            ],
            "structured_json": parsed,
            "validation": val,
            "calls": calls,
        }
    else:
        raise HTTPException(status_code=400, detail="Unsupported document type")

    for c in calls:
        AUDIT_TRAIL.insert(0, c)
    del AUDIT_TRAIL[18:]
    result["audit_trail"] = AUDIT_TRAIL[:10]
    return result


@app.get("/api/inspect/{filename}")
def inspect_doc(filename: str) -> dict[str, Any]:
    try:
        return _run_pipeline(filename)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Document-Intelligence Workbench & MCP Inspector</title>
<style>
  :root {
    --bg: #0f0d1f;
    --panel: #191633;
    --panel2: #221e45;
    --border: #363062;
    --amber: #f59e0b;
    --gold: #fbbf24;
    --indigo: #818cf8;
    --emerald: #10b981;
    --coral: #f43f5e;
    --text: #f8fafc;
    --muted: #a5b4fc;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', 'DejaVu Sans', system-ui, sans-serif;
    background: radial-gradient(circle at 12% 10%, #241d4f 0%, #0f0d1f 58%);
    color: var(--text);
    padding: 22px 28px;
    min-height: 100vh;
  }
  header {
    display: flex; justify-content: space-between; align-items: center;
    padding-bottom: 16px; border-bottom: 1px solid var(--border); margin-bottom: 18px;
  }
  .brand h1 { font-size: 26px; font-weight: 800; letter-spacing: -0.4px; }
  .brand h1 span { color: var(--gold); }
  .brand p { color: var(--muted); font-size: 14px; margin-top: 3px; }
  .tabs { display: flex; gap: 10px; }
  .tab {
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    padding: 10px 16px; border-radius: 10px; cursor: pointer; font-weight: 700; font-size: 14px;
    transition: all 0.15s ease;
  }
  .tab:hover { border-color: var(--gold); }
  .tab.active { background: linear-gradient(135deg, #d97706, #f59e0b); color: #0f0d1f; border-color: var(--gold); }
  .grid { display: grid; grid-template-columns: 0.95fr 1.25fr; gap: 20px; }
  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; padding: 16px 18px; box-shadow: 0 10px 28px rgba(0,0,0,0.35);
  }
  .card h2 { font-size: 16px; color: var(--gold); margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
  .preview-wrap {
    display: flex; flex-direction: column; gap: 12px; max-height: 760px; overflow-y: auto;
    background: #0b0917; border-radius: 10px; padding: 12px; border: 1px solid #2b2652;
  }
  .preview-wrap img { width: 100%; border-radius: 6px; border: 1px solid #3f3870; }
  .badge {
    padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 800; letter-spacing: 0.3px;
  }
  .badge.pass { background: rgba(16,185,129,0.18); color: #34d399; border: 1px solid #10b981; }
  .badge.fail { background: rgba(244,63,94,0.2); color: #fb7185; border: 1px solid #f43f5e; }
  .metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
  .metric { background: var(--panel2); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; }
  .metric .k { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; }
  .metric .v { font-size: 17px; font-weight: 800; color: #fff; margin-top: 3px; }
  .alert-fail {
    background: rgba(244,63,94,0.14); border: 1px solid var(--coral); color: #fecdd3;
    border-radius: 10px; padding: 10px 14px; margin-bottom: 12px; font-size: 13.5px; font-weight: 600;
  }
  .alert-pass {
    background: rgba(16,185,129,0.13); border: 1px solid var(--emerald); color: #a7f3d0;
    border-radius: 10px; padding: 10px 14px; margin-bottom: 12px; font-size: 13.5px; font-weight: 600;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin-bottom: 14px; }
  th { background: #272252; color: var(--gold); text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  td { padding: 7px 10px; border-bottom: 1px solid #2b2652; color: #e2e8f0; }
  pre {
    background: #0b0917; border: 1px solid #2b2652; border-radius: 10px; padding: 12px;
    font-family: 'Cascadia Code', 'DejaVu Sans Mono', monospace; font-size: 12.5px;
    color: #fde68a; overflow-x: auto; max-height: 220px; margin-bottom: 14px;
  }
  .stack { display: flex; flex-direction: column; gap: 14px; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Document-Intelligence <span>Workbench</span> &amp; MCP Inspector</h1>
      <p>Emmanuel Corels Academy &bull; FastMCP 4-Tool Extraction &amp; Deterministic Schema Verification</p>
    </div>
    <div class="tabs">
      <button class="tab active" data-doc="acme_q4_invoice_2026.pdf" onclick="loadDoc('acme_q4_invoice_2026.pdf', this)">1. Valid Invoice PDF</button>
      <button class="tab" data-doc="corrupted_vendor_invoice.pdf" onclick="loadDoc('corrupted_vendor_invoice.pdf', this)">2. Discrepancy PDF</button>
      <button class="tab" data-doc="office_supply_receipt.png" onclick="loadDoc('office_supply_receipt.png', this)">3. Scanned Receipt PNG</button>
    </div>
  </header>

  <div class="grid">
    <div class="card">
      <h2>Source Document Preview <span id="doc-name" style="font-size:13px;color:var(--muted)"></span></h2>
      <div class="preview-wrap" id="preview-wrap"></div>
    </div>

    <div class="stack">
      <div class="card">
        <h2>Pydantic Schema &amp; Checksum Validation <span id="val-badge" class="badge pass">READY</span></h2>
        <div class="metrics" id="metrics"></div>
        <div id="val-banner"></div>
        <h2 style="margin-top:6px;">Extracted Table Rows</h2>
        <div id="table-wrap"></div>
        <h2>Validated Structured JSON</h2>
        <pre id="json-out">{}</pre>
      </div>

      <div class="card">
        <h2>Live MCP Tool-Call Audit Log <span style="font-size:12px;color:var(--muted)">FastMCP &bull; 4 Tools</span></h2>
        <table>
          <thead><tr><th>MCP Tool</th><th>Target</th><th>Latency</th><th>Digest / Status</th></tr></thead>
          <tbody id="audit-body"></tbody>
        </table>
      </div>
    </div>
  </div>

<script>
async function loadDoc(filename, btn) {
  document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  const res = await fetch('/api/inspect/' + encodeURIComponent(filename));
  const data = await res.json();
  document.getElementById('doc-name').textContent = data.filename;

  const pw = document.getElementById('preview-wrap');
  pw.innerHTML = data.previews.map(src => '<img src="' + src + '" alt="preview" />').join('');

  const v = data.validation;
  const badge = document.getElementById('val-badge');
  badge.className = 'badge ' + (v.passed ? 'pass' : 'fail');
  badge.textContent = v.passed ? 'SCHEMA PASS' : 'CHECKSUM FAIL ($' + v.discrepancy_usd.toFixed(2) + ')';

  const metrics = document.getElementById('metrics');
  metrics.innerHTML = [
    ['Invoice ID', v.invoice_id],
    ['Line Items', v.item_count],
    ['Computed Total', '$' + v.computed_total.toFixed(2)],
    ['Reported Total', '$' + v.reported_total.toFixed(2)],
  ].map(([k, val]) => '<div class="metric"><div class="k">' + k + '</div><div class="v">' + val + '</div></div>').join('');

  const banner = document.getElementById('val-banner');
  if (v.passed) {
    banner.innerHTML = '<div class="alert-pass">Deterministic checksum verified: sum(line_items) + tax == $' + v.computed_total.toFixed(2) + ' (discrepancy $0.00).</div>';
  } else {
    banner.innerHTML = '<div class="alert-fail">BLOCKED FROM AP APPROVAL: ' + v.errors.join(' | ') + '</div>';
  }

  const firstTable = data.tables.find(t => t.headers.includes('SKU')) || data.tables[0];
  document.getElementById('table-wrap').innerHTML =
    '<table><thead><tr>' + firstTable.headers.map(h => '<th>' + h + '</th>').join('') + '</tr></thead><tbody>' +
    firstTable.rows.map(r => '<tr>' + r.map(c => '<td>' + c + '</td>').join('') + '</tr>').join('') +
    '</tbody></table>';

  document.getElementById('json-out').textContent = JSON.stringify(data.structured_json, null, 2);

  document.getElementById('audit-body').innerHTML = data.audit_trail.slice(0, 6).map(c =>
    '<tr><td><code>' + c.tool + '</code></td><td>' + c.target + '</td><td>' + c.ms + ' ms</td><td>' + c.sha256 + '</td></tr>'
  ).join('');
}
loadDoc('acme_q4_invoice_2026.pdf', document.querySelector('.tab'));
</script>
</body>
</html>"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8030)
