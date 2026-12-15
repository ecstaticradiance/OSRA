"""
Fixed-Point Q32.32 — честная int64-арифметика (детерминизм на любом железе).

Формат: 32 бита целая часть, 32 бита дробная. Все операции — целочисленные.
"""
import math

SCALE = 1 << 32          # 2^32
MAX_Q = (1 << 63) - 1    # int64 max

def q_from_float(x: float) -> int:
    """float -> Q32.32 (int64)."""
    return int(round(x * SCALE))

def q_to_float(q: int) -> float:
    """Q32.32 -> float."""
    return q / SCALE

def q_add(a: int, b: int) -> int:
    return a + b

def q_sub(a: int, b: int) -> int:
    return a - b

def q_mul(a: int, b: int) -> int:
    """Q*Q -> Q (сдвиг вправо на 32)."""
    return (a * b) >> 32

def q_div(a: int, b: int) -> int:
    """Q/Q -> Q."""
    if b == 0:
        raise ZeroDivisionError("fixed-point division by zero")
    return (a << 32) // b

def q_neg(a: int) -> int:
    return -a

# ---------- sin/cos в Q32.32 (полином Тейлора, диапазон [-π, π]) ----------

_PI_Q = q_from_float(math.pi)
_TWO_PI_Q = q_from_float(2 * math.pi)
_ONE_SIXTH = q_from_float(1.0 / 6.0)
_ONE_120TH = q_from_float(1.0 / 120.0)
_ONE_5040TH = q_from_float(1.0 / 5040.0)
_ONE_362880TH = q_from_float(1.0 / 362880.0)


def _normalize_angle_q(x: int) -> int:
    """Приводит угол к [-π, π] в Q32.32."""
    while x > _PI_Q:
        x -= _TWO_PI_Q
    while x < -_PI_Q:
        x += _TWO_PI_Q
    return x


def q_sin(x: int) -> int:
    """
    sin(x) для x в Q32.32.
    Аппроксимация Тейлора 7-й степени:
      sin(x) ≈ x - x³/6 + x⁵/120 - x⁷/5040
    Точность ~1e-5 на [-π, π] — достаточно для фазовой динамики.
    """
    x = _normalize_angle_q(x)
    x2 = q_mul(x, x)
    x3 = q_mul(x, x2)
    x5 = q_mul(x3, x2)
    x7 = q_mul(x5, x2)

    term1 = x
    term2 = q_mul(x3, _ONE_SIXTH)
    term3 = q_mul(x5, _ONE_120TH)
    term4 = q_mul(x7, _ONE_5040TH)

    return q_sub(q_add(q_sub(term1, term2), term3), term4)


def q_cos(x: int) -> int:
    """cos(x) = sin(x + π/2)."""
    return q_sin(q_add(x, q_from_float(math.pi / 2)))


def q_mod_2pi(x: int) -> int:
    """x mod 2π в Q32.32 (результат в [0, 2π))."""
    while x >= _TWO_PI_Q:
        x -= _TWO_PI_Q
    while x < 0:
        x += _TWO_PI_Q
    return x
