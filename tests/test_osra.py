import unittest
import math
from core.s0_continuum import KuramotoContinuumEngine
from core.s1_wals import S1WalsLanguageEngine
from core.s2_cognition import S2TripartiteCognitiveControl
from core.s3_hyperphasor import S3GoalHyperphasor
from core.governance import GovernanceProvenanceEngine
from core.semantics import entity_offshore_status
from core.reasoner import SemanticReasoner
from core.hypotheses import HypothesisGenerator
from core.snapshot_diff import snapshot_diff, snapshot_apply
from core.export_pdf import ledger_to_pdf
from core.entity_classifier import classify_entity
from core.filters import is_meaningful_edge, clean_triplets
from core.causal_tracer import CausalTracer
from core.phase_locking import otsu_threshold, find_nm_locks, resonance_candidates
from core.two_level_audit import two_level_audit
from core.fixed_point import q_from_float, q_to_float, q_mul, q_div, q_sin
from core.s3_hyperphasor import S3GoalHyperphasor
from core.backend import get_backend, BACKENDS
from core.sensor import RegexSensor, DBSensor, LLMSensor
from core.scenarios import ScenarioRouter, compose_scenario_answer


class TestOSRACore(unittest.TestCase):
    def setUp(self):
        self.nodes = ["A", "B", "C", "Ya"]
        self.edges = [
            ("A", "B", 0.9, "owns"),
            ("B", "C", 0.8, "owns"),
            ("C", "Ya", 0.6, "owns")
        ]
        self.offshore = {"B", "C"}

    def test_s0_kuramoto_and_ricci(self):
        continuum = KuramotoContinuumEngine(self.nodes, self.edges)
        continuum.step_rk4()
        self.assertIn("field_entropy", continuum.homeostasis)
        ricci = continuum.offline_ricci_flow_consolidation()
        self.assertEqual(ricci["status"], "RICCI_FLOW_CONSOLIDATED")

    def test_s1_wals_language(self):
        engine = S1WalsLanguageEngine({"parameter_81a": "SVO"})
        sentence = engine.wals_linearize_triplet("CompanyA", "controls", "CompanyB")
        self.assertEqual(sentence, "CompanyA controls CompanyB.")

    def test_s2_cognition_and_triz(self):
        cognition = S2TripartiteCognitiveControl(self.nodes, self.edges)
        alu_res = cognition.s2_2_hub_alu_compute("HALF_MUL_POW2", 2.0, 3.0) # 0.5 * 2 * 9 = 9.0
        self.assertEqual(alu_res, 9.0)
        triz_res = cognition.s2_3_triz_topological_surgery("MEDIAN", "A", "Ya")
        self.assertIn("MEDIAN", triz_res)

    def test_s3_goal_hyperphasor(self):
        s3 = S3GoalHyperphasor(dimension=8)
        res = s3.goal_gate_resonance_check([1.0, 0.5, 0.2, 0.1], [0.9, 0.5, 0.25, 0.1])
        self.assertIn("approved", res)

    def test_governance_and_reasoner(self):
        reasoner = SemanticReasoner(self.nodes, self.edges, self.offshore)
        tree, theta = reasoner.build_decision_tree("A", "Ya")
        gov = GovernanceProvenanceEngine()
        audited, verdict = gov.verify_policy_compliance(tree, self.offshore)
        self.assertEqual(verdict, "VIOLATION")
        package = gov.create_decision_grade_package("A -> Ya", tree, theta, {"approved": True})
        self.assertIn("decision_grade_ledger_hash", package)

    # ---------- Пункт 2: осцилляторное окно ----------
    def test_kuramoto_active_window_contains_endpoints(self):
        reasoner = SemanticReasoner(self.nodes, self.edges, self.offshore)
        continuum = KuramotoContinuumEngine(self.nodes, self.edges)
        for _ in range(6):
            continuum.step_rk4()
        win = reasoner.select_active_window(continuum.theta, "A", "Ya")
        self.assertIn("A", win)
        self.assertIn("Ya", win)
        self.assertTrue(len(win) >= 2)

    def test_find_paths_with_active_window_still_finds_paths(self):
        reasoner = SemanticReasoner(self.nodes, self.edges, self.offshore)
        continuum = KuramotoContinuumEngine(self.nodes, self.edges)
        for _ in range(6):
            continuum.step_rk4()
        win = reasoner.select_active_window(continuum.theta, "A", "Ya")
        paths = reasoner.find_paths("A", "Ya", theta=continuum.theta, active_window=win)
        self.assertGreaterEqual(len(paths), 1)
        # путь лежит целиком в активном окне
        for path, _, _ in paths:
            self.assertTrue(all(n in win for n in path))

    # ---------- Пункт 4: семантика и evidence в дереве ----------
    def test_tree_has_semantics_and_evidence(self):
        reasoner = SemanticReasoner(self.nodes, self.edges, self.offshore)
        tree, _ = reasoner.build_decision_tree("A", "Ya")
        self.assertIn("oscilatory_active_window_size", tree)
        step = tree["inference_steps"][0]
        self.assertIn("semantic_interpretation", step)
        self.assertIn("evidence", step)
        self.assertTrue(step["semantic_interpretation"])
        self.assertTrue(any("Семантика" in e for e in step["evidence"]))
        self.assertTrue(any("Осцилляторная" in e for e in step["evidence"]))

    # ---------- Пункт 4: селектор бизнес-предикатов влияет на правила ----------
    def test_governance_uses_semantics(self):
        # ownership-путь через офшоры => VIOLATION
        tree_own = {
            "inference_steps": [{
                "path": ["A", "B", "Ya"],
                "predicates": ["owns", "owns"],
                "cumulative_weight": 0.5,
            }]
        }
        gov = GovernanceProvenanceEngine()
        _, verdict_own = gov.verify_policy_compliance(tree_own, {"B"})
        self.assertEqual(verdict_own, "VIOLATION")

        # НЕ-ownership путь (адресный) через офшорный узел => НЕ нарушение
        tree_addr = {
            "inference_steps": [{
                "path": ["X", "B", "Ya"],
                "predicates": ["locatedIn", "hasRegisteredOffice"],
                "cumulative_weight": 0.9,
            }]
        }
        _, verdict_addr = gov.verify_policy_compliance(tree_addr, {"B"})
        self.assertEqual(verdict_addr, "COMPLIANT")

    # ---------- Пункт 3: генератор гипотез без LLM не падает ----------
    def test_hypotheses_generator_no_crash_without_llm(self):
        gen = HypothesisGenerator()
        # LLM-клиент без API-ключа: validate вернёт [], но функция отработает
        result = gen.add_hypotheses(list(self.nodes), [list(e) for e in self.edges])
        self.assertEqual(result["status"], "ok")
        self.assertIn("candidates_considered", result)
        self.assertIsInstance(result["hypotheses_added"], list)

    # ---------- Вердикт INSUFFICIENT_DATA ----------
    def test_insufficient_data_verdict(self):
        # A имеет степень 1, C — 0: данных недостаточно для уверенного «нет связи»
        reasoner = SemanticReasoner(
            ["A", "B", "C"],
            [("A", "B", 0.9, "owns")],
            set(),
        )
        tree, _ = reasoner.build_decision_tree("A", "C")
        self.assertEqual(tree["final_verdict"], "INSUFFICIENT_DATA")

        gov = GovernanceProvenanceEngine()
        _, verdict = gov.verify_policy_compliance(tree, set())
        self.assertEqual(verdict, "INSUFFICIENT_DATA")

    def test_no_path_when_enough_data(self):
        # Два НЕсвязанных компонента, у каждого узла степень >= 2
        reasoner = SemanticReasoner(
            ["A", "B", "C", "D", "X", "Y", "Z", "W"],
            [("A", "B", 0.9, "owns"), ("A", "C", 0.8, "owns"),
             ("B", "D", 0.7, "owns"), ("C", "D", 0.6, "owns"),
             ("X", "Y", 0.9, "owns"), ("X", "Z", 0.8, "owns"),
             ("Y", "W", 0.7, "owns"), ("Z", "W", 0.6, "owns")],
            set(),
        )
        tree, _ = reasoner.build_decision_tree("A", "X")
        self.assertEqual(tree["final_verdict"], "NO_PATH")

    # ---------- Воспроизводимость решения (из ledger) ----------
    def test_solution_reproducible_from_snapshot(self):
        """Пересчёт по снимку графа даёт тот же вердикт/R/window."""
        from core.engines import MathEngine

        nodes = ["A", "B", "C", "Ya", "London", "UK", "England & Wales"]
        edges = [
            ["A", "B", 0.9, "owns"],
            ["B", "C", 0.8, "owns"],
            ["C", "Ya", 0.6, "owns"],
            ["Ya", "London", 0.9, "locatedIn"],
            ["London", "UK", 1.0, "locatedIn"],
            ["UK", "England & Wales", 1.0, "hasJurisdiction"],
        ]
        # Снимок: как если бы мы сохранили граф в момент решения
        snap = {"nodes": nodes, "edges": edges, "offshore_entities": []}

        # Первый расчёт
        reasoner1 = SemanticReasoner(snap["nodes"], snap["edges"], set())
        tree1, _ = reasoner1.build_decision_tree("A", "England & Wales")

        # «Воспроизведение» из снимка
        reasoner2 = SemanticReasoner(snap["nodes"], snap["edges"], set())
        tree2, _ = reasoner2.build_decision_tree("A", "England & Wales")

        self.assertEqual(tree1["final_verdict"], tree2["final_verdict"])
        self.assertEqual(tree1.get("kuramoto_resonance"), tree2.get("kuramoto_resonance"))
        self.assertEqual(tree1.get("oscilatory_active_window_size"), tree2.get("oscilatory_active_window_size"))

    def test_determinism_under_node_order(self):
        """Перемешивание списка узлов не меняет фазы (omega зависит от имени)."""
        nodes1 = ["A", "B", "C", "Ya"]
        nodes2 = ["Ya", "C", "A", "B"]
        edges = [("A", "B", 0.9, "owns"), ("B", "C", 0.8, "owns"), ("C", "Ya", 0.6, "owns")]

        c1 = KuramotoContinuumEngine(nodes1, edges)
        c2 = KuramotoContinuumEngine(nodes2, edges)
        for _ in range(8):
            c1.step_rk4()
            c2.step_rk4()

        for n in nodes1:
            self.assertAlmostEqual(c1.theta[n], c2.theta[n], places=6)

    # ---------- Экспорт и полный физический след ----------
    def test_package_includes_full_physical_proof(self):
        gov = GovernanceProvenanceEngine()
        pkg = gov.create_decision_grade_package(
            "A -> Ya",
            {"inference_steps": [], "final_verdict": "NO_PATH"},
            {"A": 1.0, "Ya": 2.0},
            {"approved": True},
            solver_params={"dt": 0.05, "steps": 8, "K0": 1.2},
            homeostasis={"field_entropy": 0.3},
        )
        phys = pkg["physical_proof"]
        self.assertIn("solver_params", phys)
        self.assertIn("code_hash", phys)
        self.assertIn("homeostasis_snapshot", phys)
        self.assertIn("all_phases", phys)
        self.assertEqual(phys["all_phases"]["A"], 1.0)
        self.assertEqual(len(phys["sample_phases"]), 2)

    # ---------- Компактные снимки (диффы) ----------
    def test_snapshot_diff_roundtrip(self):
        prev = {
            "nodes": ["A", "B", "C"],
            "edges": [["A", "B", 0.9, "owns"], ["B", "C", 0.8, "owns"]],
            "offshore_entities": ["B"],
        }
        cur = {
            "nodes": ["A", "B", "C", "D"],
            "edges": [["A", "B", 0.9, "owns"], ["B", "C", 0.8, "owns"], ["C", "D", 0.7, "owns"]],
            "offshore_entities": ["B", "D"],
        }
        diff = snapshot_diff(prev, cur)
        self.assertIn("D", diff["added_nodes"])
        self.assertEqual(diff["added_edges"], [["C", "D", 0.7, "owns"]])
        self.assertEqual(diff["added_offshore"], ["D"])

        restored = snapshot_apply(prev, diff)
        self.assertEqual(restored["nodes"], cur["nodes"])
        self.assertEqual(sorted(restored["edges"]), sorted(cur["edges"]))
        self.assertEqual(restored["offshore_entities"], cur["offshore_entities"])

    def test_pdf_export_generates_valid_pdf(self):
        entries = [{
            "index": 0,
            "timestamp": "2026-01-01T00:00:00",
            "hash": "a" * 64,
            "signature": "b" * 64,
            "payload": {
                "message": "Тестовый вопрос",
                "provenance_package": {
                    "physical_proof": {
                        "solver_params": {"dt": 0.05, "steps": 8, "K0": 1.2},
                        "code_hash": "abc123",
                        "sample_phases": [0.1, 0.2],
                    },
                    "symbolic_proof": {
                        "source": "A", "destination": "B",
                        "final_verdict": "OK",
                        "kuramoto_resonance": 0.9,
                        "oscilatory_active_window_size": 5,
                        "total_paths": 1,
                    },
                },
                "steps": [{"step": "reasoning"}],
            },
        }]
        pdf_bytes = ledger_to_pdf(entries)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 500)

    def test_entity_classifier(self):
        self.assertEqual(classify_entity("Apple Inc."), "company")
        self.assertEqual(classify_entity("Shell plc"), "company")
        self.assertEqual(classify_entity("Denis Klimenko"), "person")
        self.assertEqual(classify_entity("England & Wales"), "jurisdiction")
        self.assertEqual(classify_entity("71-75 Shelton Street, Covent Garden, London"), "address")
        self.assertEqual(classify_entity("FINMA"), "regulator")
        self.assertEqual(classify_entity("London"), "geo")

    def test_meaningful_edge_filter(self):
        # бизнес-связь между компаниями — осмысленна
        self.assertTrue(is_meaningful_edge("Apple Inc.", "owns", "NanoTech Ltd"))
        # гео-связь — осмысленна
        self.assertTrue(is_meaningful_edge("Shell", "locatedIn", "London"))
        # other-other с generic предикатом — шум
        self.assertFalse(is_meaningful_edge("Smartphone", "has", "feature"))
        # other-other с незнакомым предикатом — шум
        self.assertFalse(is_meaningful_edge("Smartphone", "introduced", "Feature"))

    def test_clean_triplets_semantic(self):
        triplets = [
            ["Apple Inc.", "owns", "NanoTech Ltd", 0.9],
            ["Smartphone", "has", "feature", 1.0],
            ["Smartphone", "introduced", "Feature", 0.8],
            ["Shell", "locatedIn", "London", 1.0],
        ]
        cleaned = clean_triplets(triplets)
        self.assertIn(["Apple Inc.", "owns", "NanoTech Ltd", 0.9], cleaned)
        self.assertIn(["Shell", "locatedIn", "London", 1.0], cleaned)
        self.assertEqual(len(cleaned), 2)

    def test_full_audit_reproducibility(self):
        """
        Полная воспроизводимость: решение, граф-снимок, физический след,
        подпись, пересчёт — всё должно сойтись.
        """
        from core.ledger import CryptoLedger

        nodes = ["A", "B", "C", "Ya", "London", "UK", "England & Wales"]
        edges = [
            ["A", "B", 0.9, "owns"],
            ["B", "C", 0.8, "owns"],
            ["C", "Ya", 0.6, "owns"],
            ["Ya", "London", 0.9, "locatedIn"],
            ["London", "UK", 1.0, "locatedIn"],
            ["UK", "England & Wales", 1.0, "hasJurisdiction"],
        ]

        # 1. рассуждение
        reasoner = SemanticReasoner(nodes, edges, set())
        tree, theta = reasoner.build_decision_tree("A", "England & Wales")

        # 2. подписываем в ledger
        ledger = CryptoLedger()
        payload = {
            "message": "проверь связь",
            "provenance_package": {
                "symbolic_proof": tree,
                "physical_proof": {"engine": "Kuramoto_RK4", "all_phases": theta},
            },
            "graph_snapshot": {"nodes": nodes, "edges": edges, "offshore_entities": []},
        }
        entry = ledger.add_entry(payload)

        # 3. верификация цепочки
        verify = ledger.verify()
        self.assertTrue(verify["valid"])

        # 4. пересчёт по снимку
        snap = payload["graph_snapshot"]
        reasoner2 = SemanticReasoner(snap["nodes"], snap["edges"], set())
        tree2, _ = reasoner2.build_decision_tree("A", "England & Wales")
        self.assertEqual(tree["final_verdict"], tree2["final_verdict"])
        self.assertEqual(tree.get("kuramoto_resonance"), tree2.get("kuramoto_resonance"))

        # 5. хэш и подпись существуют
        self.assertTrue(entry["hash"])
        self.assertTrue(entry["signature"])

    def test_coherence_avg_in_tree(self):
        reasoner = SemanticReasoner(self.nodes, self.edges, self.offshore)
        tree, _ = reasoner.build_decision_tree("A", "Ya")
        step = tree["inference_steps"][0]
        self.assertIn("coherence_avg", step)

    def test_causal_tracer(self):
        nodes = ["A", "B", "C", "Ya"]
        edges = [("A", "B", 0.9, "owns"), ("B", "C", 0.8, "owns"), ("C", "Ya", 0.6, "owns")]
        tracer = CausalTracer(nodes, edges)
        result = tracer.run("A", "Ya", active_window=nodes, proof_nodes=nodes)
        self.assertIn("perturbation", result)
        self.assertIn("noise_probe", result)
        self.assertGreaterEqual(result["perturbation"]["R0"], 0.0)
        # топ-узлы — только не-концы пути (B, C)
        top_nodes = [x["node"] for x in result["perturbation"]["top_causal_nodes"]]
        self.assertIn("B", top_nodes)
        self.assertIn("C", top_nodes)
        self.assertIn("is_robust", result["noise_probe"])

    def test_otsu_threshold(self):
        # два кластера: малые значения (шум) и большие (сигнал)
        noise = [0.01] * 100
        signal = [0.9] * 100
        values = noise + signal
        t = otsu_threshold(values)
        # порог должен разделять: шум ниже, сигнал выше
        noise_below = sum(1 for v in noise if v < t)
        signal_above = sum(1 for v in signal if v >= t)
        self.assertGreaterEqual(noise_below, 95)
        self.assertGreaterEqual(signal_above, 95)

    def test_nm_locks(self):
        import math
        theta = {"A": 0.0, "B": 0.05, "C": 1.0}
        locks = find_nm_locks(theta, list(theta.keys()), existing_edges=[("A", "C")])
        # A-B почти синфазны → lock должен быть
        pairs = {(l["subject"], l["object"]) for l in locks}
        self.assertIn(("A", "B"), pairs)

    def test_resonance_candidates(self):
        import math
        theta = {"A": 0.0, "B": 0.02, "C": 1.0, "D": 1.05}
        cands = resonance_candidates(theta, list(theta.keys()), [], min_R=0.80)
        pairs = {(c["subject"], c["object"]) for c in cands}
        self.assertIn(("A", "B"), pairs)
        self.assertIn(("C", "D"), pairs)

    def test_fixed_point_arithmetics(self):
        # roundtrip
        self.assertAlmostEqual(q_to_float(q_from_float(1.5)), 1.5, places=4)
        self.assertAlmostEqual(q_to_float(q_from_float(-0.25)), -0.25, places=4)
        # умножение: 1.5 * 2.0 = 3.0
        prod = q_to_float(q_mul(q_from_float(1.5), q_from_float(2.0)))
        self.assertAlmostEqual(prod, 3.0, places=3)
        # деление: 3.0 / 2.0 = 1.5
        quot = q_to_float(q_div(q_from_float(3.0), q_from_float(2.0)))
        self.assertAlmostEqual(quot, 1.5, places=3)

    def test_fixed_point_sin(self):
        # sin(0)=0, sin(π/2)≈1
        self.assertAlmostEqual(q_to_float(q_sin(q_from_float(0.0))), 0.0, places=4)
        self.assertAlmostEqual(q_to_float(q_sin(q_from_float(math.pi / 2))), 1.0, places=2)

    def test_goal_encode_from_text(self):
        s3 = S3GoalHyperphasor(dimension=8)
        v1 = s3.encode_from_text("Проверь связь FirstSentience с England & Wales")
        v2 = s3.encode_from_text("Проверь связь FirstSentience с England & Wales")
        v3 = s3.encode_from_text("Совершенно другой запрос о налогах")
        self.assertEqual(v1, v2)  # детерминизм
        self.assertNotEqual(v1, v3)  # разные тексты -> разные векторы
        self.assertEqual(len(v1), 8)
        self.assertTrue(all(-1.0 <= x <= 1.0 for x in v1))

    def test_two_level_audit(self):
        tree = {
            "inference_steps": [
                {"path": ["A", "B", "C"]},
                {"path": ["C", "Ya"]},
            ]
        }
        trace = {
            "perturbation": {
                "top_causal_nodes": [{"node": "A"}, {"node": "B"}, {"node": "X"}],
            }
        }
        audit = two_level_audit(tree, trace, "A", "Ya")
        self.assertEqual(audit["status"], "ok")
        self.assertIn("missing_in_resonance", audit)
        self.assertIn("extra_in_resonance", audit)
        # покрытие: A,B из proof покрыты резонансом => coverage=0.5
        self.assertGreaterEqual(audit["coverage"], 0.5)
        self.assertEqual(audit["verdict"], "COHERENT")

    def test_two_level_audit_mismatch(self):
        # длинный путь: промежуточные узлы не покрыты резонансом => coverage < 0.5
        tree = {
            "inference_steps": [
                {"path": ["A", "B", "C", "D", "E"]},
            ]
        }
        trace = {
            "perturbation": {
                "top_causal_nodes": [{"node": "A"}, {"node": "C"}],
            }
        }
        audit = two_level_audit(tree, trace, "A", "E")
        self.assertLess(audit["coverage"], 0.5)
        self.assertEqual(audit["verdict"], "MISMATCH")

    def test_backend_numpy(self):
        backend = get_backend("numpy")
        self.assertEqual(backend.name, "numpy")
        field = backend.create_field(["A", "B"], [["A", "B", 0.9, "owns"]])
        backend.step_field(field)
        phases = backend.get_phases(field)
        self.assertIn("A", phases)
        r = backend.order_parameter(field, ["A", "B"])
        self.assertGreaterEqual(r, 0.0)
        h = backend.hash_phases(field)
        self.assertEqual(len(h), 64)

    def test_regex_sensor(self):
        sensor = RegexSensor()
        facts = sensor.extract("ACME Corp owns NanoTech Ltd and is registered in Cyprus.")
        preds = {f.predicate for f in facts}
        self.assertIn("owns", preds)
        self.assertIn("registeredIn", preds)

    def test_db_sensor(self):
        sensor = DBSensor()
        sensor.set_graph(["A", "B"], [["A", "B", 0.9, "owns"]])
        facts = sensor.extract()
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0].predicate, "owns")
        self.assertTrue(facts[0].verified)

    def test_llm_sensor_verify(self):
        sensor = LLMSensor()
        # без API-ключа extract вернёт mock-триплеты; verify проверит контекст
        facts = sensor.extract("1st Formations Limited certifies address for FirstSentience.")
        for f in facts:
            accepted, conf = sensor.verify(f)
            self.assertTrue(accepted)
            self.assertGreaterEqual(conf, 0.0)

    def test_scenario_router_heuristics(self):
        router = ScenarioRouter()
        router.llm.client = None  # только эвристика
        self.assertEqual(router.route("Есть ли скрытый контроль через офшоры?")["scenario"], "aml_check")
        self.assertEqual(router.route("Составь отчёт для регулятора")["scenario"], "compliance_report")
        self.assertEqual(router.route("Сравни Apple и Shell")["scenario"], "compare_entities")
        self.assertEqual(router.route("Кто бенефициар компании?")["scenario"], "ownership_chain")
        self.assertEqual(router.route("Проверь контрагента перед сделкой")["scenario"], "due_diligence")
        self.assertEqual(router.route("Какова роль X?")["scenario"], "generic")

    def test_scenario_fallback_answer(self):
        data = {
            "query": "Проверь связь",
            "source": "A",
            "destination": "B",
            "verdict": "COMPLIANT",
            "resonance_R": 0.9,
            "total_share_pct": 50.0,
            "paths": [{"path": ["A", "B"], "weight": 0.5}],
            "two_level_audit": {"verdict": "COHERENT"},
            "hash": "abc",
        }
        # детерминированный fallback (LLM отключён)
        from core.llm import LLMClient
        llm = LLMClient()
        llm.client = None
        ans = compose_scenario_answer("aml_check", "Проверь связь", data, llm=llm)
        self.assertIn("COMPLIANT", ans)
        self.assertIn("AML CHECK", ans.upper())
        self.assertIn("50.0", ans)

    def test_entity_offshore_via_registration(self):
        edges = [["NanoTech Ltd", "Cyprus", 1.0, "registered_in"]]
        self.assertTrue(entity_offshore_status("NanoTech Ltd", edges, {"Cyprus"}))
        self.assertFalse(entity_offshore_status("Quantum Holdings Inc", edges, {"Cyprus"}))

    def test_governance_offshore_via_registration(self):
        tree = {
            "inference_steps": [{
                "path": ["Quantum Holdings Inc", "NanoTech Ltd", "FinalTarget GmbH"],
                "predicates": ["owns", "owns"],
                "cumulative_weight": 0.6,
            }]
        }
        edges = [["NanoTech Ltd", "Cyprus", 1.0, "registered_in"]]
        gov = GovernanceProvenanceEngine()
        _, verdict = gov.verify_policy_compliance(tree, {"Cyprus"}, edges=edges)
        self.assertEqual(verdict, "VIOLATION")

    def test_snapshot_diff_removals(self):
        prev = {
            "nodes": ["A", "B", "C"],
            "edges": [["A", "B", 0.9, "owns"], ["B", "C", 0.8, "owns"]],
            "offshore_entities": ["B"],
        }
        cur = {
            "nodes": ["A", "B"],
            "edges": [["A", "B", 0.9, "owns"]],
            "offshore_entities": [],
        }
        diff = snapshot_diff(prev, cur)
        self.assertIn("C", diff["removed_nodes"])
        self.assertEqual(diff["removed_offshore"], ["B"])
        restored = snapshot_apply(prev, diff)
        self.assertEqual(restored, cur)


if __name__ == "__main__":
    unittest.main()
