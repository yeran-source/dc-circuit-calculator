"""网孔分析法（含电流源引起的超网孔）。

对常见平面电路，程序会自动找出一组网孔：
1. 枚举简单回路，优先选取较短的回路；
2. 用回路空间的线性无关性，选出 E - N + 1 个网孔；
3. 每个网孔设定一个网孔电流；
4. 电流源若只属于一个网孔，则该网孔电流已知；
5. 电流源若为两个网孔共有，则这两个网孔合成超网孔，并补充电流源约束；
6. 解出网孔电流后，支路电流等于流过该支路的网孔电流代数和，再回代节点电压。
"""

from __future__ import annotations

from collections import defaultdict

from .circuit import Circuit, CircuitError, Element, format_number, _node_sort_key
from .format_eq import join_terms
from .linalg import matrix_rank_gf2, solve_linear_system


def solve_mesh(circuit: Circuit) -> dict:
    circuit.validate()
    meshes = find_meshes(circuit)
    if not meshes:
        raise CircuitError("没有找到网孔。网孔分析法适用于至少含有一个回路的电路。")

    m = len(meshes)
    notes = [
        f"共找到 {m} 个网孔。网孔电流正方向取各网孔列出的绕行方向。",
        "支路电流正方向仍取从元件的节点 n1 流向节点 n2。",
    ]
    mesh_lines = []
    for mesh in meshes:
        path = " → ".join(mesh["nodes"])
        mesh_lines.append(f"网孔 {mesh['id']}：{path}，网孔电流记为 Im{mesh['id']}")
    notes.extend(mesh_lines)

    membership = _current_source_membership(circuit, meshes)
    known_mesh: dict[int, float] = {}
    constraints: list[dict] = []
    supernodes_mesh: list[list[int]] = []  # 实际是超网孔分组

    parent = {mesh["id"]: mesh["id"] for mesh in meshes}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    display_equations: list[str] = []

    for source in circuit.current_sources():
        owners = membership[source.name]
        if len(owners) == 0:
            raise CircuitError(
                f"电流源 {source.name} 不在任何网孔中，无法用网孔分析法处理。"
            )
        if len(owners) == 1:
            mesh_id, sign = owners[0]
            # sign = +1 表示该网孔绕行方向与电流源 n1→n2 一致
            value = source.value * sign
            if mesh_id in known_mesh and abs(known_mesh[mesh_id] - value) > 1e-9:
                raise CircuitError(
                    f"网孔 {mesh_id} 上的电流源约束互相矛盾。"
                )
            known_mesh[mesh_id] = value
            notes.append(
                f"电流源 {source.name} 只属于网孔 {mesh_id}，"
                f"因此 Im{mesh_id} = {format_number(value)} A。"
            )
            display_equations.append(
                f"电流源 {source.name}：Im{mesh_id} = {format_number(value)}"
            )
        elif len(owners) == 2:
            (m1, s1), (m2, s2) = owners
            union(m1, m2)
            # s1*Im1 + s2*Im2 = I_source
            constraints.append(
                {
                    "source": source,
                    "terms": {m1: float(s1), m2: float(s2)},
                    "rhs": source.value,
                }
            )
            left = join_terms(
                [
                    _mesh_term(s1, m1),
                    _mesh_term(s2, m2),
                ]
            )
            display_equations.append(
                f"电流源 {source.name} 约束：{left} = {format_number(source.value)}"
            )
            notes.append(
                f"电流源 {source.name} 为网孔 {m1} 与网孔 {m2} 共有，这两个网孔组成超网孔。"
            )
        else:
            raise CircuitError(
                f"电流源 {source.name} 同时属于 {len(owners)} 个网孔，"
                "超出了普通平面电路超网孔的处理范围。请检查电路是否交叉。"
            )

    groups: dict[int, list[int]] = defaultdict(list)
    for mesh in meshes:
        groups[find(mesh["id"])].append(mesh["id"])

    kvl_equations: list[dict] = []
    for root, member_ids in groups.items():
        member_ids = sorted(member_ids)
        unknown_members = [mid for mid in member_ids if mid not in known_mesh]
        if not unknown_members:
            continue
        if len(member_ids) == 1:
            mesh = meshes[member_ids[0] - 1]
            eq = _kvl_for_cycle(circuit, meshes, mesh["nodes"], mesh["edges"], known_mesh)
            kvl_equations.append(eq)
            display_equations.append(f"网孔 {mesh['id']} 的 KVL：{eq['text']}")
        else:
            supernodes_mesh.append(member_ids)
            cycle_nodes, cycle_edges = _outer_cycle(meshes, member_ids)
            eq = _kvl_for_cycle(circuit, meshes, cycle_nodes, cycle_edges, known_mesh)
            kvl_equations.append(eq)
            names = "、".join(str(i) for i in member_ids)
            display_equations.append(f"超网孔（网孔 {names}）的 KVL：{eq['text']}")

    # 组装方程组：未知量为全部网孔电流
    equations: list[tuple[list[float], float]] = []
    for mid, value in known_mesh.items():
        row = [0.0] * m
        row[mid - 1] = 1.0
        equations.append((row, value))
    for item in constraints:
        row = [0.0] * m
        for mid, coeff in item["terms"].items():
            row[mid - 1] += coeff
        equations.append((row, item["rhs"]))
    for eq in kvl_equations:
        equations.append((eq["row"], eq["rhs"]))

    if len(equations) != m:
        raise CircuitError(
            f"网孔方程数目（{len(equations)}）与网孔电流数目（{m}）不一致，无法求解。"
        )

    matrix = [row for row, _ in equations]
    rhs = [b for _, b in equations]
    solution = solve_linear_system(matrix, rhs)
    mesh_currents = {i + 1: solution[i] for i in range(m)}

    branch_currents = _branch_currents_from_meshes(circuit, meshes, mesh_currents)
    voltages = _voltages_from_branches(circuit, branch_currents)

    steps = [
        {"title": "1. 选取网孔与网孔电流", "lines": notes},
        {"title": "2. 列出网孔方程", "lines": display_equations},
        {
            "title": "3. 网孔电流",
            "lines": [
                f"Im{mid} = {format_number(mesh_currents[mid])} A" for mid in range(1, m + 1)
            ],
        },
        {
            "title": "4. 支路电流（正方向：从节点 n1 流向节点 n2）",
            "lines": [
                f"I({e.name}) = {format_number(branch_currents[e.name])} A"
                f"    [{e.n1} → {e.n2}]"
                for e in circuit.elements
            ],
        },
        {
            "title": "5. 由支路电流回代节点电压",
            "lines": [
                f"V{node} = {format_number(voltages[node])} V" for node in circuit.nodes()
            ],
        },
    ]

    return {
        "method": "mesh",
        "method_name": "网孔分析法",
        "voltages": voltages,
        "currents": branch_currents,
        "mesh_currents": mesh_currents,
        "meshes": [
            {"id": mesh["id"], "nodes": mesh["nodes"], "elements": mesh["element_names"]}
            for mesh in meshes
        ],
        "equations": display_equations,
        "steps": steps,
        "notes": notes,
        "matrix": {
            "variables": [f"Im{i}" for i in range(1, m + 1)],
            "A": matrix,
            "b": rhs,
            "x": solution,
        },
    }


