"""Test automatici della PoC AI-TRUST (unittest, libreria standard)."""

from __future__ import annotations

import copy
import json
import unittest
from collections import Counter
from datetime import date

import logic
import synthetic_data as sd


def core_systems() -> list:
    return [s for s in sd.load_systems() if s["system_id"] in sd.CORE_SYSTEM_IDS]


class DatasetTests(unittest.TestCase):
    """Nucleo di riferimento R01–R12: valori della matrice del brief."""

    def setUp(self) -> None:
        self.systems = sd.load_systems()
        self.reviews = sd.load_reviews(core_only=True)
        self.use_case = sd.load_use_case()

    def test_dataset_is_valid(self) -> None:
        self.assertEqual(logic.validate_dataset(self.systems, sd.load_reviews(), [self.use_case],
                                                sd.load_protocols(), sd.load_experiments()), [])

    def test_conflicts_of_interest(self) -> None:
        declared = {r["review_id"]: r["conflict_of_interest"] for r in self.reviews
                    if r["conflict_of_interest"] != logic.NO_CONFLICT}
        self.assertEqual(set(declared), {"R05", "R11"})
        broken = copy.deepcopy(self.reviews)
        broken[0]["conflict_of_interest"] = "Incentivo per la recensione"
        self.assertTrue(any("senza descrizione" in e for e in logic.validate_dataset(self.systems, broken)))
        broken[0]["conflict_of_interest"] = "Altro"
        self.assertTrue(any("conflitto di interesse non ammesso" in e
                            for e in logic.validate_dataset(self.systems, broken)))

    def test_conflict_check_in_editorial_checks(self) -> None:
        for r in self.reviews:
            names = [c["check"] for c in r["editorial_checks"]]
            self.assertIn("Dichiarazione dei conflitti di interesse", names)

    def test_provider_information_is_declared(self) -> None:
        for s in self.systems:
            self.assertIn("ai_act_category_declared", s)
            self.assertIn(s["system_type"], logic.SYSTEM_TYPES)

    def test_counts(self) -> None:
        self.assertEqual(len(core_systems()), 3)
        self.assertEqual(len(self.reviews), 12)
        self.assertEqual(list(sd.CORE_REVIEW_IDS), [f"R{i:02d}" for i in range(1, 13)])

    def test_unique_identifiers(self) -> None:
        ids = [r["review_id"] for r in self.reviews]
        self.assertEqual(len(ids), len(set(ids)))
        sys_ids = [s["system_id"] for s in self.systems]
        self.assertEqual(len(sys_ids), len(set(sys_ids)))

    def test_duplicate_identifier_detected(self) -> None:
        reviews = self.reviews + [copy.deepcopy(self.reviews[0])]
        self.assertIn("Identificativi delle recensioni non univoci", logic.validate_dataset(self.systems, reviews))

    def test_system_references(self) -> None:
        system_ids = {s["system_id"] for s in self.systems}
        self.assertTrue(all(r["system_id"] in system_ids for r in self.reviews))
        broken = copy.deepcopy(self.reviews)
        broken[0]["system_id"] = "SYS-99"
        self.assertTrue(any("sistema inesistente" in e for e in logic.validate_dataset(self.systems, broken)))

    def test_four_reviews_per_system(self) -> None:
        self.assertEqual(Counter(r["system_id"] for r in self.reviews), {"SYS-01": 4, "SYS-02": 4, "SYS-03": 4})

    def test_familiarity_distribution(self) -> None:
        self.assertEqual(Counter(r["ai_familiarity"] for r in self.reviews), {"Bassa": 4, "Media": 4, "Alta": 4})

    def test_familiarity_distinct_from_user_type(self) -> None:
        # C1 (tipologia di utente) e C2 (familiarità con l'IA) sono rilevate separatamente.
        levels = dict(zip(logic.USER_TYPES, logic.LEVELS))
        self.assertTrue(any(r["ai_familiarity"] != levels[r["user_type"]] for r in self.reviews))

    def test_form_vocabularies(self) -> None:
        for r in sd.load_reviews():
            self.assertIn(r["usage_domain"], logic.USAGE_DOMAINS)
            self.assertTrue(set(r["main_functions"]) <= set(logic.MAIN_FUNCTIONS))
            self.assertIn(r["frequency_of_use"], logic.FREQUENCIES)
            self.assertIn(r["user_type"], logic.USER_TYPES)
            self.assertIn(r["final_judgment"], logic.FINAL_JUDGMENTS)
            self.assertEqual(len([f for f in logic.RATING_FIELDS if f in r]), 6)
        broken = copy.deepcopy(self.reviews)
        broken[0]["usage_domain"] = "Altro"
        broken[0]["usage_domain_other"] = ""
        self.assertTrue(any("Altro" in e for e in logic.validate_dataset(self.systems, broken)))

    def test_status_distribution(self) -> None:
        self.assertEqual(
            Counter(r["workflow_status"] for r in self.reviews),
            {"Pubblicata": 6, "Approvata": 2, "Inviata": 2, "In revisione": 1, "Integrazione richiesta": 1},
        )

    def test_matrix_matches_specification(self) -> None:
        expected = {
            "R01": ("SYS-01", "Bassa", "Pubblicata", "Prova controllata", "OK", "ER", "OK"),
            "R02": ("SYS-01", "Media", "Pubblicata", "Dichiarata", "NV", "NV", "NV"),
            "R03": ("SYS-01", "Alta", "Inviata", "Documentata", "NV", "NV", "NV"),
            "R04": ("SYS-01", "Bassa", "In revisione", "Prova controllata", "OK", "OK", "NV"),
            "R05": ("SYS-02", "Alta", "Pubblicata", "Prova controllata", "OK", "OK", "OK"),
            "R06": ("SYS-02", "Bassa", "Pubblicata", "Documentata", "OK", "ER", "NV"),
            "R07": ("SYS-02", "Media", "Integrazione richiesta", "Documentata", "NV", "NV", "NV"),
            "R08": ("SYS-02", "Alta", "Approvata", "Prova controllata", "OK", "OK", "ER"),
            "R09": ("SYS-03", "Media", "Pubblicata", "Prova controllata", "ER", "OK", "OK"),
            "R10": ("SYS-03", "Alta", "Pubblicata", "Dichiarata", "NV", "NV", "NV"),
            "R11": ("SYS-03", "Bassa", "Inviata", "Dichiarata", "NV", "NV", "NV"),
            "R12": ("SYS-03", "Media", "Approvata", "Prova controllata", "OK", "OK", "OK"),
        }
        for r in self.reviews:
            actual = (r["system_id"], r["ai_familiarity"], r["workflow_status"], r["evidence_type"],
                      r["criterion_c1"], r["criterion_c2"], r["criterion_c3"])
            self.assertEqual(actual, expected[r["review_id"]], r["review_id"])

    def test_ratings_in_scale_or_missing(self) -> None:
        for r in self.reviews:
            for field in logic.RATING_FIELDS:
                self.assertTrue(r[field] is None or r[field] in range(1, 6), (r["review_id"], field))
        self.assertTrue(any(r[f] is None for r in self.reviews for f in logic.RATING_FIELDS))
        broken = copy.deepcopy(self.reviews)
        broken[0]["clarity"] = 7
        self.assertTrue(any("fuori scala" in e for e in logic.validate_dataset(self.systems, broken)))

    def test_declared_reviews_not_treated_as_verified(self) -> None:
        for r in self.reviews:
            if r["evidence_type"] == "Dichiarata":
                self.assertFalse(logic.has_verified_criterion(r), r["review_id"])
        broken = copy.deepcopy(self.reviews)
        declared = next(r for r in broken if r["evidence_type"] == "Dichiarata")
        declared["criterion_c1"] = "OK"
        self.assertTrue(any("dichiarata con criteri verificati" in e
                            for e in logic.validate_dataset(self.systems, broken)))

    def test_timelines_consistent_with_status(self) -> None:
        for r in self.reviews:
            steps = {e["step"] for e in r["review_timeline"]}
            if r["workflow_status"] != "Pubblicata":
                self.assertNotIn("pubblicazione", steps, r["review_id"])
            if r["workflow_status"] not in logic.APPROVED_STATUSES:
                self.assertNotIn("approvazione", steps, r["review_id"])

    def test_inconsistent_timeline_detected(self) -> None:
        broken = copy.deepcopy(self.reviews)
        submitted = next(r for r in broken if r["workflow_status"] == "Inviata")
        submitted["review_timeline"].append({"step": "pubblicazione", "date": "2026-12-01", "outcome": "", "note": ""})
        self.assertTrue(any("incompatibile" in e for e in logic.validate_dataset(self.systems, broken)))

    def test_loaders_return_copies(self) -> None:
        reviews = sd.load_reviews()
        reviews[0]["workflow_status"] = "Inviata"
        self.assertEqual(sd.load_reviews()[0]["workflow_status"], "Pubblicata")

    def test_perception_gap_cases_present(self) -> None:
        gaps = {r["review_id"] for r in logic.find_perception_gaps(self.reviews)}
        self.assertTrue({"R01", "R06", "R09"} <= gaps)


class FilterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reviews = sd.load_reviews(core_only=True)
        self.systems = sd.load_systems()

    def test_no_filters_returns_all(self) -> None:
        self.assertEqual(len(logic.filter_reviews(self.reviews)), 12)
        self.assertEqual(len(logic.filter_reviews(self.reviews, {"system_id": []})), 12)

    def test_single_filter(self) -> None:
        result = logic.filter_reviews(self.reviews, {"system_id": ["SYS-02"]})
        self.assertEqual([r["review_id"] for r in result], ["R05", "R06", "R07", "R08"])

    def test_or_within_field(self) -> None:
        result = logic.filter_reviews(self.reviews, {"workflow_status": ["Inviata", "In revisione"]})
        self.assertEqual({r["review_id"] for r in result}, {"R03", "R04", "R11"})

    def test_combined_filters(self) -> None:
        result = logic.filter_reviews(
            self.reviews,
            {"system_id": ["SYS-03"], "evidence_type": ["Prova controllata"], "workflow_status": ["Pubblicata"]},
        )
        self.assertEqual([r["review_id"] for r in result], ["R09"])

    def test_filter_without_results(self) -> None:
        result = logic.filter_reviews(self.reviews, {"system_id": ["SYS-01"], "workflow_status": ["Approvata"]})
        self.assertEqual(result, [])

    def test_filter_systems(self) -> None:
        self.assertEqual([s["name"] for s in logic.filter_systems(self.systems)],
                         ["BandoAssist Demo", "DocuMind Demo", "FondiFacile Demo", "LexiAI Demo",
                          "ScriviPA Demo", "TabulaAI Demo"])
        self.assertEqual([s["system_id"] for s in logic.filter_systems(self.systems, query="docu")], ["SYS-03"])
        self.assertEqual(
            [s["system_id"] for s in logic.filter_systems(self.systems, functionalities=["Verifica dei requisiti"])],
            ["SYS-02", "SYS-05"],
        )
        self.assertEqual(logic.filter_systems(self.systems, query="inesistente"), [])


class IndicatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reviews = sd.load_reviews(core_only=True)
        self.systems = core_systems()

    def test_reference_kpis(self) -> None:
        kpis = logic.calculate_kpis(self.systems, self.reviews)
        self.assertEqual(kpis["systems"], 3)
        self.assertEqual(kpis["reviews"], 12)
        self.assertEqual(kpis["approved"], 8)
        self.assertEqual(kpis["published"], 6)
        self.assertEqual(kpis["published_with_verified_criterion"], 4)

    def test_published_excludes_other_statuses(self) -> None:
        published = logic.get_published_reviews(self.reviews)
        self.assertEqual({r["review_id"] for r in published}, {"R01", "R02", "R05", "R06", "R09", "R10"})
        self.assertNotIn("R08", {r["review_id"] for r in published})
        self.assertNotIn("R12", {r["review_id"] for r in published})

    def test_published_per_system(self) -> None:
        published = logic.get_published_reviews(self.reviews)
        self.assertEqual(Counter(r["system_id"] for r in published), {"SYS-01": 2, "SYS-02": 2, "SYS-03": 2})

    def test_verification_counts_on_published(self) -> None:
        result = logic.summarize_verification_results(logic.get_published_reviews(self.reviews))
        self.assertEqual(result["checks"], 11)
        self.assertEqual(result["satisfied"], 8)
        self.assertEqual(result["errors"], 3)
        self.assertEqual(result["reviews_with_verified_criterion"], 4)

    def test_nv_never_counted_as_success(self) -> None:
        all_nv = [r for r in self.reviews if not logic.has_verified_criterion(r)]
        result = logic.summarize_verification_results(all_nv)
        self.assertEqual(result["satisfied"], 0)
        self.assertEqual(result["checks"], 0)
        self.assertEqual(result["not_verified"], 3 * len(all_nv))

    def test_missing_ratings_not_counted_as_zero(self) -> None:
        summary = logic.summarize_subjective_ratings(self.reviews)
        completeness = summary["perceived_completeness"]
        self.assertEqual(completeness["distribution"][logic.MISSING_LABEL], 2)
        self.assertEqual(completeness["n_rated"], 10)
        # Valori disponibili: 2,3,3,3,3,4,4,4,4,5 -> mediana 3,5 (i mancanti non valgono zero).
        self.assertEqual(completeness["median"], 3.5)

    def test_new_form_ratings(self) -> None:
        summary = logic.summarize_subjective_ratings(self.reviews)
        self.assertEqual(summary["errors_hallucinations"]["n_rated"], 12)
        self.assertEqual(summary["human_review_need"]["median"], 3)

    def test_empty_subset(self) -> None:
        kpis = logic.calculate_kpis(self.systems, [])
        self.assertEqual(kpis["reviews"], 0)
        ratings = logic.summarize_subjective_ratings([])
        self.assertIsNone(ratings["clarity"]["median"])
        verification = logic.summarize_verification_results([])
        self.assertEqual(verification["checks"], 0)
        self.assertEqual(logic.format_ratio(0, 0), "n.d. (0 disponibili)")

    def test_count_by_keeps_zero_categories(self) -> None:
        counts = logic.count_by([], "workflow_status", logic.STATUSES)
        self.assertEqual(counts, {s: 0 for s in logic.STATUSES})
        severities = logic.count_by(self.reviews, "issue_severity", logic.SEVERITIES, logic.SEVERITY_MISSING_LABEL)
        self.assertEqual(sum(severities.values()), 12)
        self.assertEqual(severities[logic.SEVERITY_MISSING_LABEL], 4)


class WorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reviews = {r["review_id"]: r for r in sd.load_reviews(core_only=True)}

    def _states(self, review_id: str) -> dict[str, str]:
        return {s["step"]: s["state"] for s in logic.workflow_stage_states(self.reviews[review_id])}

    def test_submitted_review_not_published(self) -> None:
        states = self._states("R03")
        self.assertEqual(states["raccolta"], "Completata")
        self.assertEqual(states["pubblicazione"], "Da avviare")
        self.assertEqual(states["approvazione"], "Da avviare")

    def test_in_review(self) -> None:
        self.assertEqual(self._states("R04")["revisione_metodologica"], "In corso")

    def test_integration_requested(self) -> None:
        self.assertEqual(self._states("R07")["richiesta_integrazione"], "In attesa di risposta")
        self.assertIsNotNone(logic.get_integration_request(self.reviews["R07"]))

    def test_approved_not_published(self) -> None:
        states = self._states("R08")
        self.assertEqual(states["approvazione"], "Completata")
        self.assertEqual(states["pubblicazione"], "In attesa di pubblicazione")
        self.assertEqual(states["richiesta_integrazione"], "Non applicabile")

    def test_published_with_integration(self) -> None:
        states = self._states("R06")
        self.assertTrue(all(v == "Completata" for v in states.values()))


class PublicSummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reviews = sd.load_reviews(core_only=True)
        self.systems = {s["system_id"]: s for s in core_systems()}
        self.use_case = sd.load_use_case()

    def _summary(self, system_id: str, reviews=None):
        return logic.build_public_summary(self.systems[system_id],
                                          self.reviews if reviews is None else reviews, self.use_case)

    def test_only_published_reviews_used(self) -> None:
        summary = self._summary("SYS-02")
        self.assertEqual(summary["published_review_ids"], ["R05", "R06"])
        self.assertEqual(summary["n_published"], 2)
        # R08 (approvata, errore su C3) non deve alimentare la sintesi.
        self.assertEqual(summary["verification"]["per_criterion"]["criterion_c3"]["ER"], 0)

    def test_every_system_has_two_published(self) -> None:
        for system_id in self.systems:
            self.assertEqual(self._summary(system_id)["n_published"], 2)

    def test_denominators_with_partial_verification(self) -> None:
        summary = self._summary("SYS-02")
        c3 = summary["verification"]["per_criterion"]["criterion_c3"]
        self.assertEqual((c3["OK"], c3["ER"], c3["NV"], c3["checks"]), (1, 0, 1, 1))
        self.assertTrue(any("verificato in 1 su 2 esperienze" in line for line in summary["limits"]))

    def test_declared_only_system_part(self) -> None:
        summary = self._summary("SYS-01")
        self.assertEqual(summary["n_declared"], 1)
        self.assertEqual(summary["n_with_verified_evidence"], 1)
        self.assertIn("dichiarate", summary["narrative"])

    def test_conflicts_shown_in_public_data(self) -> None:
        summary = self._summary("SYS-02")
        self.assertEqual(summary["n_with_conflicts"], 1)
        r05 = next(r for r in self.reviews if r["review_id"] == "R05")
        self.assertEqual(logic.build_public_review_view(r05)["conflict_of_interest"],
                         "Rapporto commerciale con il fornitore")

    def test_critical_reviews_are_published(self) -> None:
        # La pubblicazione non dipende dal giudizio: tra le pubblicate ci sono errori e giudizi non positivi.
        published = logic.get_published_reviews(self.reviews)
        self.assertTrue(any(logic.find_perception_gaps(published)))
        self.assertTrue(any(r["final_judgment"] != logic.POSITIVE_JUDGMENT for r in published))

    def test_no_internal_notes_in_summary(self) -> None:
        serialized = json.dumps([self._summary(s) for s in self.systems], ensure_ascii=False)
        self.assertNotIn("NOTA INTERNA", serialized)
        for r in self.reviews:
            self.assertNotIn(r["reviewer_notes"], serialized)
            self.assertNotIn(r["synthetic_user_id"], serialized)

    def test_public_review_view_excludes_internal_fields(self) -> None:
        for r in logic.get_published_reviews(self.reviews):
            view = logic.build_public_review_view(r)
            for field in ("reviewer_notes", "review_timeline", "editorial_checks", "synthetic_user_id"):
                self.assertNotIn(field, view)
            if r["evidence_type"] == "Dichiarata":
                self.assertEqual(view["notice"], logic.DECLARED_NOTICE)

    def test_public_view_rejects_unpublished(self) -> None:
        unpublished = next(r for r in self.reviews if r["workflow_status"] == "Approvata")
        with self.assertRaises(ValueError):
            logic.build_public_review_view(unpublished)

    def test_empty_summary(self) -> None:
        summary = self._summary("SYS-01", reviews=[])
        self.assertEqual(summary["n_published"], 0)
        self.assertIsNone(summary["reference_date"])
        self.assertIn("Non sono presenti esperienze pubblicate", summary["narrative"])

    def test_narrative_mentions_errors(self) -> None:
        summary = self._summary("SYS-03")
        self.assertIn("C1", summary["narrative"])
        self.assertIn("le scadenze", summary["narrative"])

    def test_notice_always_present(self) -> None:
        self.assertEqual(self._summary("SYS-01")["notice"], logic.METHODOLOGY_NOTICE)

    def test_summary_is_deterministic(self) -> None:
        self.assertEqual(self._summary("SYS-01"), self._summary("SYS-01"))


class ExperimentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.systems = sd.load_systems()
        self.protocols = sd.load_protocols()
        self.experiments = sd.load_experiments()

    def _for(self, system_id: str) -> list:
        return [e for e in self.experiments if e["system_id"] == system_id]

    def test_experiments_valid(self) -> None:
        self.assertEqual(logic.validate_experiments(self.systems, self.protocols, self.experiments), [])

    def test_invalid_experiment_detected(self) -> None:
        broken = copy.deepcopy(self.experiments)
        broken[0]["results"][0]["passed"] = 11
        self.assertTrue(any("risultati non validi" in e
                            for e in logic.validate_experiments(self.systems, self.protocols, broken)))
        broken = copy.deepcopy(self.experiments)
        broken[0]["system_version"] = "9.9"
        self.assertTrue(any("versione" in e for e in logic.validate_experiments(self.systems, self.protocols, broken)))

    def test_wilson_interval(self) -> None:
        low, high = logic.wilson_interval(23, 30)
        self.assertAlmostEqual(low, 0.5907, places=3)
        self.assertAlmostEqual(high, 0.8821, places=3)
        self.assertEqual(logic.wilson_interval(0, 0), None)
        self.assertEqual(logic.wilson_interval(10, 10)[1], 1.0)

    def test_in_progress_experiments_excluded(self) -> None:
        summary = logic.summarize_experiments(self._for("SYS-03"), self.protocols)
        self.assertEqual(summary["robustness"]["checks"], 0)
        self.assertEqual(summary["accuracy"]["checks"], 30)

    def test_lab_profile_reference_values(self) -> None:
        lexi = logic.lab_profile(self._for("SYS-01"), self.protocols)
        self.assertTrue(lexi["complete"])
        self.assertEqual(logic.format_share(lexi["dimensions"]["accuracy"]["share"],
                                            lexi["dimensions"]["accuracy"]["interval"]), "77% (59–88%)")
        self.assertEqual((lexi["dimensions"]["robustness"]["passed"], lexi["dimensions"]["robustness"]["checks"]),
                         (13, 20))

    def test_lab_profile_has_no_aggregate_score(self) -> None:
        # Il Trust Score composito è rinviato: nessun valore unico, nessun peso.
        result = logic.lab_profile(self._for("SYS-02"), self.protocols)
        self.assertEqual(set(result), {"dimensions", "reasons", "notice", "complete"})
        self.assertFalse(hasattr(logic, "TRUST_SCORE_WEIGHTS"))
        self.assertFalse(hasattr(logic, "compute_trust_score"))

    def test_lab_profile_flags_insufficient_data(self) -> None:
        docu = logic.lab_profile(self._for("SYS-03"), self.protocols)
        self.assertFalse(docu["complete"])
        self.assertTrue(docu["dimensions"]["accuracy"]["sufficient"])
        self.assertFalse(docu["dimensions"]["robustness"]["sufficient"])
        self.assertTrue(docu["reasons"])
        self.assertFalse(logic.lab_profile([], self.protocols)["complete"])

    def test_lab_profile_single_system_only(self) -> None:
        with self.assertRaises(ValueError):
            logic.lab_profile(self.experiments, self.protocols)

    def test_lab_profile_ignores_reviews(self) -> None:
        # Le recensioni non sono un input: cambiarle non può alterare i risultati.
        before = logic.lab_profile(self._for("SYS-01"), self.protocols)
        reviews = sd.load_reviews()
        for r in reviews:
            r["perceived_reliability"] = 1
        after = logic.lab_profile(self._for("SYS-01"), self.protocols)
        self.assertEqual(before, after)
        self.assertNotIn("reviews", logic.lab_profile.__code__.co_varnames)


