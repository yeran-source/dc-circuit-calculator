"""面向教学的高斯消元：求解线性方程组 A x = b。"""

from __future__ import annotations

from .circuit import CircuitError


def solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """列主元高斯消元。矩阵奇异时给出中文错误。"""
    n = len(rhs)
    if n == 0:
        return []
    if any(len(row) != n for row in matrix) or len(matrix) != n:
        raise CircuitError("内部错误：方程组不是方阵。")

    # 复制，避免改到调用方的数据
    a = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise CircuitError(
                "方程组无唯一解。请检查是否存在矛盾的电源约束，或电路拓扑不完整。"
            )
        if pivot != col:
            a[col], a[pivot] = a[pivot], a[col]

        pivot_value = a[col][col]
        for j in range(col, n + 1):
            a[col][j] /= pivot_value

        for row in range(n):
            if row == col:
                continue
            factor = a[row][col]
            if abs(factor) < 1e-18:
                continue
            for j in range(col, n + 1):
                a[row][j] -= factor * a[col][j]

    return [a[i][n] for i in range(n)]


def matrix_rank_gf2(vectors: list[int], bit_count: int) -> int:
    """计算若干 GF(2) 向量的秩，用于判断回路是否线性无关。"""
    rows = vectors[:]
    rank = 0
    for col in range(bit_count):
        pivot = None
        for r in range(rank, len(rows)):
            if (rows[r] >> col) & 1:
                pivot = r
                break
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        for r in range(len(rows)):
            if r != rank and ((rows[r] >> col) & 1):
                rows[r] ^= rows[rank]
        rank += 1
    return rank