def find_meshes(circuit: Circuit) -> list[dict]:
    edges = circuit.elements
    nodes = circuit.nodes()
    e_count = len(edges)
    n_count = len(nodes)
    target = e_count - n_count + 1  # 连通图
    if target <= 0:
        return []
    if e_count > 18:
        raise CircuitError("元件数量较多，当前教学版网孔搜索最多支持 18 条支路。")

    cycles = _enumerate_simple_cycles(nodes, edges)
    cycles.sort(key=lambda c: (len(c["edges"]), c["nodes"]))

    chosen: list[dict] = []
    vectors: list[int] = []
    for cycle in cycles:
        vec = 0
        for ei in cycle["edges"]:
            vec |= 1 << ei
        new_rank = matrix_rank_gf2(vectors + [vec], e_count)
        if new_rank > len(vectors):
            chosen.append(cycle)
            vectors.append(vec)
        if len(chosen) == target:
            break

    if len(chosen) != target:
        raise CircuitError(
            "未能找到完整的一组独立网孔。请确认电路是连通的平面电路，且画法没有交叉。"
        )

    meshes = []
    for i, cycle in enumerate(chosen, start=1):
        meshes.append(
            {
                "id": i,
                "nodes": cycle["nodes"],
                "edges": cycle["edges"],
                "element_names": [edges[ei].name for ei in cycle["edges"]],
            }
        )
    return meshes


