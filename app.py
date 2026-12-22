import networkx as nx
import pandas as pd
import plotly.graph_objects as go


def build_money_trail_figure(ledger_df: pd.DataFrame) -> go.Figure:
    """Build a directed money-trail graph showing accounts, IFSC codes, amounts, and balances."""
    graph = nx.DiGraph()

    for _, row in ledger_df.iterrows():
        src_node = f"{row['from_account']}\n({row['from_ifsc']})"
        dst_node = f"{row['to_account']}\n({row['to_ifsc']})"
        amt = float(row.get("amount", 0.0))
        bal_after = float(row.get("balance_after", 0.0))
        flag = str(row.get("cashout_or_movement_flag", ""))

        graph.add_node(src_node, account=row["from_account"], ifsc=row["from_ifsc"])
        graph.add_node(dst_node, account=row["to_account"], ifsc=row["to_ifsc"], balance_after=bal_after)
        graph.add_edge(
            src_node,
            dst_node,
            label=f"{amt:,.2f} | Rem: {bal_after:,.2f}",
            flag=flag,
        )

    pos = nx.spring_layout(graph, seed=42) if len(graph.nodes) > 0 else {}

    edge_x, edge_y, edge_hover = [], [], []
    for u, v, data in graph.edges(data=True):
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
        edge_hover.append(f"{u.replace(chr(10), ' ')} -> {v.replace(chr(10), ' ')} | {data['label']} | {data['flag']}")

    edge_trace = go.Scatter(
        x=edge_x,
        y=edge_y,
        mode="lines",
        line=dict(width=2, color="#64748B"),
        hoverinfo="none",
    )

    node_x, node_y, node_text, node_labels = [], [], [], []
    for node, data in graph.nodes(data=True):
        x, y = pos[node]
        node_x.append(x)
        node_y.append(y)
        node_labels.append(node)
        bal_info = f" | Latest Bal: {data['balance_after']:,.2f}" if "balance_after" in data else ""
        node_text.append(f"{node.replace(chr(10), ' ')}{bal_info}")

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=node_labels,
        textposition="top center",
        hovertext=node_text,
        hoverinfo="text",
        marker=dict(size=18, color="#0F766E", line=dict(width=2, color="#FFFFFF")),
    )

    fig = go.Figure(data=[edge_trace, node_trace])
    fig.update_layout(
        title="Money Trail Flow (Account, IFSC, Transfer & Remaining Balance)",
        showlegend=False,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        margin=dict(l=20, r=20, t=45, b=20),
        height=380,
    )
    return fig
    import pandas as pd
import plotly.graph_objects as go


def build_pins_map_figure(pins_df: pd.DataFrame) -> go.Figure:
    """Plot recorded coordinate pins on a Plotly map."""
    work = pins_df.copy()
    work["lat"] = pd.to_numeric(work["lat"], errors="coerce")
    work["lon"] = pd.to_numeric(work["lon"], errors="coerce")
    work = work.dropna(subset=["lat", "lon"])

    fig = go.Figure(
        go.Scattermap(
            lat=work["lat"],
            lon=work["lon"],
            mode="markers+lines+text",
            text=work.get("label", [f"Pin {i + 1}" for i in range(len(work))]),
            textposition="top right",
            marker=dict(size=11, color="#DC2626"),
            line=dict(width=2, color="#2563EB"),
        )
    )
    center_lat = float(work["lat"].mean()) if not work.empty else 28.6139
    center_lon = float(work["lon"].mean()) if not work.empty else 77.2090
    fig.update_layout(
        map=dict(style="open-street-map", center=dict(lat=center_lat, lon=center_lon), zoom=9),
        margin=dict(l=10, r=10, t=35, b=10),
        height=360,
        title="Recorded Location Pins & Hop Path",
    )
    return fig
