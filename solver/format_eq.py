"""把方程写成接近作业本的形式。"""

from __future__ import annotations

from .circuit import format_number


def join_terms(terms: list[str]) -> str:
    cleaned = [t for t in terms if t and t != "0"]
    if not cleaned:
        return "0"
    text = cleaned[0]
    for term in cleaned[1:]:
        if term.startswith("-"):
            text += " - " + term[1:]
        else:
            text += " + " + term
    return text


def format_linear_term(coeff: float, symbol: str) -> str | None:
    if abs(coeff) < 1e-12:
        return None
    if abs(coeff - 1.0) < 1e-12:
        return symbol
    if abs(coeff + 1.0) < 1e-12:
        return f"-{symbol}"
    number = format_coeff(coeff)
    return f"{number}·{symbol}"


def format_equation(coeffs: dict[str, float], rhs: float) -> str:
    terms = []
    for symbol, coeff in coeffs.items():
        term = format_linear_term(coeff, symbol)
        if term:
            terms.append(term)
    left = join_terms(terms)
    return f"{left} = {format_number(rhs)}"


def format_coeff(value: float) -> str:
    """把常见电导系数写成更容易核对的分数。"""
    sign = "-" if value < 0 else ""
    mag = abs(value)
    for denom in range(1, 13):
        numer = mag * denom
        if abs(numer - round(numer)) < 1e-9:
            n = int(round(numer))
            if denom == 1:
                return f"{sign}{n}"
            g = _gcd(n, denom)
            n //= g
            d = denom // g
            if d == 1:
                return f"{sign}{n}"
            return f"{sign}{n}/{d}"
    return format_number(value)


def _gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return abs(a)