def _enumerate_simple_cycles(nodes: list[str], edges: list[Element]) -> list[dict]:
    adj: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for i, element in enumerate(edges):
        adj[element.n1].append((element.n2, i))
        adj[element.n2].append((element.n1, i))

    node_rank = {name: i for i, name in enumerate(sorted(nodes, key=_node_sort_key))}
    cycles: list[dict] = []
    seen: set[frozenset[int]] = set()

    def dfs(start: str, current: str, path_nodes: list[str], path_edges: list[int]) -> None:
        for neighbor, edge_index in adj[current]:
            if edge_index in path_edges:
                continue
            if neighbor == start and len(path_edges) >= 1:
                cycle_edges = path_edges + [edge_index]
                if len(cycle_edges) < 2:
                    continue
                key = frozenset(cycle_edges)
                if key in seen:
                    continue
                # 只保留“最小编号节点作为起点、且第二节点编号较小”的方向，避免重复
                cycle_nodes = path_nodes + [start]
                if not _is_canonical_cycle(cycle_nodes, node_rank):
                    continue
                seen.add(key)
                cycles.append({"nodes": cycle_nodes, "edges": cycle_edges})
                continue
            if neighbor in path_nodes:
                continue
            if node_rank[neighbor] < node_rank[start]:
                continue
            path_nodes.append(neighbor)
            path_edges.append(edge_index)
            dfs(start, neighbor, path_nodes, path_edges)
            path_edges.pop()
            path_nodes.pop()

    for start in nodes:
        dfs(start, start, [start], [])
    return cycles


def _is_canonical_cycle(cycle_nodes: list[str], node_rank: dict[str, int]) -> bool:
    body = cycle_nodes[:-1]
    if not body:
        return False
    start = body[0]
    if any(node_rank[n] < node_rank[start] for n in body):
        return False
    if len(body) == 1:
        return False
    # 两条并联支路构成的 2 回路：起点已是较小节点即可
    if len(body) == 2:
        return True
    # 方向：让第二个节点的编号小于最后一个节点
    return node_rank[body[1]] < node_rank[body[-1]]


def _current_source_membership(circuit: Circuit, meshes: list[dict]) -> dict[str, list[tuple[int, int]]]:
    name_to_index = {e.name: i for i, e in enumerate(circuit.elements)}
    result: dict[str, list[tuple[int, int]]] = {s.name: [] for s in circuit.current_sources()}
    for mesh in meshes:
        nodes = mesh["nodes"]
        for i, edge_index in enumerate(mesh["edges"]):
            element = circuit.elements[edge_index]
            if element.kind != "I":
                continue
            a, b = nodes[i], nodes[i + 1]
            sign = 1 if (a == element.n1 and b == element.n2) else -1
            result[element.name].append((mesh["id"], sign))
    _ = name_to_index
    return result


