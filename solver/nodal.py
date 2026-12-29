"""节点分析法（含超节点）。

步骤与电路教材一致：
1. 选参考节点 0，其余节点电位作为未知量。
2. 与地直接或经电压源相连、因而电位已知的节点，不再列 KCL。
3. 普通节点列 KCL；电压源跨接在两个未知节点之间时，改列超节点 KCL，并补上电压源约束。
4. 解出节点电压后，再用欧姆定律和 KCL 求各支路电流。
"""

from __future__ import annotations

from .circuit import Circuit, CircuitError, Element, format_number
from .format_eq import format_equation, join_terms
from .linalg import solve_linear_system


def solve_nodal(circuit: Circuit) -> dict:
    circuit.validate()
    ground = circuit.ground
    nodes = circuit.nodes()
    non_ground = [n for n in nodes if n != ground]

    known = _propagate_known_voltages(circuit)
    unknown_nodes = [n for n in non_ground if n not in known]
    groups = _supernode_groups(circuit, unknown_nodes)

    equations: list[dict] = []
    display_equations: list[str] = []
    notes: list[str] = []

    notes.append(f"参考节点：节点 {ground}，电位 V{ground} = 0 V。")
    if known:
        known_text = "，".join(
            f"V{n} = {format_number(v)} V" for n, v in sorted(known.items(), key=lambda kv: kv[0]) if n != ground
        )
        if known_text:
            notes.append("由电压源直接确定的节点电压：" + known_text + "。")
    if not unknown_nodes:
        notes.append("所有节点电压都已由电压源确定，不必再解方程组。")

    var_index = {name: i for i, name in enumerate(unknown_nodes)}

    for group in groups:
        if len(group) == 1:
            node = group[0]
            coeffs, rhs, text = _kcl_for_nodes(circuit, {node}, known, var_index)
            equations.append({"coeffs": coeffs, "rhs": rhs, "kind": "kcl"})
            display_equations.append(f"节点 {node} 的 KCL：{text}")
        else:
            names = "、".join(group)
            notes.append(
                f"超节点：节点 {names} 之间接有电压源，把它们看成一个封闭面来列 KCL。"
            )
            coeffs, rhs, text = _kcl_for_nodes(circuit, set(group), known, var_index)
            equations.append({"coeffs": coeffs, "rhs": rhs, "kind": "supernode"})
            display_equations.append(f"超节点（{names}）的 KCL：{text}")

            for source in circuit.voltage_sources():
                if source.n1 in group and source.n2 in group:
                    constraint = _voltage_constraint(source, known, var_index)
                    equations.append(constraint)
                    display_equations.append(
                        f"电压源 {source.name} 约束：V{source.n1} - V{source.n2} = {format_number(source.value)}"
                    )

    if len(equations) != len(unknown_nodes):
        raise CircuitError(
            "节点方程数目与未知量数目不一致。请检查电压源连接是否形成了无法处理的约束。"
        )

    matrix = []
    rhs = []
    symbols = [f"V{n}" for n in unknown_nodes]
    for eq in equations:
        row = [0.0] * len(unknown_nodes)
        for node, coeff in eq["coeffs"].items():
            row[var_index[node]] = coeff
        matrix.append(row)
        rhs.append(eq["rhs"])

    solution = solve_linear_system(matrix, rhs) if unknown_nodes else []
    voltages = {ground: 0.0}
    voltages.update(known)
    for node, value in zip(unknown_nodes, solution):
        voltages[node] = value

    branch_currents = _branch_currents_from_voltages(circuit, voltages)

    matrix_lines = _format_matrix(symbols, matrix, rhs, solution)

    steps = [
        {"title": "1. 确定未知量与已知量", "lines": notes},
        {"title": "2. 列出节点方程", "lines": display_equations or ["（无需求解的节点方程）"]},
        {"title": "3. 整理成矩阵并求解", "lines": matrix_lines},
        {
            "title": "4. 节点电压",
            "lines": [
                f"V{node} = {format_number(voltages[node])} V"
                for node in nodes
            ],
        },
        {
            "title": "5. 支路电流（正方向：从节点 n1 流向节点 n2）",
            "lines": [
                f"I({e.name}) = {format_number(branch_currents[e.name])} A"
                f"    [{e.n1} → {e.n2}]"
                for e in circuit.elements
            ],
        },
    ]

    return {
        "method": "nodal",
        "method_name": "节点分析法",
        "voltages": voltages,
        "currents": branch_currents,
        "unknowns": symbols,
        "equations": display_equations,
        "matrix": {"variables": symbols, "A": matrix, "b": rhs, "x": solution},
        "steps": steps,
        "notes": notes,
    }


