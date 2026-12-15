import unittest

from core.agent import AdvisorChatAgent
from core.engines import MathEngine, SemanticProbe
from core.ontology import OntologyEngine
from core.hypotheses import HypothesisGenerator, _is_noise
from core.filters import clean_triplets, is_noise_predicate


class TestChatFlow(unittest.TestCase):
    """F1: Интеграционные тесты полного цикла агента."""

    def setUp(self):
        self.nodes = ["A", "B", "C", "D", "Ya"]
        self.edges = [
            ["A", "B", 0.9, "owns"],
            ["B", "C", 0.8, "owns"],
            ["C", "Ya", 0.6, "owns"],
            ["A", "D", 0.2, "owns"],
            ["D", "Ya", 0.3, "owns"],
        ]
        self.offshore = {"B", "C"}
        self.agent = AdvisorChatAgent(self.nodes, self.edges, self.offshore)
        # Отключаем LLM в тестах (эвристика) — быстро и детерминированно
        self.agent.task_parser.llm.client = None
        self.agent.intent_router.llm.client = None
        self.agent.scenario_router.llm.client = None
        # Заглушки внешних сервисов (сеть/LLM) — тесты проверяют логику
        self.agent.research.run = lambda *a, **k: {
            "added": [], "queries": [], "snippets_found": 0, "notes": []}
        self.agent.hypotheses.add_hypotheses = lambda *a, **k: {
            "status": "ok", "candidates_considered": 0, "hypotheses_added": []}

    def test_investigate(self):
        result = self.agent.handle_message("Есть ли скрытый контроль А над Я?")
        self.assertIn("answer", result)
        self.assertEqual(result["provenance_package"]["symbolic_proof"]["final_verdict"], "VIOLATION")
        self.assertIn("ledger", dir(self.agent))  # ledger существует

    def test_calculate_share(self):
        result = self.agent.handle_message("Какая доля контроля у А в Я?")
        share = result["math_share"]
        self.assertAlmostEqual(share["total_share"], 0.492, places=3)
        self.assertEqual(share["paths_found"], 2)

    def test_math_engine(self):
        eng = MathEngine(self.nodes, self.edges)
        share = eng.compute_share("A", "Ya")
        self.assertAlmostEqual(share["total_share"], 0.492, places=3)

    def test_semantic_probe_deduplication(self):
        edges = [
            ["A", "B", 0.9, "owns"],
            ["a", "b", 0.8, "owns"],
            ["A", "B", 0.7, "owns"],
        ]
        dedup, stats = SemanticProbe.deduplicate_edges(edges)
        self.assertEqual(len(dedup), 1)
        self.assertEqual(dedup[0][2], 0.9)  # максимальный вес

    def test_monitoring_insufficient_history(self):
        # принудительно пустой ledger -> ветка «недостаточно истории»
        self.agent.ledger.entries = []
        result = self.agent._handle_monitoring("Что изменилось?", [])
        self.assertIn("answer", result)
        self.assertIn("недостаточно", result["answer"].lower())

    def test_force_scenario_invalid(self):
        result = self.agent.handle_message("Проверь связь А с Б", force_scenario="несуществующий")
        self.assertIn("Неизвестный сценарий", result["answer"])

    def test_no_false_compliant_when_no_path(self):
        """Критический тест: нет пути -> вердикт НЕ COMPLIANT, а NO_PATH."""
        from core.governance import GovernanceProvenanceEngine

        tree_no_paths = {
            "source": "FirstSentience",
            "destination": "МИ-6",
            "total_paths": 0,
            "inference_steps": [],
        }
        gov = GovernanceProvenanceEngine()
        audited, verdict = gov.verify_policy_compliance(tree_no_paths, {"B", "C"})
        self.assertEqual(verdict, "NO_PATH")
        self.assertEqual(audited, [])

    def test_missing_entity_not_fabricated(self):
        """Сущность без данных не должна порождать расследование с ложной парой."""
        agent = AdvisorChatAgent(
            ["FirstSentience", "SheltonStreet", "МИ-6"],
            [["FirstSentience", "SheltonStreet", 0.99, "hasRegisteredOffice"]],
            set(),
        )
        # «МИ-6» есть в списке узлов, но без рёбер — нужно MISSING
        pair = agent._resolve_pair({"source": "FirstSentience", "destination": "МИ-6"},
                                   "Проверь связь FirstSentience с МИ-6",
                                   ["МИ-6"])
        self.assertEqual(pair, ("__MISSING__", "МИ-6"))

    def test_merge_duplicate_nodes(self):
        """Вариант 1: слияние дубликатов узлов."""
        nodes = ["FirstSentience", "FIRSTSENTIENCE LTD", "SheltonStreet"]
        edges = [
            ["FIRSTSENTIENCE LTD", "SheltonStreet", 0.99, "hasRegisteredOffice"],
            ["FirstSentience", "SheltonStreet", 0.99, "hasRegisteredOffice"],
        ]
        new_nodes, new_edges, stats, _ = SemanticProbe.merge_duplicate_nodes(nodes, edges)
        self.assertEqual(stats["nodes_merged"], 1)
        self.assertEqual(len(new_nodes), 2)
        self.assertEqual(len(new_edges), 1)
        self.assertEqual(new_edges[0][0], "FIRSTSENTIENCE LTD")

    def test_ontology_enrich_creates_jurisdiction_path(self):
        """Вариант 2: онтология связывает адрес -> город -> страна -> юрисдикция."""
        nodes = ["FirstSentience", "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ"]
        edges = [["FirstSentience", "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ", 1.0, "usesRegisteredOfficeAddress"]]
        ont = OntologyEngine()
        new_nodes, new_edges, added = ont.enrich(nodes, edges)
        self.assertIn("London", new_nodes)
        self.assertIn("United Kingdom", new_nodes)
        self.assertIn("England & Wales", new_nodes)
        # путь FirstSentience -> адрес -> London -> UK -> England & Wales
        me = MathEngine(new_nodes, new_edges)
        paths = me.find_paths("FirstSentience", "England & Wales", max_depth=5)
        self.assertGreaterEqual(len(paths), 1)

    def test_hypothesis_noise_filter(self):
        """Вариант 3: фильтр шумовых узлов."""
        self.assertTrue(_is_noise("table of contents"))
        self.assertTrue(_is_noise("Cookie statement"))
        self.assertFalse(_is_noise("FirstSentience"))

    def test_filters_clean_noise_triplets(self):
        """Фильтр ингестии: шумовые предикаты и сущности отбрасываются."""
        triplets = [
            ["Page", "has", "section", 1.0],
            ["Offshore Company", "is", "company", 1.0],
            ["Cookie statement", "provides", "info", 1.0],
            ["FirstSentience", "owns", "NanoTech Ltd", 0.9],
        ]
        cleaned = clean_triplets(triplets)
        self.assertIn(["FirstSentience", "owns", "NanoTech Ltd", 0.9], cleaned)
        self.assertEqual(len(cleaned), 1)
        self.assertTrue(is_noise_predicate("has"))
        self.assertTrue(is_noise_predicate("provides"))
        self.assertFalse(is_noise_predicate("owns"))

    def test_hypothesis_business_candidates(self):
        """Вариант 3: кандидаты — только бизнес-узлы, без исключений."""
        nodes = ["A", "B", "C", "Table of contents"]
        edges = [
            ["A", "B", 0.9, "owns"],
            ["B", "C", 0.8, "owns"],
        ]
        gen = HypothesisGenerator()
        cands = gen.find_candidates(nodes, edges, max_active=10, top_k=5)
        for (a, b), r in cands:
            self.assertNotEqual(a, b)
            self.assertNotEqual(a, "Table of contents")
            self.assertNotEqual(b, "Table of contents")
            self.assertTrue(0 <= r <= 1)


if __name__ == "__main__":
    unittest.main()