def _kvl_for_cycle(
    circuit: Circuit,
    meshes: list[dict],
    cycle_nodes: list[str],
    cycle_edges: list[int],
    known_mesh: dict[int, float],
) -> dict:
    m = len(meshes)
    row = [0.0] * m
    rhs = 0.0
    terms: list[str] = []

    for i, edge_index in enumerate(cycle_edges):
        element = circuit.elements[edge_index]
        a, b = cycle_nodes[i], cycle_nodes[i + 1]
        traverse_n1_to_n2 = a == element.n1 and b == element.n2

        if element.kind == "V":
            drop = element.value if traverse_n1_to_n2 else -element.value
            rhs -= drop
            terms.append(format_number(drop) if drop >= 0 else f"-{format_number(-drop)}")
        elif element.kind == "R":
            expr_parts = []
            # 支路电流 I = sum sign_mesh * Im，sign 相对 n1→n2
            along = []
            for mesh in meshes:
                sign_n1n2 = _mesh_sign_on_edge(mesh, edge_index, element)
                if sign_n1n2 == 0:
                    continue
                sign_traverse = sign_n1n2 if traverse_n1_to_n2 else -sign_n1n2
                mid = mesh["id"]
                if mid in known_mesh:
                    rhs -= element.value * sign_traverse * known_mesh[mid]
                    contrib = element.value * sign_traverse * known_mesh[mid]
                    along.append((contrib, None, None))
                else:
                    row[mid - 1] += element.value * sign_traverse
                    expr_parts.append((sign_traverse, mid))
            terms.append(_resistor_drop_text(element, expr_parts, known_mesh, meshes, traverse_n1_to_n2))
            _ = along
        elif element.kind == "I":
            raise CircuitError("写 KVL 时遇到了电流源，超网孔边界提取失败。")
        else:
            raise CircuitError(f"未知元件类型：{element.kind}")

    text = f"{join_terms(terms)} = 0"
    return {"row": row, "rhs": rhs, "text": text}


def _mesh_sign_on_edge(mesh: dict, edge_index: int, element: Element) -> int:
    nodes = mesh["nodes"]
    for i, ei in enumerate(mesh["edges"]):
        if ei != edge_index:
            continue
        a, b = nodes[i], nodes[i + 1]
        if a == element.n1 and b == element.n2:
            return 1
        if a == element.n2 and b == element.n1:
            return -1
    return 0


def _resistor_drop_text(
    element: Element,
    expr_parts: list[tuple[int, int]],
    known_mesh: dict[int, float],
    meshes: list[dict],
    traverse_n1_to_n2: bool,
) -> str:
    # 生成 R·(Im1 - Im2) 这种作业本写法
    pieces = []
    for mesh in meshes:
        sign_n1n2 = _mesh_sign_on_edge(mesh, _edge_index_by_name(meshes, element.name), element)
        # 上面找 edge_index 不方便，改用 element 名称再查
        _ = sign_n1n2
    # 直接用 expr_parts 与 known 电流
    current_terms = []
    known_value = 0.0
    # 重新按网孔计算沿绕行方向的电流表达式
    # expr_parts 只含未知网孔
    for sign, mid in expr_parts:
        current_terms.append(_mesh_term(sign, mid))
    for mesh in meshes:
        # known contributions already moved? 为了显示，把已知网孔电流也写进括号
        pass

    # 更清晰：完整写出沿绕行方向的电流
    full_terms = []
    numeric = 0.0
    edge_index = None
    for mesh in meshes:
        for i, name in enumerate(mesh["element_names"]):
            if name == element.name:
                edge_index = mesh["edges"][i]
                break
    if edge_index is None:
        return f"{format_number(element.value)}·I({element.name})"

    for mesh in meshes:
        sign_n1n2 = _mesh_sign_on_edge(mesh, edge_index, element)
        if sign_n1n2 == 0:
            continue
        sign_traverse = sign_n1n2 if traverse_n1_to_n2 else -sign_n1n2
        if mesh["id"] in known_mesh:
            numeric += sign_traverse * known_mesh[mesh["id"]]
        else:
            full_terms.append(_mesh_term(sign_traverse, mesh["id"]))
    if abs(numeric) > 1e-12:
        full_terms.append(format_number(numeric) if numeric > 0 else f"-{format_number(-numeric)}")

    current_expr = join_terms(full_terms) if full_terms else "0"
    r = format_number(element.value)
    if current_expr == "0":
        return "0"
    if current_expr.startswith("-") and " + " not in current_expr and " - " not in current_expr[1:]:
        return f"-{r}·{current_expr[1:]}" if "·" not in current_expr[1:] else f"-{r}·({current_expr[1:]})"
    if " + " in current_expr or " - " in current_expr:
        return f"{r}·({current_expr})"
    return f"{r}·{current_expr}"