class ExtendedDatasetTests(unittest.TestCase):
    """Dataset completo v1.3: 6 sistemi e 48 recensioni."""

    def setUp(self) -> None:
        self.systems = sd.load_systems()
        self.reviews = sd.load_reviews()

    def test_totals(self) -> None:
        self.assertEqual(len(self.systems), 6)
        self.assertEqual(len(self.reviews), 48)
        self.assertEqual(Counter(r["system_id"] for r in self.reviews), {f"SYS-0{i}": 8 for i in range(1, 7)})

    def test_reference_kpis(self) -> None:
        kpis = logic.calculate_kpis(self.systems, self.reviews)
        self.assertEqual((kpis["approved"], kpis["published"], kpis["published_with_verified_criterion"]), (35, 30, 22))

    def test_status_distribution(self) -> None:
        self.assertEqual(Counter(r["workflow_status"] for r in self.reviews),
                         {"Pubblicata": 30, "Inviata": 6, "Approvata": 5, "In revisione": 4,
                          "Integrazione richiesta": 3})

    def test_every_system_has_five_published(self) -> None:
        published = logic.get_published_reviews(self.reviews)
        self.assertEqual(Counter(r["system_id"] for r in published), {f"SYS-0{i}": 5 for i in range(1, 7)})

    def test_verification_counts_on_published(self) -> None:
        result = logic.summarize_verification_results(logic.get_published_reviews(self.reviews))
        self.assertEqual((result["checks"], result["satisfied"], result["errors"]), (60, 41, 19))

    def test_core_reviews_unchanged(self) -> None:
        self.assertEqual(self.reviews[:12], sd.load_reviews(core_only=True))

    def test_extended_reviews_follow_rules(self) -> None:
        for r in self.reviews[12:]:
            if r["evidence_type"] == "Dichiarata":
                self.assertFalse(logic.has_verified_criterion(r), r["review_id"])
            self.assertEqual(len(r["corrections_required"]), logic.count_errors(r), r["review_id"])

    def test_perception_gaps(self) -> None:
        gaps = [r["review_id"] for r in logic.find_perception_gaps(self.reviews)]
        self.assertEqual(gaps, ["R01", "R06", "R09", "R13", "R17", "R21", "R25", "R26", "R33", "R36"])

    def test_lab_profiles(self) -> None:
        protocols, experiments = sd.load_protocols(), sd.load_experiments()
        results = {s["system_id"]: logic.lab_profile(logic.get_concluded_experiments(experiments, s["system_id"]),
                                                     protocols) for s in self.systems}
        acc = results["SYS-04"]["dimensions"]["accuracy"]
        self.assertEqual(logic.format_share(acc["share"], acc["interval"]), "80% (63–90%)")
        self.assertEqual(results["SYS-05"]["dimensions"]["robustness"]["passed"], 14)
        self.assertFalse(results["SYS-06"]["complete"])
        self.assertEqual([k for k, r in results.items() if not r["complete"]], ["SYS-03", "SYS-06"])

    def test_perception_evidence_points(self) -> None:
        points = logic.perception_evidence_points(self.reviews)
        self.assertEqual(sum(p["n"] for p in points), 31)
        surprise = {rid for p in points if p["surprise"] for rid in p["review_ids"].split(", ")}
        self.assertTrue({"R01", "R09", "R25", "R33"} <= surprise)
        self.assertTrue(all(p["perceived_reliability"] >= 4 and p["errors"] > 0 for p in points if p["surprise"]))

    def test_reviews_per_month(self) -> None:
        rows = logic.reviews_per_month(self.reviews)
        self.assertEqual(sum(r["n"] for r in rows), 48)
        self.assertEqual({r["month"] for r in rows}, {"2026-09", "2026-10", "2026-11"})


