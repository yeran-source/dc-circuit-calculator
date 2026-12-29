"""用 KCL 复查支路电流，便于学生核对作业。"""

from __future__ import annotations

from .circuit import Circuit, format_number


def kcl_residuals(circuit: Circuit, currents: dict[str, float]) -> list[dict]:
    rows = []
    for node in circuit.nodes():
        if node == circuit.ground:
            continue
        leaving = 0.0
        for element in circuit.elements:
            if element.n1 == node:
                leaving += currents[element.name]
            elif element.n2 == node:
                leaving -= currents[element.name]
        rows.append(
            {
                "node": node,
                "leaving": leaving,
                "ok": abs(leaving) < 1e-7,
                "text": f"节点 {node}：流出电流代数和 = {format_number(leaving)} A"
                + ("  （满足 KCL）" if abs(leaving) < 1e-7 else "  （不满足 KCL）"),
            }
        )
    return rows