def _edge_index_by_name(meshes: list[dict], name: str) -> int:
    for mesh in meshes:
        for i, n in enumerate(mesh["element_names"]):
            if n == name:
                return mesh["edges"][i]
    return -1


def _mesh_term(sign: float, mesh_id: int) -> str:
    if sign >= 0:
        return f"Im{mesh_id}"
    return f"-Im{mesh_id}"


def _outer_cycle(meshes: list[dict], member_ids: list[int]) -> tuple[list[str], list[int]]:
    """超网孔的外围回路：出现奇数次的边组成外圈。"""
    count: dict[int, int] = defaultdict(int)
    directed: dict[int, tuple[str, str]] = {}
    selected = [m for m in meshes if m["id"] in member_ids]
    for mesh in selected:
        for i, edge_index in enumerate(mesh["edges"]):
            count[edge_index] += 1
            directed[edge_index] = (mesh["nodes"][i], mesh["nodes"][i + 1])

    boundary = [ei for ei, c in count.items() if c % 2 == 1]
    if not boundary:
        raise CircuitError("超网孔外围回路为空，无法列 KVL。")

    adj: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for ei in boundary:
        # 方向先任意，后面再沿回路走
        a, b = directed[ei]
        adj[a].append((b, ei))
        adj[b].append((a, ei))

    start = min(adj.keys(), key=_node_sort_key)
    cycle_nodes = [start]
    cycle_edges: list[int] = []
    prev_edge = None
    current = start
    for _ in range(len(boundary) + 2):
        options = [(nei, ei) for nei, ei in adj[current] if ei != prev_edge]
        if not options:
            break
        # 若有两个方向，选一个尚未用过的边
        unused = [(nei, ei) for nei, ei in options if ei not in cycle_edges]
        if not unused:
            break
        nei, ei = unused[0]
        cycle_edges.append(ei)
        cycle_nodes.append(nei)
        prev_edge = ei
        current = nei
        if current == start:
            break

    if cycle_nodes[-1] != start or len(cycle_edges) != len(boundary):
        raise CircuitError("无法把超网孔外围支路整理成闭合回路。")
    return cycle_nodes, cycle_edges


def _branch_currents_from_meshes(
    circuit: Circuit, meshes: list[dict], mesh_currents: dict[int, float]
) -> dict[str, float]:
    currents = {e.name: 0.0 for e in circuit.elements}
    for mesh in meshes:
        im = mesh_currents[mesh["id"]]
        for i, edge_index in enumerate(mesh["edges"]):
            element = circuit.elements[edge_index]
            a, b = mesh["nodes"][i], mesh["nodes"][i + 1]
            if a == element.n1 and b == element.n2:
                currents[element.name] += im
            else:
                currents[element.name] -= im
    return currents


def _voltages_from_branches(circuit: Circuit, currents: dict[str, float]) -> dict[str, float]:
    voltages = {circuit.ground: 0.0}
    remaining = [e for e in circuit.elements if e.kind in {"R", "V"}]
    progressed = True
    while remaining and progressed:
        progressed = False
        leftover = []
        for element in remaining:
            v1_known = element.n1 in voltages
            v2_known = element.n2 in voltages
            if v1_known and v2_known:
                progressed = True
                continue
            if not v1_known and not v2_known:
                leftover.append(element)
                continue
            if element.kind == "R":
                drop = currents[element.name] * element.value  # V_n1 - V_n2
            else:
                drop = element.value
            if v1_known:
                voltages[element.n2] = voltages[element.n1] - drop
            else:
                voltages[element.n1] = voltages[element.n2] + drop
            progressed = True
        remaining = leftover

    missing = [n for n in circuit.nodes() if n not in voltages]
    if missing:
        raise CircuitError(
            "无法仅由电阻和电压源回代全部节点电压。请检查是否有节点只通过电流源连接。"
        )
    return voltages
