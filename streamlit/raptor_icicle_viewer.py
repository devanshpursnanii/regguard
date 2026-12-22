"""Readable interactive RAPTOR hierarchy viewer using Plotly Icicle."""

import json
from functools import lru_cache
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st


def render_raptor_icicle(tree_path: Path) -> None:
    if not tree_path.exists():
        st.error(f"RAPTOR tree file not found: {tree_path}")
        return

    try:
        with tree_path.open("r", encoding="utf-8") as file:
            tree = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not load RAPTOR tree: {exc}")
        return

    raw_nodes = tree.get("nodes", [])
    if not raw_nodes:
        st.warning("No nodes found in the RAPTOR tree.")
        return

    nodes = {node["node_id"]: node for node in raw_nodes}
    children = {
        node_id: [
            child_id for child_id in node.get("child_ids", [])
            if child_id in nodes
        ]
        for node_id, node in nodes.items()
    }

    # Count descendant leaves so summary rectangles represent the amount
    # of original source material underneath each summary.
    @lru_cache(maxsize=None)
    def leaf_count(node_id):
        node = nodes[node_id]
        if node.get("node_type") == "leaf" or not children[node_id]:
            return 1
        return sum(leaf_count(child_id) for child_id in children[node_id])

    roots = [
        node_id for node_id, node in nodes.items()
        if not node.get("parent_id") or node["parent_id"] not in nodes
    ]

    # Use child_ids as the source of truth for the chart's hierarchy.
    # This also handles multiple roots and leaf nodes that were not clustered.
    ids, labels, parents, values, colors, customdata = [], [], [], [], [], []
    for node_id, node in nodes.items():
        parent_id = node.get("parent_id")
        if parent_id not in nodes:
            parent_id = ""

        is_leaf = node.get("node_type") == "leaf"
        short_name = (
            node.get("chunk_id") or node_id
            if is_leaf else node_id
        )
        section = node.get("section_title") or "Untitled section"

        ids.append(node_id)
        labels.append(short_name)
        parents.append(parent_id)
        values.append(leaf_count(node_id))
        colors.append(0 if is_leaf else int(node.get("level", 0)) + 1)
        customdata.append([
            node.get("node_type", "unknown"),
            node.get("level", 0),
            section,
            node.get("chunk_id") or "—",
            (node.get("text") or "")[:450],
        ])

    total_leaves = sum(
        leaf_count(root_id) for root_id in roots
    )
    summary_count = sum(
        node.get("node_type") == "summary" for node in raw_nodes
    )
    max_level = max(int(node.get("level", 0)) for node in raw_nodes)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total nodes", len(raw_nodes))
    m2.metric("Summary nodes", summary_count)
    m3.metric("Source chunks", total_leaves)
    m4.metric("Hierarchy levels", max_level + 1)

    depth = st.select_slider(
        "Visible hierarchy depth",
        options=list(range(1, max_level + 2)),
        value=max_level + 1,
        format_func=lambda value: f"Level {value - 1}",
        key="raptor_icicle_depth",
    )

    fig = go.Figure(go.Icicle(
        ids=ids,
        labels=labels,
        parents=parents,
        values=values,
        branchvalues="total",
        maxdepth=depth,
        sort=False,
        tiling={"orientation": "v", "pad": 3},
        marker={
            "colors": colors,
            "colorscale": [
                [0.0, "#8db6df"],
                [0.25, "#80b7a1"],
                [0.5, "#a99bd5"],
                [0.75, "#e0b879"],
                [1.0, "#d98f8f"],
            ],
            "showscale": False,
            "line": {"width": 1, "color": "white"},
        },
        customdata=customdata,
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Type: %{customdata[0]}<br>"
            "Level: %{customdata[1]}<br>"
            "Section: %{customdata[2]}<br>"
            "Chunk: %{customdata[3]}<br>"
            "Descendant chunks: %{value}<br>"
            "<br>%{customdata[4]}<extra></extra>"
        ),
        root={"color": "#f2f4f7"},
        textinfo="label",
    ))

    fig.update_layout(
        height=650,
        margin={"t": 12, "l": 8, "r": 8, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Arial", "size": 11},
        uniformtext={"minsize": 9, "mode": "hide"},
    )

    st.caption(
        "Each band represents a hierarchy level. Rectangle area is "
        "proportional to the number of original policy chunks beneath it. "
        "Click a summary to drill down; use the chart's breadcrumb to move back."
    )
    st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("Node Inspector")

    options = sorted(
        nodes,
        key=lambda node_id: (
            int(nodes[node_id].get("level", 0)),
            nodes[node_id].get("node_type", ""),
            node_id,
        ),
    )

    selected_id = st.selectbox(
        "Select a node to inspect",
        options=options,
        format_func=lambda node_id: (
            f"{node_id} · "
            f"{nodes[node_id].get('node_type', 'unknown')} · "
            f"{nodes[node_id].get('section_title') or 'Untitled section'}"
        ),
        key="raptor_icicle_selected_node",
    )

    selected = nodes[selected_id]
    left, right = st.columns(2)
    with left:
        st.write(f"**Node ID:** `{selected_id}`")
        st.write(f"**Type:** {selected.get('node_type', 'unknown')}")
        st.write(f"**Level:** {selected.get('level', 0)}")
        st.write(f"**Section:** {selected.get('section_title') or '—'}")
    with right:
        st.write(f"**Parent:** `{selected.get('parent_id') or 'None'}`")
        st.write(f"**Chunk ID:** `{selected.get('chunk_id') or '—'}`")
        st.write(f"**Children:** {len(children[selected_id])}")

    with st.expander("View full node content", expanded=True):
        st.write(selected.get("text") or "No text stored for this node.")

    child_ids = children[selected_id]
    if child_ids:
        with st.expander(f"View child nodes ({len(child_ids)})"):
            for child_id in child_ids:
                child = nodes[child_id]
                st.markdown(
                    f"- `{child_id}` — {child.get('node_type')} — "
                    f"{child.get('section_title') or 'Untitled section'}"
                )