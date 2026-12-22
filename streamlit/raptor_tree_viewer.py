"""Interactive RAPTOR hierarchy viewer for Streamlit.

Reads the persisted tree created by scripts/build_raptor_index.py:
data/processed/raptor_tree.json
"""

import html
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


def render_raptor_tree(tree_path: Path, height: int = 820) -> None:
    """Render the actual RAPTOR tree with clickable node details."""

    if not tree_path.exists():
        st.error(f"RAPTOR tree file not found: {tree_path}")
        st.info("Build the RAPTOR index first so raptor_tree.json is generated.")
        return

    try:
        with tree_path.open("r", encoding="utf-8") as file:
            tree = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not load RAPTOR tree: {exc}")
        return

    nodes = tree.get("nodes", [])
    if not nodes:
        st.warning("The RAPTOR tree contains no nodes.")
        return

    node_by_id = {node["node_id"]: node for node in nodes}
    max_level = max(int(node.get("level", 0)) for node in nodes)
    leaves = sum(node.get("node_type") == "leaf" for node in nodes)
    summaries = sum(node.get("node_type") == "summary" for node in nodes)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total nodes", len(nodes))
    c2.metric("Summary nodes", summaries)
    c3.metric("Original chunks", leaves)

    selected_level = st.selectbox(
        "Show hierarchy through level",
        options=list(range(max_level + 1)),
        index=max_level,
        format_func=lambda level: (
            "All levels" if level == max_level
            else f"Level 0 to {level}"
        ),
        key="raptor_tree_level",
    )

    # Keep a node only if it is within the chosen level. Edges are
    # reconstructed from the persisted parent_id relationships.
    visible_nodes = [
        node for node in nodes
        if int(node.get("level", 0)) <= selected_level
    ]
    visible_ids = {node["node_id"] for node in visible_nodes}

    graph_nodes = []
    for node in visible_nodes:
        is_leaf = node.get("node_type") == "leaf"
        title = node.get("section_title") or (
            node.get("chunk_id") or node["node_id"]
        )
        label = (
            f"LEAF\\n{node.get('chunk_id') or node['node_id']}"
            if is_leaf
            else f"L{node.get('level', 0)} SUMMARY\\n{node['node_id']}"
        )
        graph_nodes.append({
            "id": node["node_id"],
            "label": label,
            "title": title,
            "level": int(node.get("level", 0)),
            "type": node.get("node_type", "unknown"),
            "section": title,
            "chunk_id": node.get("chunk_id"),
            "parent_id": node.get("parent_id"),
            "child_ids": node.get("child_ids", []),
            "text": node.get("text", ""),
        })

    edges = []
    for node in visible_nodes:
        parent_id = node.get("parent_id")
        if parent_id and parent_id in visible_ids:
            edges.append({
                "from": parent_id,
                "to": node["node_id"],
                "arrows": "to",
            })

    payload = json.dumps(
        {"nodes": graph_nodes, "edges": edges},
        ensure_ascii=False,
    ).replace("</", "<\\/")

    page = r"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<script src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
<style>
html, body { margin:0; padding:0; font-family:Arial,sans-serif; color:#20242b; }
#layout { display:flex; width:100%; height:__HEIGHT__px; gap:12px; }
#network { flex: 1 1 72%; min-width:0; height:100%; border:1px solid #e3e6eb;
           border-radius:10px; background:#fbfcfe; }
#details { flex: 0 0 27%; overflow:auto; box-sizing:border-box; padding:14px;
           border:1px solid #e3e6eb; border-radius:10px; background:#fff; }
#details h3 { margin:0 0 10px; font-size:16px; }
.meta { font-size:12px; color:#5e6672; line-height:1.6; margin-bottom:12px; }
#content { white-space:pre-wrap; overflow-wrap:anywhere; font-size:12px;
           line-height:1.55; max-height:__CONTENT_HEIGHT__px; overflow:auto; }
.hint { color:#687181; font-size:13px; line-height:1.5; }
.legend { font-size:12px; color:#596273; margin:0 0 8px; }
</style>
</head>
<body>
<div class="legend">Click a node to inspect its properties and full text. Drag to reposition; scroll to zoom.</div>
<div id="layout">
  <div id="network"></div>
  <aside id="details">
    <h3>Node details</h3>
    <div class="hint">Select any summary or leaf node in the tree.</div>
  </aside>
</div>
<script>
const data = __PAYLOAD__;
const nodes = new vis.DataSet(data.nodes.map(n => ({
  id:n.id, label:n.label, title:n.title,
  level:n.level,
  shape:"box",
  margin:10,
  font:{face:"Arial", size:12, multi:true},
  color: n.type === "leaf"
    ? {background:"#e8f1fb", border:"#6c91bd", highlight:{background:"#d6e8fb",border:"#315f91"}}
    : {background:"#e8f4ed", border:"#5b9872", highlight:{background:"#d4ebdc",border:"#286b45"}}
})));
const edges = new vis.DataSet(data.edges);
const network = new vis.Network(
  document.getElementById("network"),
  {nodes, edges},
  {
    layout:{hierarchical:{direction:"UD",sortMethod:"directed",levelSeparation:115,
                          nodeSpacing:150,treeSpacing:190}},
    physics:false,
    interaction:{hover:true, navigationButtons:true, keyboard:true},
    edges:{color:{color:"#a7b0bc"}, smooth:{type:"cubicBezier",forceDirection:"vertical",roundness:0.4}},
  }
);
const byId = Object.fromEntries(data.nodes.map(n => [n.id,n]));
network.on("click", function(params) {
  const panel = document.getElementById("details");
  if (!params.nodes.length) {
    panel.innerHTML = '<h3>Node details</h3><div class="hint">Select a node.</div>';
    return;
  }
  const n = byId[params.nodes[0]];
  const safe = value => String(value ?? "—")
    .replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;");
  panel.innerHTML = `
    <h3>${safe(n.id)}</h3>
    <div class="meta">
      <b>Type:</b> ${safe(n.type)}<br>
      <b>Level:</b> ${safe(n.level)}<br>
      <b>Section:</b> ${safe(n.section)}<br>
      <b>Chunk ID:</b> ${safe(n.chunk_id)}<br>
      <b>Parent:</b> ${safe(n.parent_id)}<br>
      <b>Children:</b> ${safe((n.child_ids || []).join(", ") || "None")}
    </div>
    <h3>Node content</h3>
    <div id="content">${safe(n.text)}</div>`;
});
network.fit({animation:{duration:500}});
</script>
</body>
</html>
"""
    page = (
        page.replace("__HEIGHT__", str(height))
        .replace("__CONTENT_HEIGHT__", str(height - 210))
        .replace("__PAYLOAD__", payload)
    )
    components.html(page, height=height + 45, scrolling=True)