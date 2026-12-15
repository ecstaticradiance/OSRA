import math
import hashlib
from typing import Dict, List, Tuple, Any

from core.fixed_point import (
    q_from_float, q_to_float, q_add, q_sub, q_mul, q_div,
    q_sin, q_mod_2pi, SCALE,
)

class KuramotoContinuumEngine:
    """
    Layer S0: Phase-Field Continuum & Thermodynamic Organismic Core.
    Implements Kuramoto ODE solver with Runge-Kutta 4th order (RK4) integration,
    fixed-point numerical precision handling, Forman-Ricci curvature analysis,
    and Two-Stroke Wave Machine (Online Kuramoto + Offline Ricci Flow).
    """
    def __init__(self, nodes: List[str], edges: List[Tuple[str, str, float, str]]):
        self.nodes = list(nodes)
        self.edges = list(edges) # (source, target, weight, predicate)
        # Детерминированная инициализация фаз: штрих-код имени узла.
        # Обеспечивает воспроизводимость аудита (один и тот же граф -> те же фазы).
        self.theta: Dict[str, float] = {
            n: (2.0 * math.pi * int(hashlib.md5(str(n).encode("utf-8")).hexdigest(), 16) / (2 ** 128))
            for n in self.nodes
        }
        # Q32.32-версии фаз (для честного fixed-point интегратора)
        self.theta_q: Dict[str, int] = {n: q_from_float(t) for n, t in self.theta.items()}
        # omega тоже от имени узла (полный детерминизм независимо от порядка списка).
        # Узкий разброс частот (0.5..1.2) — иначе связь K*sin(Δθ) не может
        # пересилить собственные частоты и синхронизация не наступает.
        self.omega: Dict[str, float] = {
            n: 0.5 + 0.02 * (int(hashlib.md5(str(n).encode("utf-8")).hexdigest(), 16) % 35)
            for n in self.nodes
        }
        self.omega_q: Dict[str, int] = {n: q_from_float(w) for n, w in self.omega.items()}
        
        self.homeostasis = {
            "field_entropy": 0.25,
            "dissipation": 0.10,
            "field_arousal": 0.50,
            "gradient_drift": 0.05,
            "spectral_search": 0.20
        }
        self.l6_working_memory: List[Dict[str, Any]] = []

    def _fixed_point_q32_32(self, val: float) -> float:
        """Simulates Q32.32 fixed-point arithmetic quantization for hardware determinism."""
        scale = 2**32
        # round (не trunc) — иначе малые значения теряются и связь обрывается
        return math.floor(val * scale + 0.5) / scale

    def compute_coupling_matrix(self, K0: float = 1.2) -> Dict[Tuple[str, str], float]:
        """Calculates topological normalized coupling coefficients K_ij with degree penalty."""
        degrees = {n: 0 for n in self.nodes}
        for u, v, _, _ in self.edges:
            if u in degrees: degrees[u] += 1
            if v in degrees: degrees[v] += 1

        K = {}
        for u, v, w, _ in self.edges:
            deg_u = degrees.get(u, 1)
            deg_v = degrees.get(v, 1)
            kij = K0 / (math.sqrt(max(1, deg_u * deg_v)) + 1e-6) * w
            K[(u, v)] = self._fixed_point_q32_32(kij)
            K[(v, u)] = self._fixed_point_q32_32(kij)
        return K

    def kuramoto_derivative(self, theta: Dict[str, float], K: Dict[Tuple[str, str], float]) -> Dict[str, float]:
        """Computes phase derivatives d(theta_i)/dt for Kuramoto ODE system."""
        dtheta = {}
        for i in self.nodes:
            s = 0.0
            for j in self.nodes:
                if i != j and (i, j) in K:
                    s += K[(i, j)] * math.sin(theta[j] - theta[i])
            deriv = self.omega[i] + s
            dtheta[i] = self._fixed_point_q32_32(deriv)
        return dtheta

    def _compute_coupling_matrix_q(self, K0_float: float = 3.0) -> Dict[Tuple[str, str], int]:
        """Матрица связей в Q32.32 (int64)."""
        degrees = {n: 0 for n in self.nodes}
        for u, v, _, _ in self.edges:
            if u in degrees: degrees[u] += 1
            if v in degrees: degrees[v] += 1

        K_q = {}
        for u, v, w, _ in self.edges:
            deg_u = degrees.get(u, 1)
            deg_v = degrees.get(v, 1)
            kij = K0_float / (math.sqrt(max(1, deg_u * deg_v)) + 1e-6) * w
            K_q[(u, v)] = q_from_float(kij)
            K_q[(v, u)] = q_from_float(kij)
        return K_q

    def _kuramoto_derivative_fp(self, theta_q: Dict[str, int],
                                K_q: Dict[Tuple[str, str], int]) -> Dict[str, int]:
        """Производные Курамото в Q32.32."""
        dtheta_q = {}
        for i in self.nodes:
            s_q = 0
            for j in self.nodes:
                if i != j and (i, j) in K_q:
                    diff_q = theta_q[j] - theta_q[i]
                    s_q += q_mul(K_q[(i, j)], q_sin(diff_q))
            dtheta_q[i] = q_add(self.omega_q[i], s_q)
        return dtheta_q

    def _step_rk4_fp(self, dt: float = 0.05, K0: float = 3.0):
        """RK4 целиком на int64 Q32.32 (детерминизм бит-в-бит)."""
        dt_q = q_from_float(dt)
        half_dt_q = q_from_float(dt / 2)
        sixth_q = q_from_float(1.0 / 6.0)
        K_q = self._compute_coupling_matrix_q(K0)

        # omega в Q
        self.omega_q = {n: q_from_float(w) for n, w in self.omega.items()}
        theta_q = dict(self.theta_q)

        k1 = self._kuramoto_derivative_fp(theta_q, K_q)
        th2 = {n: q_add(theta_q[n], q_mul(half_dt_q, k1[n])) for n in self.nodes}
        k2 = self._kuramoto_derivative_fp(th2, K_q)
        th3 = {n: q_add(theta_q[n], q_mul(half_dt_q, k2[n])) for n in self.nodes}
        k3 = self._kuramoto_derivative_fp(th3, K_q)
        th4 = {n: q_add(theta_q[n], q_mul(dt_q, k3[n])) for n in self.nodes}
        k4 = self._kuramoto_derivative_fp(th4, K_q)

        for n in self.nodes:
            delta_q = q_mul(
                sixth_q,
                q_add(q_add(k1[n], q_mul(2, k2[n])),
                      q_add(q_mul(2, k3[n]), k4[n])),
            )
            self.theta_q[n] = q_mod_2pi(q_add(theta_q[n], q_mul(dt_q, delta_q)))
            self.theta[n] = q_to_float(self.theta_q[n])

        # энтропия из float-фаз
        phases = list(self.theta.values())
        mean_p = sum(phases) / len(phases)
        variance = sum((p - mean_p)**2 for p in phases) / len(phases)
        self.homeostasis["field_entropy"] = min(1.0, max(0.0, variance / (math.pi**2)))

    def step_rk4(self, dt: float = 0.05, K0: float = 3.0, use_fixed_point: bool = True):
        """
        Шаг RK4. По умолчанию — честный Q32.32 (int64).
        При use_fixed_point=False — float-режим (для сравнений).
        """
        if use_fixed_point:
            self._step_rk4_fp(dt, K0)
            return

        K = self.compute_coupling_matrix(K0)
        th = self.theta

        k1 = self.kuramoto_derivative(th, K)
        th_k2 = {n: th[n] + 0.5 * dt * k1[n] for n in self.nodes}
        k2 = self.kuramoto_derivative(th_k2, K)
        th_k3 = {n: th[n] + 0.5 * dt * k2[n] for n in self.nodes}
        k3 = self.kuramoto_derivative(th_k3, K)
        th_k4 = {n: th[n] + dt * k3[n] for n in self.nodes}
        k4 = self.kuramoto_derivative(th_k4, K)

        for n in self.nodes:
            delta = (dt / 6.0) * (k1[n] + 2.0 * k2[n] + 2.0 * k3[n] + k4[n])
            self.theta[n] = self._fixed_point_q32_32((th[n] + delta) % (2.0 * math.pi))

        phases = list(self.theta.values())
        mean_p = sum(phases) / len(phases)
        variance = sum((p - mean_p)**2 for p in phases) / len(phases)
        self.homeostasis["field_entropy"] = min(1.0, max(0.0, variance / (math.pi**2)))

    def calculate_forman_ricci_curvature(self) -> List[Tuple[Tuple[str, str, str], float]]:
        """Calculates Forman-Ricci curvature Ric(e) for graph edges."""
        degrees = {n: 0 for n in self.nodes}
        for u, v, _, _ in self.edges:
            degrees[u] += 1
            degrees[v] += 1

        curvatures = []
        for u, v, w, p in self.edges:
            deg_u = max(1, degrees[u])
            deg_v = max(1, degrees[v])
            ric_e = w * (4.0 - deg_u - deg_v)
            curvatures.append(((u, v, p), ric_e))
        return curvatures

    def offline_ricci_flow_consolidation(self) -> Dict[str, Any]:
        """
        Такт 2: Офлайн-релаксация (Offline Ricci Flow).
        Strips highly negative curvature edges (noise/parasitic bridges).
        """
        curvatures = self.calculate_forman_ricci_curvature()
        pruned_edges = []
        for edge_info, ric in curvatures:
            u, v, p = edge_info
            if ric < -3.5:
                self.homeostasis["dissipation"] = min(1.0, self.homeostasis["dissipation"] + 0.05)
            else:
                w_val = next(e[2] for e in self.edges if e[0] == u and e[1] == v and e[3] == p)
                pruned_edges.append((u, v, w_val, p))
        self.edges = pruned_edges
        self.homeostasis["field_entropy"] = max(0.0, self.homeostasis["field_entropy"] - 0.15)
        return {"status": "RICCI_FLOW_CONSOLIDATED", "homeostasis": self.homeostasis, "remaining_edges": len(self.edges)}

    def phase_invalidation(self, target_node: str):
        """Destructive Interference: injects anti-phase pulse (theta + pi) into target node."""
        if target_node in self.theta:
            self.theta[target_node] = self._fixed_point_q32_32((self.theta[target_node] + math.pi) % (2.0 * math.pi))
            self.homeostasis["field_arousal"] = min(1.0, self.homeostasis["field_arousal"] + 0.25)

    @staticmethod
    def order_parameter(theta: Dict[str, float], nodes: List[str], path: List[str]) -> float:
        """
        Локальный параметр порядка R для подмножества узлов (пути):
        R = |(1/|S|) * Σ_{k∈S} e^{iθ_k}|
        """
        idx = {n: i for i, n in enumerate(nodes)}
        valid = [idx[x] for x in path if x in idx]
        if not valid:
            return 0.0
        re_part = sum(math.cos(theta[nodes[i]]) for i in valid) / len(valid)
        im_part = sum(math.sin(theta[nodes[i]]) for i in valid) / len(valid)
        return math.sqrt(re_part * re_part + im_part * im_part)
