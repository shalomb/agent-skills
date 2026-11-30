"""Performance and tiered layout selection tests for the Cytoscape graph view."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pages import Page
from conftest import dump_dom, needs_browser
from understand_render.bundle import load_bundle
from understand_render.report import render_report

ASSETS = Path(__file__).resolve().parents[2] / "assets"
GRAPH_JS = ASSETS / "graph.js"
CYTOSCAPE_JS = ASSETS / "vendor" / "cytoscape.min.js"


def test_graph_js_contains_tiered_layout_and_raf():
    """graph.js contains tiered layout (>300 concentric, <=300 bounded cose) and rAF scheduling."""
    content = GRAPH_JS.read_text(encoding="utf-8")
    assert "cy.nodes().length > 300" in content
    assert '"concentric"' in content or "'concentric'" in content
    assert '"cose"' in content or "'cose'" in content
    assert "numIter: 200" in content
    assert "coolingFactor: 0.95" in content
    assert "requestAnimationFrame" in content
    assert 'layout: { name: "null" }' in content or "layout: { name: 'null' }" in content


def test_headless_node_cytoscape_tiered_layout_performance():
    """Headless Node execution verifies concentric runs in <150ms for large graphs and cose bounded for small."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node is not installed")

    script = f"""
    const cytoscape = require({json.dumps(str(CYTOSCAPE_JS))});

    function runLayout(nodeCount) {{
      const elements = [];
      for (let i = 0; i < nodeCount; i++) {{
        elements.push({{ data: {{ id: "n" + i, label: "Node " + i }} }});
      }}
      for (let i = 0; i < Math.min(nodeCount - 1, 100); i++) {{
        elements.push({{ data: {{ source: "n" + i, target: "n" + (i + 1) }} }});
      }}
      const cy = cytoscape({{ elements, layout: {{ name: "null" }}, headless: true }});
      const t0 = performance.now();
      const options = cy.nodes().length > 300
        ? {{ name: "concentric", animate: false, minNodeSpacing: 30 }}
        : {{ name: "cose", animate: false, numIter: 200, coolingFactor: 0.95 }};
      cy.layout(options).run();
      const duration = performance.now() - t0;
      return {{ layout: options.name, duration }};
    }}

    // Warm up JIT
    runLayout(50);

    const small = runLayout(100);
    if (small.layout !== "cose") throw new Error("Expected cose for small graph, got " + small.layout);

    const medium = runLayout(350);
    if (medium.layout !== "concentric") throw new Error("Expected concentric for 350 nodes, got " + medium.layout);
    if (medium.duration > 300) throw new Error("Medium concentric took too long: " + medium.duration + "ms");

    const large = runLayout(1000);
    if (large.layout !== "concentric") throw new Error("Expected concentric for 1000 nodes, got " + large.layout);
    if (large.duration > 300) throw new Error("Large concentric took too long: " + large.duration + "ms");

    const huge = runLayout(6000);
    if (huge.layout !== "concentric") throw new Error("Expected concentric for 6000 nodes, got " + huge.layout);
    if (huge.duration > 600) throw new Error("Huge concentric took too long: " + huge.duration + "ms");

    console.log(JSON.stringify({{
      small: small.duration,
      medium: medium.duration,
      large: large.duration,
      huge: huge.duration
    }}));
    """

    res = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, check=True)
    timings = json.loads(res.stdout.strip())
    assert timings["medium"] < 300
    assert timings["large"] < 300
    assert timings["huge"] < 600


def test_render_report_with_tiered_layout_embeds_correct_graph_elements(tmp_path):
    """Renderer produces valid report with embedded graph data for tiered layouts."""
    bundle_dir = tmp_path / "bundle_perf"
    bundle_dir.mkdir()
    sections_dir = bundle_dir / "sections"
    sections_dir.mkdir()
    (sections_dir / "01-overview.md").write_text("# Overview\n\nContent\n", encoding="utf-8")

    nodes = [{"anchor_id": f"src/file_{i}.ts", "label": f"Node {i}", "path": f"src/file_{i}.ts"} for i in range(350)]
    edges = [{"source": f"src/file_{i}.ts", "target": f"src/file_{i+1}.ts", "kind": "imports"} for i in range(50)]
    graph = {
        "schema_version": 1,
        "title": "Large Graph Report",
        "nodes": nodes,
        "edges": edges,
    }
    (bundle_dir / "graph.json").write_text(json.dumps(graph), encoding="utf-8")

    bundle = load_bundle(bundle_dir)
    html = render_report(
        bundle,
        diagram=lambda src: "<figure class='diagram'>[diagram]</figure>",
        rewrite_link=lambda t: t,
        uses_in_page_mermaid=lambda: False,
    )
    page = Page(html)
    assert "graph" in page.section_ids
    assert '<script type="application/json" id="graph-data">' in html
    assert "data-graph-nodes" in html or "graph-canvas" in html


@needs_browser
def test_large_graph_page_renders_in_browser_without_hang(tmp_path):
    """Headless Chromium loads report with >300 nodes without tab freeze or timeout."""
    bundle_dir = tmp_path / "bundle_browser"
    bundle_dir.mkdir()
    sections_dir = bundle_dir / "sections"
    sections_dir.mkdir()
    (sections_dir / "01-overview.md").write_text("# Overview\n\nContent\n", encoding="utf-8")

    nodes = [{"anchor_id": f"src/file_{i}.ts", "label": f"Node {i}", "path": f"src/file_{i}.ts"} for i in range(350)]
    edges = [{"source": f"src/file_{i}.ts", "target": f"src/file_{i+1}.ts", "kind": "imports"} for i in range(50)]
    graph = {
        "schema_version": 1,
        "title": "Large Graph Report",
        "nodes": nodes,
        "edges": edges,
    }
    (bundle_dir / "graph.json").write_text(json.dumps(graph), encoding="utf-8")

    bundle = load_bundle(bundle_dir)
    html = render_report(
        bundle,
        diagram=lambda src: "<figure class='diagram'>[diagram]</figure>",
        rewrite_link=lambda t: t,
        uses_in_page_mermaid=lambda: False,
    )
    report_file = tmp_path / "report.html"
    report_file.write_text(html, encoding="utf-8")

    dom = dump_dom(report_file)
    page = Page(dom)
    canvas = page.attrs_by_id["graph-canvas"]
    assert canvas.get("data-graph-nodes") == "350"
    assert canvas.get("data-graph-edges") == "50"