class SubmissionTests(unittest.TestCase):
    """Scheda inserita dall'utente secondo la «Scheda di recensione (CL)»."""

    TODAY = date(2026, 12, 7)

    def setUp(self) -> None:
        self.system = sd.load_systems()[0]
        self.values = {
            "system_id": "SYS-01", "usage_domain": "Ricerca", "usage_domain_other": "",
            "main_functions": ["Analisi", "Sintesi"], "frequency_of_use": "Regolare",
            "user_type": "Intermedio", "ai_familiarity": "Media", "sector": "Ufficio ricerca",
            "perceived_reliability": 4, "perceived_completeness": None, "clarity": 5,
            "errors_hallucinations": 3, "perceived_usefulness": 4, "human_review_need": 2,
            "rating_notes": {"errors_hallucinations": "Scadenza sbagliata", "clarity": "  "},
            "comment": "Veloce", "reuse_intent": "Sì, come bozza", "final_judgment": "Utilizzabile con cautela",
            "user_warnings": "", "evidence_type": "Dichiarata", "conflict_of_interest": logic.NO_CONFLICT,
            "conflict_notes": "", "no_personal_data": True,
        }

    def _build(self, **changes):
        values = {**self.values, **changes}
        return logic.build_submission(values, self.system, "U-01", self.TODAY, sd.EDITORIAL_CHECK_NAMES)

    def test_valid_submission_passes_dataset_rules(self) -> None:
        record = self._build()
        self.assertEqual(record["workflow_status"], "Inviata")
        self.assertEqual(record["observation_date"], "2026-12-07")
        self.assertEqual(record["rating_notes"], {"errors_hallucinations": "Scadenza sbagliata"})
        self.assertEqual(logic.validate_dataset(sd.load_systems(), [record]), [])

    def test_criteria_always_left_to_reviewers(self) -> None:
        record = self._build(evidence_type="Documentata")
        self.assertTrue(all(record[c] == "NV" for c in logic.CRITERIA))
        with self.assertRaises(ValueError):
            logic.build_public_review_view(record)

    def test_required_questions(self) -> None:
        empty = {**self.values, "usage_domain": None, "main_functions": [], "frequency_of_use": None,
                 "user_type": None, "ai_familiarity": None, "final_judgment": None}
        codes = {e.split(" ")[0] for e in logic.validate_submission(empty)}
        self.assertEqual(codes, {"B1", "B2", "B3", "C1", "C2", "F1"})
        with self.assertRaises(ValueError):
            self._build(final_judgment=None)

    def test_other_domain_requires_text(self) -> None:
        errors = logic.validate_submission({**self.values, "usage_domain": "Altro"})
        self.assertTrue(any("Altro" in e for e in errors))
        record = self._build(usage_domain="Altro", usage_domain_other="Cooperazione")
        self.assertEqual(record["usage_domain_other"], "Cooperazione")

    def test_conflict_requires_description(self) -> None:
        errors = logic.validate_submission({**self.values, "conflict_of_interest": "Incentivo per la recensione"})
        self.assertTrue(any("rapporto" in e for e in errors))

    def test_personal_data_detected(self) -> None:
        self.assertTrue(logic.contains_personal_data("scrivimi a mario.rossi@example.com"))
        self.assertTrue(logic.contains_personal_data("chiama il 333 123 4567"))
        self.assertFalse(logic.contains_personal_data("scadenza del 15 luglio 2030"))
        errors = logic.validate_submission({**self.values, "comment": "contatto: a@b.it"})
        self.assertTrue(any("dati personali" in e for e in errors))
        errors = logic.validate_submission({**self.values, "rating_notes": {"clarity": "tel. 333 123 4567"}})
        self.assertTrue(any("dati personali" in e for e in errors))


