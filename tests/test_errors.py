"""检查常见错误输入能否给出中文提示。"""

from __future__ import annotations

import unittest

from solver.circuit import Circuit, CircuitError
from solver.nodal import solve_nodal


class ErrorTests(unittest.TestCase):
    def test_missing_ground(self):
        with self.assertRaises(CircuitError):
            Circuit.from_dicts(
                [{"name": "R1", "kind": "R", "n1": "1", "n2": "2", "value": 10}]
            )

    def test_zero_resistor(self):
        with self.assertRaises(CircuitError):
            Circuit.from_dicts(
                [{"name": "R1", "kind": "R", "n1": "1", "n2": "0", "value": 0}]
            )

    def test_duplicate_name(self):
        with self.assertRaises(CircuitError):
            Circuit.from_dicts(
                [
                    {"name": "R1", "kind": "R", "n1": "1", "n2": "0", "value": 2},
                    {"name": "R1", "kind": "R", "n1": "1", "n2": "0", "value": 3},
                ]
            )

    def test_contradictory_voltage_sources(self):
        with self.assertRaises(CircuitError):
            Circuit.from_dicts(
                [
                    {"name": "V1", "kind": "V", "n1": "1", "n2": "0", "value": 5},
                    {"name": "V2", "kind": "V", "n1": "1", "n2": "0", "value": 8},
                ]
            )

    def test_disconnected_circuit(self):
        with self.assertRaises(CircuitError):
            Circuit.from_dicts(
                [
                    {"name": "R1", "kind": "R", "n1": "1", "n2": "0", "value": 2},
                    {"name": "R2", "kind": "R", "n1": "2", "n2": "3", "value": 2},
                ]
            )

    def test_series_resistors(self):
        circuit = Circuit.from_dicts(
            [
                {"name": "V1", "kind": "V", "n1": "1", "n2": "0", "value": 12},
                {"name": "R1", "kind": "R", "n1": "1", "n2": "2", "value": 2},
                {"name": "R2", "kind": "R", "n1": "2", "n2": "0", "value": 4},
            ]
        )
        result = solve_nodal(circuit)
        self.assertAlmostEqual(result["voltages"]["2"], 8.0)
        self.assertAlmostEqual(result["currents"]["R1"], 2.0)
        self.assertAlmostEqual(result["currents"]["R2"], 2.0)


if __name__ == "__main__":
    unittest.main()
