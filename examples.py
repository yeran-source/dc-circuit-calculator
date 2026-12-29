"""内置例题。数值均已事先手算，供界面演示和自动测试对照。"""

from __future__ import annotations

EXAMPLES = [
    {
        "id": "example1",
        "title": "例题 1：含独立电压源的电阻电路",
        "summary": "电压源 V1 = 10 V，电阻 R1 = 2 Ω、R2 = 4 Ω、R3 = 4 Ω。适合同时练习节点法与网孔法。",
        "elements": [
            {"name": "V1", "kind": "V", "n1": "1", "n2": "0", "value": 10},
            {"name": "R1", "kind": "R", "n1": "1", "n2": "2", "value": 2},
            {"name": "R2", "kind": "R", "n1": "2", "n2": "0", "value": 4},
            {"name": "R3", "kind": "R", "n1": "2", "n2": "0", "value": 4},
        ],
        "layout": {
            "nodes": {"0": [220, 280], "1": [120, 80], "2": [340, 80]},
            "grounds": ["0"],
        },
        "hand": {
            "voltages": {"0": 0.0, "1": 10.0, "2": 5.0},
            "currents": {"V1": -2.5, "R1": 2.5, "R2": 1.25, "R3": 1.25},
        },
        "hand_notes": [
            "节点 1 直接接电压源，V1 = 10 V。",
            "节点 2 的 KCL：(V2 - 10)/2 + V2/4 + V2/4 = 0，解得 V2 = 5 V。",
            "R1 电流 (10 - 5)/2 = 2.5 A；R2、R3 电流均为 5/4 = 1.25 A。",
        ],
    },
    {
        "id": "example2",
        "title": "例题 2：含独立电流源（超网孔）",
        "summary": "电压源 V1 = 10 V，电流源 I1 = 2 A，电阻 R1 = 2 Ω、R2 = 4 Ω、R3 = 4 Ω。电流源为两个网孔共有。",
        "elements": [
            {"name": "V1", "kind": "V", "n1": "1", "n2": "0", "value": 10},
            {"name": "R1", "kind": "R", "n1": "1", "n2": "2", "value": 2},
            {"name": "I1", "kind": "I", "n1": "2", "n2": "0", "value": 2},
            {"name": "R2", "kind": "R", "n1": "2", "n2": "3", "value": 4},
            {"name": "R3", "kind": "R", "n1": "3", "n2": "0", "value": 4},
        ],
        "layout": {
            "nodes": {"0": [260, 280], "1": [90, 80], "2": [250, 80], "3": [410, 80]},
            "grounds": ["0"],
        },
        "hand": {
            "voltages": {"0": 0.0, "1": 10.0, "2": 4.8, "3": 2.4},
            "currents": {"V1": -2.6, "R1": 2.6, "I1": 2.0, "R2": 0.6, "R3": 0.6},
        },
        "hand_notes": [
            "设左网孔电流 Im1、右网孔电流 Im2，均按程序找出的绕行方向。",
            "电流源约束给出两个网孔电流之差为 2 A。",
            "超网孔 KVL 与电流源约束联立后，可得 V2 = 4.8 V，V3 = 2.4 V。",
            "R1 电流 2.6 A，R2、R3 电流 0.6 A，满足节点 2 的 KCL：2.6 = 2 + 0.6。",
        ],
    },
    {
        "id": "example3",
        "title": "例题 3：电压源不接地（超节点）",
        "summary": "电压源 V1 = 9 V 跨接在节点 1 与节点 2 之间，电阻 R1 = 6 Ω、R2 = 3 Ω、R3 = 6 Ω。节点法需要列超节点。",
        "elements": [
            {"name": "R1", "kind": "R", "n1": "1", "n2": "0", "value": 6},
            {"name": "R2", "kind": "R", "n1": "1", "n2": "2", "value": 3},
            {"name": "V1", "kind": "V", "n1": "1", "n2": "2", "value": 9},
            {"name": "R3", "kind": "R", "n1": "2", "n2": "0", "value": 6},
        ],
        "layout": {
            "nodes": {"0": [220, 280], "1": [120, 80], "2": [340, 80]},
            "grounds": ["0"],
        },
        "hand": {
            "voltages": {"0": 0.0, "1": 4.5, "2": -4.5},
            "currents": {"R1": 0.75, "R2": 3.0, "V1": -3.75, "R3": -0.75},
        },
        "hand_notes": [
            "超节点约束：V1 - V2 = 9。",
            "超节点 KCL（R2 在超节点内部，不出现）：V1/6 + V2/6 = 0。",
            "解得 V1 = 4.5 V，V2 = -4.5 V。",
            "R2 电流 (4.5 - (-4.5))/3 = 3 A。",
        ],
    },
]


def get_example(example_id: str) -> dict:
    for item in EXAMPLES:
        if item["id"] == example_id:
            return item
    raise KeyError(example_id)