class V15Tests(unittest.TestCase):
    """Allineamento ai documenti di progetto (v1.5)."""

    def setUp(self) -> None:
        self.systems = sd.load_systems()
        self.reviews = sd.load_reviews()
        self.contestations = sd.load_contestations()
        self.published = logic.get_published_reviews(self.reviews)

    def test_contestations_valid(self) -> None:
        self.assertEqual(logic.validate_contestations(self.contestations, self.systems, self.reviews), [])
        self.assertEqual(Counter(c["outcome"] for c in self.contestations),
                         {"Respinta": 1, "Rettifica accolta": 1, "In valutazione": 1})

    def test_contestation_rules(self) -> None:
        broken = copy.deepcopy(self.contestations)
        broken[0]["review_id"] = "R30"  # non pubblicata
        broken[1]["decision_note"] = ""  # decisione senza motivazione
        broken[2]["system_id"] = "SYS-02"  # sistema diverso dalla recensione
        errors = logic.validate_contestations(broken, self.systems, self.reviews)
        self.assertTrue(any("pubblicate" in e for e in errors))
        self.assertTrue(any("motivazione" in e for e in errors))
        self.assertTrue(any("non riguarda" in e for e in errors))

    def test_contested_reviews_stay_published(self) -> None:
        by_id = logic.index_by_id(self.reviews, "review_id")
        for c in self.contestations:
            self.assertEqual(by_id[c["review_id"]]["workflow_status"], "Pubblicata")
        self.assertEqual([c["contestation_id"] for c in logic.contestations_for(self.contestations, "SYS-04")],
                         ["CT-01"])

    def test_search(self) -> None:
        self.assertEqual(len(self.published), 30)
        self.assertEqual(len(logic.search_reviews(self.published)), 30)
        self.assertEqual(len(logic.search_reviews(self.published, "SCADENZA")), 6)
        self.assertEqual(len(logic.search_reviews(self.published, errors_only=True)), 15)
        self.assertEqual(len(logic.search_reviews(self.published, filters={"main_functions": ["Sintesi"]})), 9)
        both = logic.search_reviews(self.published, filters={"usage_domain": ["Pubblica Amministrazione"],
                                                             "main_functions": []})
        self.assertEqual(len(both), 8)
        self.assertEqual(logic.search_reviews(self.published, "parola-che-non-esiste"), [])

    def test_proposed_options_are_marked_and_accepted(self) -> None:
        self.assertTrue(logic.PROPOSED_OPTIONS <= set(logic.SYSTEM_TYPES) | set(logic.USAGE_DOMAINS)
                        | set(logic.MAIN_FUNCTIONS))
        self.assertEqual(logic.USAGE_DOMAINS[-1], logic.OTHER)
        self.assertEqual(logic.MAIN_FUNCTIONS[-1], logic.OTHER)

    def test_duplicate_check_present(self) -> None:
        self.assertEqual(len(sd.EDITORIAL_CHECK_NAMES), 7)
        for r in self.reviews:
            self.assertEqual(len(r["editorial_checks"]), 7, r["review_id"])
            last = r["editorial_checks"][-1]["outcome"]
            self.assertEqual(last, "Non eseguito" if r["workflow_status"] == "Inviata" else "Superato")

    def test_optional_questions_in_submission_and_public_view(self) -> None:
        values = {
            "system_id": "SYS-01", "usage_domain": "Finanza", "usage_domain_other": "",
            "main_functions": ["Estrazione dati"], "frequency_of_use": "Regolare", "user_type": "Esperto",
            "ai_familiarity": "Alta", "sector": "", "perceived_reliability": 3, "rating_notes": {},
            "comment": "", "reuse_intent": "", "final_judgment": "Adatto allo scopo", "user_warnings": "",
            "improvement_suggestions": "Citare le fonti", "similar_service": "Un altro assistente",
            "evidence_type": "Dichiarata", "conflict_of_interest": logic.NO_CONFLICT, "conflict_notes": "",
            "no_personal_data": True,
        }
        record = logic.build_submission(values, self.systems[0], "U-01", date(2026, 12, 10), sd.EDITORIAL_CHECK_NAMES)
        self.assertEqual(record["improvement_suggestions"], "Citare le fonti")
        self.assertEqual(logic.validate_dataset(self.systems, [record]), [])
        errors = logic.validate_submission({**values, "similar_service": "x" * (logic.MAX_NOTE_LENGTH + 1)})
        self.assertTrue(any(e.startswith("F3") for e in errors))
        view = logic.build_public_review_view(self.published[0])
        self.assertEqual(view["improvement_suggestions"], "")


if __name__ == "__main__":
    unittest.main()
