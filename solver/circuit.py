"""电路元件、极性约定与合法性检查。

极性约定（与教材一致，界面上也会写明）：
- 电阻 R：电流正方向取从节点 n1 流向节点 n2。
- 独立电压源 V：n1 为正极，n2 为负极，电压值满足 V(n1) - V(n2) = value。
- 独立电流源 I：电流正方向取从节点 n1 流向节点 n2。
- 参考节点（地）固定命名为 "0"，电位为 0 V。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


class CircuitError(ValueError):
    """电路无法求解时抛出，消息面向学生，使用中文。"""


@dataclass
class Element:
    name: str
    kind: str  # "R" | "V" | "I"
    n1: str
    n2: str
    value: float

    def other(self, node: str) -> str:
        if node == self.n1:
            return self.n2
        if node == self.n2:
            return self.n1
        raise CircuitError(f"元件 {self.name} 并不连接节点 {node}。")


@dataclass
class Circuit:
    elements: list[Element] = field(default_factory=list)
    ground: str = "0"

    @classmethod
    def from_dicts(cls, items: Iterable[dict], ground: str = "0") -> "Circuit":
        elements = []
        for raw in items:
            elements.append(
                Element(
                    name=str(raw["name"]).strip(),
                    kind=str(raw["kind"]).strip().upper(),
                    n1=str(raw["n1"]).strip(),
                    n2=str(raw["n2"]).strip(),
                    value=float(raw["value"]),
                )
            )
        circuit = cls(elements=elements, ground=str(ground).strip() or "0")
        circuit.validate()
        return circuit

    def nodes(self) -> list[str]:
        found = {self.ground}
        for element in self.elements:
            found.add(element.n1)
            found.add(element.n2)
        return sorted(found, key=_node_sort_key)

    def resistors(self) -> list[Element]:
        return [e for e in self.elements if e.kind == "R"]

    def voltage_sources(self) -> list[Element]:
        return [e for e in self.elements if e.kind == "V"]

    def current_sources(self) -> list[Element]:
        return [e for e in self.elements if e.kind == "I"]

    def validate(self) -> None:
        if not self.elements:
            raise CircuitError("请至少添加一个元件。")

        names = [e.name for e in self.elements]
        if any(not name for name in names):
            raise CircuitError("每个元件都需要有名称，例如 R1、V1、I1。")
        if len(names) != len(set(names)):
            raise CircuitError("元件名称不能重复。")

        for element in self.elements:
            if element.kind not in {"R", "V", "I"}:
                raise CircuitError(
                    f"元件 {element.name} 的类型只能是电阻 R、电压源 V 或电流源 I。"
                )
            if not element.n1 or not element.n2:
                raise CircuitError(f"元件 {element.name} 的两个节点都不能为空。")
            if element.n1 == element.n2:
                raise CircuitError(f"元件 {element.name} 的两端不能接到同一个节点。")
            if element.kind == "R" and element.value <= 0:
                raise CircuitError(f"电阻 {element.name} 的阻值必须大于 0。")
            if element.kind in {"V", "I"} and element.value == 0:
                raise CircuitError(
                    f"{'电压源' if element.kind == 'V' else '电流源'} "
                    f"{element.name} 的数值不能为 0。若要短路或开路，请改用导线或直接删去该支路。"
                )

        if self.ground not in self.nodes():
            raise CircuitError('电路必须包含参考节点 "0"（地）。')

        self._check_connected()
        self._check_voltage_source_loops()
        self._check_current_source_cutsets()

    def _check_connected(self) -> None:
        parent = {node: node for node in self.nodes()}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for element in self.elements:
            a, b = find(element.n1), find(element.n2)
            if a != b:
                parent[b] = a

        roots = {find(node) for node in self.nodes()}
        if len(roots) != 1:
            raise CircuitError("电路必须是连通的：所有节点都要能通过元件连到参考节点 0。")

    def _check_voltage_source_loops(self) -> None:
        """电压源若构成回路，电压值必须互相兼容。"""
        parent = {node: node for node in self.nodes()}
        known_diff: dict[tuple[str, str], float] = {}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        # 用电压源约束做一遍传播，发现矛盾就报错。
        voltage = {self.ground: 0.0}
        pending = list(self.voltage_sources())
        progressed = True
        while pending and progressed:
            progressed = False
            leftover = []
            for source in pending:
                if source.n1 in voltage and source.n2 not in voltage:
                    voltage[source.n2] = voltage[source.n1] - source.value
                    progressed = True
                elif source.n2 in voltage and source.n1 not in voltage:
                    voltage[source.n1] = voltage[source.n2] + source.value
                    progressed = True
                elif source.n1 in voltage and source.n2 in voltage:
                    if abs((voltage[source.n1] - voltage[source.n2]) - source.value) > 1e-9:
                        raise CircuitError(
                            f"电压源 {source.name} 与其他电压源互相矛盾，请检查极性和数值。"
                        )
                    progressed = True
                else:
                    leftover.append(source)
            pending = leftover

        # 剩下的是不接地的电压源组，检查组内回路。
        offsets: dict[str, float] = {}
        groups: dict[str, list[Element]] = {}
        for source in pending:
            root = find(source.n1)
            groups.setdefault(root, []).append(source)
            a, b = find(source.n1), find(source.n2)
            if a != b:
                parent[b] = a

        # 重新按并查集分组
        grouped: dict[str, list[str]] = {}
        involved = set()
        for source in pending:
            involved.add(source.n1)
            involved.add(source.n2)
        for node in involved:
            grouped.setdefault(find(node), []).append(node)

        for root, members in grouped.items():
            local = {members[0]: 0.0}
            changed = True
            related = [s for s in pending if s.n1 in members]
            while changed:
                changed = False
                for source in related:
                    if source.n1 in local and source.n2 not in local:
                        local[source.n2] = local[source.n1] - source.value
                        changed = True
                    elif source.n2 in local and source.n1 not in local:
                        local[source.n1] = local[source.n2] + source.value
                        changed = True
                    elif source.n1 in local and source.n2 in local:
                        if abs((local[source.n1] - local[source.n2]) - source.value) > 1e-9:
                            raise CircuitError(
                                f"电压源 {source.name} 与其他电压源构成了矛盾回路。"
                            )
            offsets.update(local)

        # 避免未使用变量告警
        _ = known_diff

    def _check_current_source_cutsets(self) -> None:
        """若某个割集全是电流源，电流源数值必须满足 KCL。"""
        # 对每个电流源，暂时拿掉它，看两端是否仍连通。
        # 若拿掉后不连通，则该电流源单独构成割集，电流必须为 0，这与 value==0 的检查一致。
        for source in self.current_sources():
            if not _connected_without(self, skip_names={source.name}):
                raise CircuitError(
                    f"电流源 {source.name} 是电路中唯一连通两部分的支路，"
                    "电流源电流无法自行闭合，请检查电路。"
                )

        # 检查“全部由电流源组成”的割集：把电阻和电压源收缩后，电流源图中若有桥以外的更复杂情况，
        # 用节点关联矩阵的零空间较稳妥。这里对小电路直接检查每个节点：
        # 若某节点只接电流源，则这些电流源电流代数和必须为 0。
        for node in self.nodes():
            incident = [e for e in self.elements if e.n1 == node or e.n2 == node]
            if incident and all(e.kind == "I" for e in incident):
                total = 0.0
                for source in incident:
                    total += source.value if source.n1 == node else -source.value
                    # 上面算的是离开节点的电流：从 n1 到 n2，若 n1==node 则离开。
                # 重新计算离开电流
                leaving = 0.0
                for source in incident:
                    if source.n1 == node:
                        leaving += source.value
                    else:
                        leaving -= source.value
                if abs(leaving) > 1e-9:
                    raise CircuitError(
                        f"节点 {node} 只连接电流源，且电流代数和不等于 0，违反 KCL。"
                    )
                _ = total


def _connected_without(circuit: Circuit, skip_names: set[str]) -> bool:
    nodes = circuit.nodes()
    parent = {node: node for node in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for element in circuit.elements:
        if element.name in skip_names:
            continue
        a, b = find(element.n1), find(element.n2)
        if a != b:
            parent[b] = a
    return len({find(node) for node in nodes}) == 1


def _node_sort_key(name: str):
    if name.isdigit() or (name.startswith("-") and name[1:].isdigit()):
        return (0, int(name), name)
    return (1, 0, name)


def format_number(value: float, digits: int = 6) -> str:
    """把计算结果格式化成便于阅读的小数。"""
    if abs(value) < 1e-12:
        return "0"
    rounded = round(value, digits)
    text = f"{rounded:.{digits}f}".rstrip("0").rstrip(".")
    return text
