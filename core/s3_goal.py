import math

class S3GoalHyperphasor:
    """
    Layer S3: Goal Hyperphasor & Intent Engine.
    Encodes intents and targets in hyperbolic Lobachevsky space and performs
    Goal Gate resonance checks to ensure alignment with systemic objectives.
    """
    def __init__(self, dimension=8):
        self.dimension = dimension

    def encode_hyperbolic(self, vector):
        """Encodes a standard vector into hyperbolic space (amplitude + deterministic phase)."""
        max_val = max(1e-5, max(abs(x) for x in vector))
        amplitudes = []
        phases = []
        for d, val in enumerate(vector[:self.dimension]):
            norm_val = max(-0.99, min(0.99, val / max_val))
            u_d = math.atanh(abs(norm_val))
            theta_d = -math.pi + (2.0 * math.pi * d) / self.dimension
            amplitudes.append(u_d)
            phases.append(theta_d)
        return amplitudes, phases

    def goal_gate_resonance(self, plan_vector, goal_vector, threshold=0.3):
        """
        Computes hyperbolic resonance between plan and goal.
        Resonance = sum(u_plan[d] * u_goal[d] * cos(theta_plan[d] - theta_goal[d]))
        """
        p_amp, p_phase = self.encode_hyperbolic(plan_vector)
        g_amp, g_phase = self.encode_hyperbolic(goal_vector)

        resonance = 0.0
        for d in range(min(len(p_amp), len(g_amp))):
            resonance += p_amp[d] * g_amp[d] * math.cos(p_phase[d] - g_phase[d])

        approved = resonance >= threshold
        return {
            "resonance_score": round(resonance, 4),
            "threshold": threshold,
            "approved": approved,
            "status": "APPROVED" if approved else "INHIBITED_GOAL_MISALIGNMENT"
        }