def _propagate_known_voltages(circuit: Circuit) -> dict[str, float]:
    known = {circuit.ground: 0.0}
    pending = list(circuit.voltage_sources())
    progressed = True
    while pending and progressed:
        progressed = False
        leftover = []
        for source in pending:
            if source.n1 in known and source.n2 not in known:
                known[source.n2] = known[source.n1] - source.value
                progressed = True
            elif source.n2 in known and source.n1 not in known:
                known[source.n1] = known[source.n2] + source.value
                progressed = True
            elif source.n1 in known and source.n2 in known:
                if abs((known[source.n1] - known[source.n2]) - source.value) > 1e-9:
                    raise CircuitError(
                        f"电压源 {source.name} 与已确定的节点电压矛盾。"
                    )
                progressed = True
            else:
                leftover.append(source)
        pending = leftover
    return known


def _supernode_groups(circuit: Circuit, unknown_nodes: list[str]) -> list[list[str]]:
    parent = {node: node for node in unknown_nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    unknown_set = set(unknown_nodes)
    for source in circuit.voltage_sources():
        if source.n1 in unknown_set and source.n2 in unknown_set:
            union(source.n1, source.n2)

    buckets: dict[str, list[str]] = {}
    for node in unknown_nodes:
        buckets.setdefault(find(node), []).append(node)
    groups = [sorted(members, key=lambda n: (len(n), n)) for members in buckets.values()]
    groups.sort(key=lambda g: g[0])
    return groups


def _kcl_for_nodes(
    circuit: Circuit,
    group: set[str],
    known: dict[str, float],
    var_index: dict[str, int],
) -> tuple[dict[str, float], float, str]:
    """对一组节点写“流出电流之和 = 0”，并把已知电压移到右边。"""
    coeffs = {node: 0.0 for node in var_index}
    rhs = 0.0
    terms: list[str] = []

    def add_voltage_term(node: str, conductance: float) -> None:
        nonlocal rhs
        if node in known:
            rhs -= conductance * known[node]
        elif node in var_index:
            coeffs[node] += conductance
        # 地节点电位为 0，无需处理

    for element in circuit.elements:
        n1_in = element.n1 in group
        n2_in = element.n2 in group
        if n1_in == n2_in:
            continue  # 组内元件或与本组无关

        if element.kind == "R":
            g = 1.0 / element.value
            if n1_in:
                # 流出：(V_n1 - V_n2)/R
                add_voltage_term(element.n1, g)
                add_voltage_term(element.n2, -g)
                terms.append(_conductance_term(element, known, outgoing_from=element.n1))
            else:
                add_voltage_term(element.n2, g)
                add_voltage_term(element.n1, -g)
                terms.append(_conductance_term(element, known, outgoing_from=element.n2))
        elif element.kind == "I":
            # 电流从 n1 流向 n2
            if n1_in:
                rhs -= element.value  # 流出 +I，移到右边变成 -I
                terms.append(format_number(element.value))
            else:
                rhs += element.value
                terms.append(f"-{format_number(element.value)}")
        elif element.kind == "V":
            # 电压源电流在超节点 KCL 中不出现；若电压源连到已知节点，
            # 该节点电压本应已被标为 known，不会进入 unknown group。
            raise CircuitError(
                f"电压源 {element.name} 的处理出现异常，请检查节点编号。"
            )

    # 清理接近 0 的系数
    for node in list(coeffs):
        if abs(coeffs[node]) < 1e-15:
            coeffs[node] = 0.0

    left = join_terms(terms) if terms else "0"
    text = f"{left} = 0"
    return coeffs, rhs, text


def _conductance_term(element: Element, known: dict[str, float], outgoing_from: str) -> str:
    other = element.other(outgoing_from)
    r = format_number(element.value)
    left = _potential_symbol(outgoing_from, known)
    right = _potential_symbol(other, known)
    if right == "0":
        return f"{left}/{r}"
    return f"({left} - {right})/{r}"


def _potential_symbol(node: str, known: dict[str, float]) -> str:
    if node in known:
        return format_number(known[node])
    return f"V{node}"


def _voltage_constraint(
    source: Element, known: dict[str, float], var_index: dict[str, int]
) -> dict:
    coeffs = {node: 0.0 for node in var_index}
    rhs = source.value
    if source.n1 in var_index:
        coeffs[source.n1] += 1.0
    elif source.n1 in known:
        rhs -= known[source.n1]
    if source.n2 in var_index:
        coeffs[source.n2] -= 1.0
    elif source.n2 in known:
        rhs += known[source.n2]
    return {"coeffs": coeffs, "rhs": rhs, "kind": "constraint"}


def _branch_currents_from_voltages(circuit: Circuit, voltages: dict[str, float]) -> dict[str, float]:
    currents: dict[str, float] = {}
    for element in circuit.resistors():
        currents[element.name] = (voltages[element.n1] - voltages[element.n2]) / element.value
    for element in circuit.current_sources():
        currents[element.name] = element.value

    # 电压源电流：对每个非参考节点列 KCL，电压源电流作为未知量。
    vs_list = circuit.voltage_sources()
    if not vs_list:
        return currents

    non_ground = [n for n in circuit.nodes() if n != circuit.ground]
    # 关联：离开节点为正
    matrix = []
    rhs = []
    for node in non_ground:
        row = [0.0] * len(vs_list)
        leaving_known = 0.0
        for element in circuit.elements:
            if element.n1 != node and element.n2 != node:
                continue
            sign = 1.0 if element.n1 == node else -1.0
            if element.kind in {"R", "I"}:
                leaving_known += sign * currents[element.name]
            else:
                idx = vs_list.index(element)
                row[idx] += sign
        matrix.append(row)
        rhs.append(-leaving_known)

    vs_currents = _solve_possibly_rectangular(matrix, rhs, [s.name for s in vs_list])
    for source, value in zip(vs_list, vs_currents):
        currents[source.name] = value
    return currents


def _solve_possibly_rectangular(
    matrix: list[list[float]], rhs: list[float], names: list[str]
) -> list[float]:
    """用高斯消元求解电压源电流。方程数通常多于未知量，需检查相容。"""
    if not names:
        return []
    rows = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    n_vars = len(names)
    used = [-1] * n_vars
    rank = 0
    for col in range(n_vars):
        pivot = None
        best = 1e-12
        for r in range(rank, len(rows)):
            if abs(rows[r][col]) > best:
                best = abs(rows[r][col])
                pivot = r
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        piv = rows[rank][col]
        for j in range(col, n_vars + 1):
            rows[rank][j] /= piv
        for r in range(len(rows)):
            if r == rank:
                continue
            factor = rows[r][col]
            if abs(factor) < 1e-18:
                continue
            for j in range(col, n_vars + 1):
                rows[r][j] -= factor * rows[rank][j]
        used[col] = rank
        rank += 1

    for r in range(len(rows)):
        if all(abs(rows[r][c]) < 1e-9 for c in range(n_vars)) and abs(rows[r][n_vars]) > 1e-7:
            raise CircuitError("由节点电压回代支路电流时 KCL 不相容，请检查电路。")

    if any(u < 0 for u in used):
        raise CircuitError("电压源电流无法唯一确定。请检查是否存在电压源回路。")

    return [rows[used[c]][n_vars] for c in range(n_vars)]


def _format_matrix(
    symbols: list[str],
    matrix: list[list[float]],
    rhs: list[float],
    solution: list[float],
) -> list[str]:
    if not symbols:
        return ["没有未知节点电压，无需列矩阵。"]
    lines = ["未知量：" + "，".join(symbols), "系数矩阵方程："]
    for i, row in enumerate(matrix):
        coeffs = {symbols[j]: row[j] for j in range(len(symbols))}
        lines.append(f"  ({i + 1}) {format_equation(coeffs, rhs[i])}")
    lines.append("解得：")
    for symbol, value in zip(symbols, solution):
        lines.append(f"  {symbol} = {format_number(value)} V")
    return lines
