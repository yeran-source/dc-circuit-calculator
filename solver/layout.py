"""根据节点位置生成简单电路示意图数据。"""

from __future__ import annotations

from .circuit import Circuit


def build_layout(circuit: Circuit, hint: dict | None = None) -> dict:
    nodes = circuit.nodes()
    positions = {}
    if hint and hint.get("nodes"):
        positions = {str(k): list(v) for k, v in hint["nodes"].items()}

    missing = [n for n in nodes if n not in positions]
    if missing:
        auto = _auto_positions(circuit)
        for node in missing:
            positions[node] = auto[node]

    wires = []
    for element in circuit.elements:
        x1, y1 = positions[element.n1]
        x2, y2 = positions[element.n2]
        wires.append(
            {
                "name": element.name,
                "kind": element.kind,
                "n1": element.n1,
                "n2": element.n2,
                "value": element.value,
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
            }
        )
    return {"nodes": positions, "elements": wires, "ground": circuit.ground}


def _auto_positions(circuit: Circuit) -> dict[str, list[float]]:
    """按到地的距离分层摆放节点。"""
    nodes = circuit.nodes()
    adj = {n: set() for n in nodes}
    for element in circuit.elements:
        adj[element.n1].add(element.n2)
        adj[element.n2].add(element.n1)

    level = {circuit.ground: 0}
    queue = [circuit.ground]
    while queue:
        current = queue.pop(0)
        for nei in sorted(adj[current]):
            if nei not in level:
                level[nei] = level[current] + 1
                queue.append(nei)

    layers: dict[int, list[str]] = {}
    for node in nodes:
        layers.setdefault(level.get(node, 1), []).append(node)

    max_level = max(layers) if layers else 0
    positions = {}
    width = 520
    top = 70
    bottom = 280
    for lv, members in layers.items():
        y = bottom - (bottom - top) * (lv / max(max_level, 1))
        count = len(members)
        for i, node in enumerate(members):
            x = width * (i + 1) / (count + 1)
            positions[node] = [x, y]
    return positions
