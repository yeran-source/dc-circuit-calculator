"""用事先手算的例题核对节点法与网孔法。"""

from __future__ import annotations

import unittest

from examples import EXAMPLES
from solver.circuit import Circuit
from solver.mesh import solve_mesh
from solver.nodal import solve_nodal
from solver.verify import kcl_residuals


def almost_equal(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(a - b) <= tol


class ExampleSolverTests(unittest.TestCase):
    def test_examples_match_hand_calculation(self):
        for example in EXAMPLES:
            with self.subTest(example=example["id"]):
                circuit = Circuit.from_dicts(example["elements"])
                nodal = solve_nodal(circuit)
                mesh = solve_mesh(circuit)
                hand_v = example["hand"]["voltages"]
                hand_i = example["hand"]["currents"]

                for node, value in hand_v.items():
                    self.assertTrue(
                        almost_equal(nodal["voltages"][node], value),
                        f"{example['id']} 节点法 V{node}: {nodal['voltages'][node]} != {value}",
                    )
                    self.assertTrue(
                        almost_equal(mesh["voltages"][node], value),
                        f"{example['id']} 网孔法 V{node}: {mesh['voltages'][node]} != {value}",
                    )

                for name, value in hand_i.items():
                    self.assertTrue(
                        almost_equal(nodal["currents"][name], value),
                        f"{example['id']} 节点法 I({name}): {nodal['currents'][name]} != {value}",
                    )
                    self.assertTrue(
                        almost_equal(mesh["currents"][name], value),
                        f"{example['id']} 网孔法 I({name}): {mesh['currents'][name]} != {value}",
                    )

                for row in kcl_residuals(circuit, nodal["currents"]):
                    self.assertTrue(row["ok"], row["text"])
                for row in kcl_residuals(circuit, mesh["currents"]):
                    self.assertTrue(row["ok"], row["text"])

    def test_nodal_and_mesh_agree(self):
        for example in EXAMPLES:
            with self.subTest(example=example["id"]):
                circuit = Circuit.from_dicts(example["elements"])
                nodal = solve_nodal(circuit)
                mesh = solve_mesh(circuit)
                for node in circuit.nodes():
                    self.assertTrue(almost_equal(nodal["voltages"][node], mesh["voltages"][node]))
                for element in circuit.elements:
                    self.assertTrue(
                        almost_equal(nodal["currents"][element.name], mesh["currents"][element.name])
                    )

    def test_equations_are_reported(self):
        circuit = Circuit.from_dicts(EXAMPLES[0]["elements"])
        nodal = solve_nodal(circuit)
        mesh = solve_mesh(circuit)
        self.assertTrue(any("KCL" in line for line in nodal["equations"]))
        self.assertTrue(any("KVL" in line for line in mesh["equations"]))
        self.assertTrue(nodal["steps"])
        self.assertTrue(mesh["steps"])

    def test_current_source_example_uses_supermesh_or_constraint(self):
        circuit = Circuit.from_dicts(EXAMPLES[1]["elements"])
        mesh = solve_mesh(circuit)
        joined = "\n".join(mesh["equations"])
        self.assertIn("电流源", joined)
        self.assertTrue("超网孔" in joined or "约束" in joined)

    def test_floating_voltage_source_uses_supernode(self):
        circuit = Circuit.from_dicts(EXAMPLES[2]["elements"])
        nodal = solve_nodal(circuit)
        joined = "\n".join(nodal["equations"])
        self.assertIn("超节点", joined)


if __name__ == "__main__":
    unittest.main()
