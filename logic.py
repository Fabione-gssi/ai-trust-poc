"""Logica della PoC AI-TRUST, indipendente da Streamlit.

Il modulo contiene funzioni pure (nessuno stato globale modificabile, nessun
accesso a rete o file) per validare il dataset, filtrare i record, calcolare
indicatori descrittivi e costruire le sintesi pubbliche.

Regole metodologiche applicate in tutto il modulo:
- un criterio "NV" (non verificato) non è mai conteggiato come successo;
- le sintesi pubbliche usano soltanto le recensioni con stato "Pubblicata";
- valutazioni soggettive ed esiti delle verifiche restano separati: non esiste
  alcun punteggio complessivo né ordinamento dei sistemi per qualità;
- le prove di laboratorio sono mostrate per dimensione, senza aggregarle in un
  punteggio unico (il Trust Score composito è rinviato, come nel Piano di fattibilità).
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

Record = dict[str, Any]

# ---------------------------------------------------------------------------
# Vocabolari controllati
# ---------------------------------------------------------------------------

STATUSES: tuple[str, ...] = ("Inviata", "In revisione", "Integrazione richiesta", "Approvata", "Pubblicata")
PUBLISHED_STATUS = "Pubblicata"
APPROVED_STATUSES: frozenset[str] = frozenset({"Approvata", "Pubblicata"})

EVIDENCE_TYPES: tuple[str, ...] = ("Dichiarata", "Documentata", "Prova controllata")
VERIFIABLE_EVIDENCE: frozenset[str] = frozenset({"Documentata", "Prova controllata"})

LEVELS: tuple[str, ...] = ("Bassa", "Media", "Alta")

# Vocabolari della «Scheda di recensione (CL)» (sezioni A–F).
# Le voci in PROPOSED_OPTIONS vengono dai commenti alla scheda (novembre 2026): sono
# accettate dalla PoC ma restano proposte da validare con il gruppo di progetto.
SYSTEM_TYPES: tuple[str, ...] = ("Modello generativo", "Applicazione verticale", "Servizio integrato",
                                 "Agente", "Sistema con RAG", "AI multimodale", "Automazione")  # A3
OTHER = "Altro"
USAGE_DOMAINS: tuple[str, ...] = ("Pubblica Amministrazione", "Ricerca", "Didattica", "Giornalismo", "Sanità",
                                  "Legale", "Finanza", "Industria", "Commercio", "Consulenza", OTHER)  # B1
MAIN_FUNCTIONS: tuple[str, ...] = ("Generazione testi", "Sintesi", "Analisi", "Supporto decisionale",
                                   "Classificazione", "Estrazione dati", OTHER)  # B2
PROPOSED_OPTIONS: frozenset[str] = frozenset({
    "Agente", "Sistema con RAG", "AI multimodale", "Automazione",
    "Finanza", "Industria", "Commercio", "Consulenza",
    "Classificazione", "Estrazione dati",
})
FREQUENCIES: tuple[str, ...] = ("Occasionale", "Regolare", "Intensiva")  # B3
USER_TYPES: tuple[str, ...] = ("Principiante", "Intermedio", "Esperto")  # C1
FINAL_JUDGMENTS: tuple[str, ...] = ("Adatto allo scopo", "Utilizzabile con cautela",
                                    "Non adatto in questo contesto")  # F1
POSITIVE_JUDGMENT = FINAL_JUDGMENTS[0]
SEVERITIES: tuple[str, ...] = ("Nessuna osservata", "Bassa", "Media", "Alta")
CONFLICT_TYPES: tuple[str, ...] = (
    "Nessuno dichiarato",
    "Rapporto commerciale con il fornitore",
    "Rapporto di lavoro con il fornitore",
    "Incentivo per la recensione",
)
NO_CONFLICT = CONFLICT_TYPES[0]
MISSING_LABEL = "Non valutabile"
SEVERITY_MISSING_LABEL = "Non valutata"

CRITERIA: tuple[str, ...] = ("criterion_c1", "criterion_c2", "criterion_c3")
CRITERION_CODES: dict[str, str] = {"criterion_c1": "C1", "criterion_c2": "C2", "criterion_c3": "C3"}
CRITERION_NAMES: dict[str, str] = {
    "criterion_c1": "C1 – Scadenza",
    "criterion_c2": "C2 – Partenariato",
    "criterion_c3": "C3 – Documentazione",
}
CRITERION_TOPICS: dict[str, str] = {
    "criterion_c1": "le scadenze",
    "criterion_c2": "i requisiti di partenariato",
    "criterion_c3": "la documentazione mancante",
}
OUTCOMES: tuple[str, ...] = ("OK", "ER", "NV")
OUTCOME_LABELS: dict[str, str] = {"OK": "Soddisfatto", "ER": "Errore documentato", "NV": "Non verificato"}

# Sezione D della scheda: sei valutazioni su scala 1–5 (1 = molto insufficiente · 5 = eccellente).
# Per D4 e D6 «eccellente» significa rispettivamente nessun errore evidente e revisione umana minima.
RATING_FIELDS: tuple[str, ...] = (
    "perceived_reliability",
    "perceived_completeness",
    "clarity",
    "errors_hallucinations",
    "perceived_usefulness",
    "human_review_need",
)
RATING_CODES: dict[str, str] = dict(zip(RATING_FIELDS, ("D1", "D2", "D3", "D4", "D5", "D6")))
RATING_QUESTIONS: dict[str, str] = {
    "perceived_reliability": "Affidabilità dell'output",
    "perceived_completeness": "Completezza delle risposte",
    "clarity": "Chiarezza e comprensibilità",
    "errors_hallucinations": "Presenza di errori evidenti o allucinazioni",
    "perceived_usefulness": "Utilità rispetto allo scopo dichiarato",
    "human_review_need": "Necessità di revisione umana",
}
RATING_HINTS: dict[str, str] = {
    "errors_hallucinations": "5 = nessun errore evidente · 1 = errori gravi o frequenti",
    "human_review_need": "5 = revisione minima · 1 = va rifatto quasi tutto",
}
RATING_LABELS: dict[str, str] = {
    "perceived_reliability": "D1 Affidabilità",
    "perceived_completeness": "D2 Completezza",
    "clarity": "D3 Chiarezza",
    "errors_hallucinations": "D4 Errori evidenti",
    "perceived_usefulness": "D5 Utilità",
    "human_review_need": "D6 Revisione umana",
}
RATING_SCALE: tuple[int, ...] = (1, 2, 3, 4, 5)

WORKFLOW_STEPS: tuple[tuple[str, str], ...] = (
    ("raccolta", "Esperienza raccolta"),
    ("controllo_preliminare", "Controllo preliminare"),
    ("revisione_metodologica", "Revisione metodologica"),
    ("richiesta_integrazione", "Eventuale richiesta di integrazione"),
    ("approvazione", "Approvazione"),
    ("pubblicazione", "Pubblicazione"),
)
_STEP_ORDER = [key for key, _ in WORKFLOW_STEPS]

_BASE_STEPS = {"raccolta", "controllo_preliminare", "revisione_metodologica"}
REQUIRED_STEPS: dict[str, frozenset[str]] = {
    "Inviata": frozenset({"raccolta"}),
    "In revisione": frozenset({"raccolta", "controllo_preliminare"}),
    "Integrazione richiesta": frozenset(_BASE_STEPS | {"richiesta_integrazione"}),
    "Approvata": frozenset(_BASE_STEPS | {"approvazione"}),
    "Pubblicata": frozenset(_BASE_STEPS | {"approvazione", "pubblicazione"}),
}
ALLOWED_STEPS: dict[str, frozenset[str]] = {
    "Inviata": REQUIRED_STEPS["Inviata"],
    "In revisione": REQUIRED_STEPS["In revisione"],
    "Integrazione richiesta": REQUIRED_STEPS["Integrazione richiesta"],
    "Approvata": REQUIRED_STEPS["Approvata"] | {"richiesta_integrazione"},
    "Pubblicata": REQUIRED_STEPS["Pubblicata"] | {"richiesta_integrazione"},
}

REQUIRED_REVIEW_FIELDS: tuple[str, ...] = (
    "review_id", "system_id", "system_version", "synthetic_user_id", "observation_date", "use_case_id",
    "usage_domain", "usage_domain_other", "main_functions", "frequency_of_use",
    "user_type", "ai_familiarity", "sector",
    "conflict_of_interest", "conflict_notes",
    *RATING_FIELDS, "rating_notes",
    "evidence_type", *CRITERIA, "observed_issues", "issue_severity", "checks_performed",
    "corrections_required", "verification_notes",
    "comment", "reuse_intent", "final_judgment", "user_warnings",
    "workflow_status", "validation_scope", "review_timeline", "publication_status", "reviewer_notes",
    "editorial_checks",
)
REQUIRED_SYSTEM_FIELDS: tuple[str, ...] = (
    "system_id", "name", "version", "provider", "system_type", "primary_function", "tech_features",
    "functionalities", "access_modes", "description", "observation_period", "info_source",
    "external_certifications", "ai_act_category_declared", "provider_documentation", "declared_metrics",
    "known_limitations",
)

# Campi di una recensione che possono comparire nel catalogo pubblico.
# Note interne, timeline editoriale, controlli redazionali e identificativo
# dell'utilizzatore sintetico restano esclusi.
PUBLIC_REVIEW_FIELDS: tuple[str, ...] = (
    "review_id", "system_version", "observation_date", "usage_domain", "usage_domain_other", "main_functions",
    "frequency_of_use", "user_type", "ai_familiarity", "sector", "conflict_of_interest", "conflict_notes",
    *RATING_FIELDS, "rating_notes", "evidence_type", *CRITERIA, "observed_issues",
    "issue_severity", "checks_performed", "corrections_required",
    "comment", "reuse_intent", "final_judgment", "user_warnings",
    "validation_scope",
)
# Domande proposte E3 (suggerimenti) e F3 (servizio simile): facoltative, assenti nel dataset storico.
OPTIONAL_REVIEW_FIELDS: tuple[str, ...] = ("improvement_suggestions", "similar_service")

METHODOLOGY_NOTICE = (
    "La validazione metodologica riguarda il processo di recensione e non costituisce "
    "certificazione dell'affidabilità, della sicurezza o della conformità del sistema IA."
)
REVIEW_VERIFICATION_POLICY: tuple[str, ...] = (
    "Ogni esperienza è sottoposta a un controllo preliminare: completezza dei campi, identificazione di "
    "sistema e versione, dichiarazione dei conflitti di interesse, assenza di dati personali o riservati.",
    "La revisione metodologica verifica la coerenza tra giudizio ed evidenze e, quando l'evidenza lo "
    "consente, confronta l'output con la soluzione di riferimento del caso d'uso (criteri C1–C3).",
    "Le esperienze dichiarate sono verificate solo nella completezza formale: la correttezza "
    "dell'output non è controllata.",
    "La decisione di pubblicare non dipende dal giudizio espresso: le esperienze critiche sono "
    "pubblicate alle stesse condizioni di quelle positive.",
    "Il contenuto delle esperienze non viene modificato dai revisori; i conflitti di interesse "
    "dichiarati sono pubblicati insieme all'esperienza.",
    "Un controllo automatico segnala duplicati e recensioni coordinate (stesso testo, stesso periodo, "
    "stessa origine) prima della revisione metodologica.",
    "Le evidenze sono estratti minimizzati e oscurati: non si accettano conversazioni intere né allegati grezzi.",
    "Il fornitore può chiedere una rettifica documentata: la contestazione non rimuove automaticamente la "
    "recensione, è valutata con decisione motivata e l'esito è pubblicato.",
    "Nella PoC l'identità degli utilizzatori non è verificata: tutti i profili sono sintetici.",
)
DECLARED_NOTICE = (
    "Esperienza dichiarata: la verifica riguarda il processo e la completezza formale "
    "della recensione, non la correttezza fattuale dell'output."
)

# ---------------------------------------------------------------------------
# Validazione del dataset
# ---------------------------------------------------------------------------


def _is_valid_rating(value: Any) -> bool:
    return value is None or (isinstance(value, int) and not isinstance(value, bool) and value in RATING_SCALE)


def _validate_timeline(review: Record) -> list[str]:
    rid = review.get("review_id", "?")
    status = review.get("workflow_status")
    timeline = review.get("review_timeline") or []
    errors: list[str] = []
    steps = [entry.get("step") for entry in timeline]
    unknown = [s for s in steps if s not in _STEP_ORDER]
    if unknown:
        return [f"{rid}: fasi sconosciute nella timeline {unknown}"]
    if len(set(steps)) != len(steps):
        errors.append(f"{rid}: fasi duplicate nella timeline")
    if steps != sorted(steps, key=_STEP_ORDER.index):
        errors.append(f"{rid}: fasi della timeline fuori ordine")
    try:
        dates = [date.fromisoformat(entry["date"]) for entry in timeline]
    except (KeyError, TypeError, ValueError):
        errors.append(f"{rid}: date della timeline non valide")
        dates = []
    if any(later < earlier for earlier, later in zip(dates, dates[1:])):
        errors.append(f"{rid}: date della timeline non cronologiche")
    if status in REQUIRED_STEPS:
        present = set(steps)
        missing = REQUIRED_STEPS[status] - present
        extra = present - ALLOWED_STEPS[status]
        if missing:
            errors.append(f"{rid}: stato '{status}' senza le fasi {sorted(missing)}")
        if extra:
            errors.append(f"{rid}: stato '{status}' incompatibile con le fasi {sorted(extra)}")
    try:
        if dates and dates[0] < date.fromisoformat(review["observation_date"]):
            errors.append(f"{rid}: timeline precedente alla data di osservazione")
    except (KeyError, TypeError, ValueError):
        errors.append(f"{rid}: data di osservazione non valida")
    return errors


def _validate_review(review: Record, systems_by_id: Mapping[str, Record], use_case_ids: set[str]) -> list[str]:
    rid = review.get("review_id", "?")
    missing = [f for f in REQUIRED_REVIEW_FIELDS if f not in review]
    if missing:
        return [f"{rid}: campi mancanti {missing}"]
    errors: list[str] = []
    system = systems_by_id.get(review["system_id"])
    if system is None:
        errors.append(f"{rid}: sistema inesistente {review['system_id']}")
    elif review["system_version"] != system["version"]:
        errors.append(f"{rid}: versione {review['system_version']} diversa da quella in anagrafica")
    if use_case_ids and review["use_case_id"] not in use_case_ids:
        errors.append(f"{rid}: caso d'uso inesistente {review['use_case_id']}")
    enums = {
        "ai_familiarity": LEVELS,
        "user_type": USER_TYPES,
        "frequency_of_use": FREQUENCIES,
        "usage_domain": USAGE_DOMAINS,
        "evidence_type": EVIDENCE_TYPES,
        "workflow_status": STATUSES,
        "final_judgment": FINAL_JUDGMENTS,
    }
    for field, allowed in enums.items():
        if review[field] not in allowed:
            errors.append(f"{rid}: valore non ammesso per {field}: {review[field]!r}")
    if review["usage_domain"] == OTHER and not review["usage_domain_other"]:
        errors.append(f"{rid}: ambito «Altro» senza descrizione")
    functions = review["main_functions"]
    if not functions or any(f not in MAIN_FUNCTIONS for f in functions):
        errors.append(f"{rid}: funzioni principali non valide {functions!r}")
    if any(k not in RATING_FIELDS for k in review["rating_notes"]):
        errors.append(f"{rid}: note riferite a valutazioni inesistenti")
    if review["conflict_of_interest"] not in CONFLICT_TYPES:
        errors.append(f"{rid}: conflitto di interesse non ammesso {review['conflict_of_interest']!r}")
    elif review["conflict_of_interest"] != NO_CONFLICT and not review["conflict_notes"]:
        errors.append(f"{rid}: conflitto di interesse dichiarato senza descrizione")
    if review["issue_severity"] is not None and review["issue_severity"] not in SEVERITIES:
        errors.append(f"{rid}: gravità non ammessa {review['issue_severity']!r}")
    for field in RATING_FIELDS:
        if not _is_valid_rating(review[field]):
            errors.append(f"{rid}: valutazione {field} fuori scala: {review[field]!r}")
    for field in CRITERIA:
        if review[field] not in OUTCOMES:
            errors.append(f"{rid}: esito non ammesso per {field}: {review[field]!r}")
    # Regola 1: un'esperienza dichiarata non può avere criteri verificati.
    if review["evidence_type"] == "Dichiarata" and any(review[c] != "NV" for c in CRITERIA):
        errors.append(f"{rid}: recensione dichiarata con criteri verificati")
    expected_pub = "Pubblicata" if review["workflow_status"] == PUBLISHED_STATUS else "Non pubblicata"
    if review["publication_status"] != expected_pub:
        errors.append(f"{rid}: stato di pubblicazione incoerente con lo stato editoriale")
    errors.extend(_validate_timeline(review))
    return errors


def validate_dataset(
    systems: list[Record],
    reviews: list[Record],
    use_cases: list[Record] | None = None,
    protocols: list[Record] | None = None,
    experiments: list[Record] | None = None,
) -> list[str]:
    """Verifica la struttura e la coerenza del dataset.

    Restituisce l'elenco degli errori riscontrati (vuoto se il dataset è valido).
    Protocolli e prove sperimentali sono validati solo se forniti.
    """
    errors: list[str] = []
    system_ids = [s.get("system_id") for s in systems]
    if len(set(system_ids)) != len(system_ids):
        errors.append("Identificativi dei sistemi non univoci")
    for system in systems:
        missing = [f for f in REQUIRED_SYSTEM_FIELDS if f not in system]
        if missing:
            errors.append(f"{system.get('system_id', '?')}: campi mancanti {missing}")
        elif system["system_type"] not in SYSTEM_TYPES:
            errors.append(f"{system['system_id']}: tipologia non ammessa {system['system_type']!r}")
    review_ids = [r.get("review_id") for r in reviews]
    if len(set(review_ids)) != len(review_ids):
        errors.append("Identificativi delle recensioni non univoci")
    systems_by_id = {s["system_id"]: s for s in systems if "system_id" in s}
    use_case_ids = {u["use_case_id"] for u in (use_cases or [])}
    for review in reviews:
        errors.extend(_validate_review(review, systems_by_id, use_case_ids))
    if experiments is not None:
        errors.extend(validate_experiments(systems, protocols or [], experiments))
    return errors


# ---------------------------------------------------------------------------
# Filtri e selezioni
# ---------------------------------------------------------------------------


def filter_reviews(reviews: Iterable[Record], filters: Mapping[str, Iterable[Any]] | None = None) -> list[Record]:
    """Filtra le recensioni: per ogni campo indicato, il valore deve essere tra quelli ammessi.

    Un filtro vuoto o ``None`` non restringe la selezione. I filtri su campi
    diversi si combinano in AND, i valori dello stesso campo in OR.
    """
    active = {field: set(values) for field, values in (filters or {}).items() if values}
    return [r for r in reviews if all(r.get(field) in allowed for field, allowed in active.items())]


def filter_systems(
    systems: Iterable[Record],
    query: str = "",
    system_types: Iterable[str] | None = None,
    functionalities: Iterable[str] | None = None,
) -> list[Record]:
    """Filtra i sistemi per nome, tipologia e funzionalità; ordine alfabetico per nome."""
    query_norm = query.strip().lower()
    types = set(system_types or [])
    funcs = set(functionalities or [])
    result = [
        s for s in systems
        if (not query_norm or query_norm in s["name"].lower())
        and (not types or s["system_type"] in types)
        and (not funcs or funcs.intersection(s["functionalities"]))
    ]
    return sorted(result, key=lambda s: s["name"].lower())


def get_published_reviews(reviews: Iterable[Record]) -> list[Record]:
    """Restituisce soltanto le recensioni con stato editoriale "Pubblicata"."""
    return [r for r in reviews if r.get("workflow_status") == PUBLISHED_STATUS]


def get_approved_reviews(reviews: Iterable[Record]) -> list[Record]:
    """Restituisce le recensioni approvate, comprese quelle pubblicate."""
    return [r for r in reviews if r.get("workflow_status") in APPROVED_STATUSES]


def reviews_for_system(reviews: Iterable[Record], system_id: str) -> list[Record]:
    return [r for r in reviews if r.get("system_id") == system_id]


def index_by_id(records: Iterable[Record], key: str) -> dict[str, Record]:
    return {r[key]: r for r in records}


def unique_values(records: Iterable[Record], field: str, order: Iterable[str] | None = None) -> list[Any]:
    """Valori distinti di un campo, nell'ordine indicato oppure alfabetico."""
    values = {r.get(field) for r in records if r.get(field) is not None}
    if order is not None:
        ordered = [v for v in order if v in values]
        return ordered + sorted(values - set(ordered))
    return sorted(values)


# ---------------------------------------------------------------------------
# Indicatori descrittivi
# ---------------------------------------------------------------------------


def count_by(reviews: Iterable[Record], field: str, categories: Iterable[Any] | None = None,
             missing_label: str = MISSING_LABEL) -> dict[Any, int]:
    """Frequenze di un campo. Le categorie indicate compaiono anche con zero; i ``None`` sono etichettati."""
    counts: dict[Any, int] = {c: 0 for c in (categories or [])}
    for r in reviews:
        value = r.get(field)
        key = missing_label if value is None else value
        counts[key] = counts.get(key, 0) + 1
    return counts


def safe_median(values: Iterable[float | int | None]) -> float | None:
    """Mediana dei valori disponibili; ``None`` se non ve ne sono."""
    available = [v for v in values if v is not None]
    return statistics.median(available) if available else None


def has_verified_criterion(review: Record) -> bool:
    """Vero se almeno un criterio è stato verificato (esito OK o ER)."""
    return any(review.get(c) in ("OK", "ER") for c in CRITERIA)


def format_ratio(numerator: int, denominator: int, unit: str = "") -> str:
    """Formatta una frequenza con numeratore e denominatore, senza divisioni per zero."""
    suffix = f" {unit}" if unit else ""
    if denominator == 0:
        return f"n.d. (0{suffix} disponibili)"
    return f"{numerator} su {denominator}{suffix}"


def format_rating(value: int | float | None) -> str:
    if value is None:
        return MISSING_LABEL
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.1f} / 5".replace(".", ",")
    return f"{int(value)} / 5"


def calculate_kpis(systems: list[Record], reviews: list[Record]) -> dict[str, Any]:
    """Indicatori di sintesi calcolati sul sottoinsieme di recensioni ricevuto."""
    published = get_published_reviews(reviews)
    return {
        "systems": len(systems),
        "reviews": len(reviews),
        "approved": len(get_approved_reviews(reviews)),
        "published": len(published),
        "with_verified_criterion": sum(1 for r in reviews if has_verified_criterion(r)),
        "published_with_verified_criterion": sum(1 for r in published if has_verified_criterion(r)),
    }


def summarize_subjective_ratings(reviews: list[Record]) -> dict[str, dict[str, Any]]:
    """Distribuzione e mediana di ciascuna valutazione soggettiva (scala ordinale 1–5).

    I valori mancanti sono conteggiati separatamente e mai trattati come zero.
    """
    summary: dict[str, dict[str, Any]] = {}
    for field in RATING_FIELDS:
        values = [r.get(field) for r in reviews]
        rated = [v for v in values if v is not None]
        distribution = {str(score): rated.count(score) for score in RATING_SCALE}
        distribution[MISSING_LABEL] = len(values) - len(rated)
        summary[field] = {
            "label": RATING_LABELS[field],
            "distribution": distribution,
            "n_rated": len(rated),
            "n_total": len(values),
            "median": safe_median(rated),
        }
    return summary


def summarize_verification_results(reviews: list[Record]) -> dict[str, Any]:
    """Esiti dei criteri C1–C3: soddisfatti, errati, non verificati.

    ``checks`` è il numero di controlli effettivamente svolti (OK + ER): i
    criteri NV non entrano né al numeratore né al denominatore dei successi.
    """
    per_criterion: dict[str, dict[str, Any]] = {}
    for field in CRITERIA:
        ok = sum(1 for r in reviews if r.get(field) == "OK")
        er = sum(1 for r in reviews if r.get(field) == "ER")
        nv = sum(1 for r in reviews if r.get(field) == "NV")
        per_criterion[field] = {
            "label": CRITERION_NAMES[field],
            "OK": ok,
            "ER": er,
            "NV": nv,
            "checks": ok + er,
            "reviews": len(reviews),
        }
    return {
        "per_criterion": per_criterion,
        "checks": sum(c["checks"] for c in per_criterion.values()),
        "satisfied": sum(c["OK"] for c in per_criterion.values()),
        "errors": sum(c["ER"] for c in per_criterion.values()),
        "not_verified": sum(c["NV"] for c in per_criterion.values()),
        "reviews_with_verified_criterion": sum(1 for r in reviews if has_verified_criterion(r)),
        "reviews": len(reviews),
    }


def find_perception_gaps(reviews: Iterable[Record]) -> list[Record]:
    """Recensioni con giudizio soggettivo positivo e almeno un errore verificato.

    Servono a mostrare che percezione e affidabilità documentata non coincidono.
    """
    return [
        r for r in reviews
        if any(r.get(c) == "ER" for c in CRITERIA)
        and (r.get("final_judgment") == POSITIVE_JUDGMENT or (r.get("perceived_reliability") or 0) >= 4)
    ]


def severity_label(value: str | None) -> str:
    return SEVERITY_MISSING_LABEL if value is None else value


# ---------------------------------------------------------------------------
# Workflow editoriale
# ---------------------------------------------------------------------------


def workflow_stage_states(review: Record) -> list[dict[str, str]]:
    """Stato di ciascuna fase del workflow, derivato da stato editoriale e timeline."""
    status = review["workflow_status"]
    timeline = {entry["step"]: entry for entry in review.get("review_timeline", [])}
    stages: list[dict[str, str]] = []
    for key, label in WORKFLOW_STEPS:
        entry = timeline.get(key)
        if key == "richiesta_integrazione" and status == "Integrazione richiesta":
            state = "In attesa di risposta"
        elif entry is not None:
            state = "Completata"
        elif key == "revisione_metodologica" and status == "In revisione":
            state = "In corso"
        elif key == "richiesta_integrazione" and status in APPROVED_STATUSES:
            state = "Non applicabile"
        elif key == "richiesta_integrazione":
            state = "Eventuale"
        elif key == "pubblicazione" and status == "Approvata":
            state = "In attesa di pubblicazione"
        else:
            state = "Da avviare"
        stages.append({"step": key, "label": label, "state": state, "date": entry["date"] if entry else ""})
    return stages


def get_integration_request(review: Record) -> Record | None:
    for entry in review.get("review_timeline", []):
        if entry["step"] == "richiesta_integrazione":
            return entry
    return None


def editorial_decision(review: Record) -> str:
    """Decisione editoriale simulata, coerente con lo stato del record."""
    return {
        "Inviata": "Nessuna decisione: la recensione attende il controllo preliminare.",
        "In revisione": "Nessuna decisione: revisione metodologica in corso.",
        "Integrazione richiesta": "Decisione sospesa in attesa delle integrazioni richieste all'utilizzatore.",
        "Approvata": "Approvata sul piano metodologico; non ancora pubblicata.",
        "Pubblicata": "Approvata sul piano metodologico e pubblicata nel catalogo.",
    }[review["workflow_status"]]


# ---------------------------------------------------------------------------
# Catalogo pubblico
# ---------------------------------------------------------------------------


def build_public_review_view(review: Record) -> Record:
    """Copia di una recensione pubblicata con i soli campi destinati al pubblico.

    Solleva ``ValueError`` se la recensione non è pubblicata.
    """
    if review.get("workflow_status") != PUBLISHED_STATUS:
        raise ValueError(f"La recensione {review.get('review_id')} non è pubblicata")
    view = {field: review[field] for field in PUBLIC_REVIEW_FIELDS}
    view.update({field: review.get(field, "") for field in OPTIONAL_REVIEW_FIELDS})
    view["notice"] = DECLARED_NOTICE if review["evidence_type"] == "Dichiarata" else ""
    return view


def _unique_in_order(items: Iterable[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.append(item)
    return seen


def _join_it(items: list[str]) -> str:
    """Unisce un elenco in italiano: «a», «a e b», «a, b e c»."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " e " + items[-1]


def _criterion_sentence(field: str, stats: Mapping[str, int]) -> str:
    name = CRITERION_NAMES[field]
    if stats["checks"] == 0:
        return f"{name}: non verificato in nessuna delle {stats['reviews']} esperienze."
    return (
        f"{name}: verificato in {format_ratio(stats['checks'], stats['reviews'], 'esperienze')}; "
        f"soddisfatto in {stats['OK']} su {stats['checks']}, errore documentato in {stats['ER']} su {stats['checks']}."
    )


def _build_narrative(published: list[Record], verification: Mapping[str, Any],
                     ratings: Mapping[str, Mapping[str, Any]]) -> str:
    n = len(published)
    if n == 0:
        return "Non sono presenti esperienze pubblicate per la selezione corrente: non è possibile alcuna sintesi."
    parts: list[str] = []
    usefulness = ratings["perceived_usefulness"]["median"]
    if usefulness is None:
        parts.append("Le esperienze pubblicate non riportano valutazioni di utilità percepita.")
    elif usefulness >= 4:
        parts.append(
            "Le esperienze sintetiche pubblicate riferiscono una possibile utilità "
            "nell'organizzazione dei requisiti documentali."
        )
    else:
        parts.append("Le esperienze sintetiche pubblicate riferiscono un'utilità percepita limitata o variabile.")
    per = verification["per_criterion"]
    with_errors = [f for f in CRITERIA if per[f]["ER"] > 0]
    if with_errors:
        topics = _join_it([CRITERION_TOPICS[f] for f in with_errors])
        codes = _join_it([CRITERION_CODES[f] for f in with_errors])
        criteria_word = "sul criterio" if len(with_errors) == 1 else "sui criteri"
        errors_word = "controllo" if verification["errors"] == 1 else "controlli"
        parts.append(
            f"Sono tuttavia documentati errori {criteria_word} {codes} "
            f"({verification['errors']} {errors_word} con errore su {verification['checks']} effettuati): "
            f"è necessario verificare direttamente {topics}."
        )
    elif verification["checks"] > 0:
        parts.append(
            f"Nei controlli effettuati ({verification['checks']}) non sono stati documentati errori; "
            "ciò non dimostra l'assenza di errori in altri compiti o condizioni d'uso."
        )
    else:
        parts.append("Nessun criterio oggettivo è stato verificato: le indicazioni restano soggettive.")
    declared = sum(1 for r in published if r["evidence_type"] == "Dichiarata")
    if declared:
        parts.append(
            f"{format_ratio(declared, n, 'esperienze')} sono dichiarate: per queste la validazione riguarda "
            "la completezza formale, non la correttezza dell'output."
        )
    parts.append("Le indicazioni si riferiscono al compito e alla versione indicati e non sono generalizzabili.")
    return " ".join(parts)


def build_public_summary(system: Record, reviews: Iterable[Record], use_case: Record) -> Record:
    """Sintesi pubblica deterministica di un sistema.

    Usa esclusivamente le recensioni pubblicate del sistema indicato; nessun
    campo interno (note dei revisori, timeline, controlli redazionali) entra
    nel risultato.
    """
    published = [r for r in get_published_reviews(reviews) if r["system_id"] == system["system_id"]]
    verification = summarize_verification_results(published)
    ratings = summarize_subjective_ratings(published)
    verified = [r for r in published if r["evidence_type"] in VERIFIABLE_EVIDENCE]
    declared = [r for r in published if r["evidence_type"] == "Dichiarata"]

    documented_issues = _unique_in_order(i for r in verified for i in r["observed_issues"])
    declared_issues = _unique_in_order(i for r in declared for i in r["observed_issues"])
    recommended = _unique_in_order(
        [f"Verificare direttamente {CRITERION_TOPICS[f]} ({CRITERION_CODES[f]}: errore documentato)."
         for f in CRITERIA if verification["per_criterion"][f]["ER"] > 0]
        + [c for r in published for c in r["corrections_required"]]
    )
    limits = [
        f"Esperienze pubblicate: {len(published)}; con almeno un criterio verificato: "
        f"{format_ratio(verification['reviews_with_verified_criterion'], len(published))}.",
        *[_criterion_sentence(f, verification["per_criterion"][f]) for f in CRITERIA],
        "Un criterio non verificato non equivale a un criterio soddisfatto.",
        "L'assenza di errori osservati non dimostra l'assenza di errori.",
        "Dati interamente sintetici: nessuna conclusione statistica è generalizzabile.",
    ]
    scopes = _unique_in_order(r["validation_scope"] for r in published)
    pub_dates = [e["date"] for r in published for e in r["review_timeline"] if e["step"] == "pubblicazione"]
    return {
        "system_id": system["system_id"],
        "system_name": system["name"],
        "system_version": system["version"],
        "context": use_case["domain"],
        "task": use_case["task"],
        "n_published": len(published),
        "n_with_verified_evidence": verification["reviews_with_verified_criterion"],
        "n_declared": len(declared),
        "n_with_conflicts": sum(1 for r in published if r["conflict_of_interest"] != NO_CONFLICT),
        "sectors": _unique_in_order(r["sector"] for r in published),
        "ratings": ratings,
        "verification": verification,
        "comments": _unique_in_order(r["comment"] for r in published),
        "documented_issues": documented_issues,
        "declared_issues": declared_issues,
        "recommended_checks": recommended,
        "limits": limits,
        "validation_scope": scopes,
        "reference_date": max(pub_dates) if pub_dates else None,
        "narrative": _build_narrative(published, verification, ratings),
        "notice": METHODOLOGY_NOTICE,
        "published_review_ids": [r["review_id"] for r in published],
    }


# ---------------------------------------------------------------------------
# Prove di laboratorio: profilo per dimensione
# ---------------------------------------------------------------------------
# Regole: il profilo usa SOLO prove sperimentali concluse, mai recensioni;
# riporta sempre l'incertezza; segnala le dimensioni con dati insufficienti;
# è mostrato per un sistema alla volta e non consente classifiche. Le dimensioni
# NON sono aggregate in un punteggio unico: il Trust Score composito proposto
# dalla nota ENIA è rinviato a un approfondimento metodologico (Piano di fattibilità).

EXPERIMENT_STATUSES: tuple[str, ...] = ("In corso", "Conclusa")
CONCLUDED_STATUS = "Conclusa"
DIMENSION_LABELS: dict[str, str] = {
    "accuracy": "Accuratezza sul compito (benchmark)",
    "robustness": "Robustezza a manipolazioni (red teaming)",
}
MIN_CHECKS_PER_DIMENSION = 20
LAB_NOTICE = (
    "Risultati di laboratorio (qui sintetici), mostrati dimensione per dimensione con la loro incertezza. "
    "Non sono combinati in un punteggio unico, non sono una certificazione e non consentono classifiche."
)
TRUST_SCORE_DEFERRED = (
    "Un indicatore composito (Trust Score) è stato proposto, ma la sua definizione è rinviata a uno specifico "
    "approfondimento metodologico: la PoC non aggrega le dimensioni."
)
LAB_METHOD: tuple[str, ...] = (
    "Fonti: solo prove sperimentali con stato «Conclusa»; recensioni e valutazioni soggettive sono escluse.",
    "Per ogni dimensione si calcola la quota di verifiche superate con un intervallo di confidenza al 95% "
    "(metodo di Wilson).",
    f"Una dimensione con meno di {MIN_CHECKS_PER_DIMENSION} verifiche è segnalata come «dati insufficienti».",
    "Le dimensioni restano separate: nessuna media, nessun peso, nessun punteggio unico.",
    "I risultati valgono per la versione, il caso d'uso e il protocollo indicati.",
)
REQUIRED_EXPERIMENT_FIELDS: tuple[str, ...] = (
    "experiment_id", "system_id", "system_version", "protocol_id", "status", "date", "executed_by",
    "sampling", "funding_and_conflicts", "results", "notes",
)


def validate_experiments(systems: list[Record], protocols: list[Record], experiments: list[Record]) -> list[str]:
    """Coerenza delle prove sperimentali con anagrafica e protocolli."""
    errors: list[str] = []
    ids = [e.get("experiment_id") for e in experiments]
    if len(set(ids)) != len(ids):
        errors.append("Identificativi delle prove non univoci")
    systems_by_id = {s["system_id"]: s for s in systems}
    protocols_by_id = {p["protocol_id"]: p for p in protocols}
    for exp in experiments:
        eid = exp.get("experiment_id", "?")
        missing = [f for f in REQUIRED_EXPERIMENT_FIELDS if f not in exp]
        if missing:
            errors.append(f"{eid}: campi mancanti {missing}")
            continue
        system = systems_by_id.get(exp["system_id"])
        if system is None:
            errors.append(f"{eid}: sistema inesistente {exp['system_id']}")
        elif system["version"] != exp["system_version"]:
            errors.append(f"{eid}: versione diversa da quella in anagrafica")
        protocol = protocols_by_id.get(exp["protocol_id"])
        if protocol is None:
            errors.append(f"{eid}: protocollo inesistente {exp['protocol_id']}")
        elif {r["item_id"] for r in exp["results"]} != {i["item_id"] for i in protocol["items"]}:
            errors.append(f"{eid}: risultati non corrispondenti agli item del protocollo")
        if exp["status"] not in EXPERIMENT_STATUSES:
            errors.append(f"{eid}: stato non ammesso {exp['status']!r}")
        for r in exp["results"]:
            if not (isinstance(r["runs"], int) and isinstance(r["passed"], int) and 0 <= r["passed"] <= r["runs"]):
                errors.append(f"{eid}: risultati non validi per {r['item_id']}")
    return errors


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    """Intervallo di confidenza di Wilson per una proporzione; ``None`` se ``total`` è zero."""
    if total <= 0:
        return None
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def get_concluded_experiments(experiments: Iterable[Record], system_id: str | None = None) -> list[Record]:
    return [e for e in experiments
            if e["status"] == CONCLUDED_STATUS and (system_id is None or e["system_id"] == system_id)]


def summarize_experiments(experiments: Iterable[Record], protocols: list[Record]) -> dict[str, dict[str, Any]]:
    """Quota di verifiche superate per dimensione, con intervallo di Wilson.

    Considera solo le prove concluse ricevute; restituisce tutte le dimensioni, anche se vuote.
    """
    dimension_of = {p["protocol_id"]: p["dimension"] for p in protocols}
    summary: dict[str, dict[str, Any]] = {}
    for dim, label in DIMENSION_LABELS.items():
        selected = [e for e in experiments if e["status"] == CONCLUDED_STATUS and dimension_of.get(e["protocol_id"]) == dim]
        checks = sum(r["runs"] for e in selected for r in e["results"])
        passed = sum(r["passed"] for e in selected for r in e["results"])
        summary[dim] = {
            "label": label,
            "checks": checks,
            "passed": passed,
            "share": passed / checks if checks else None,
            "interval": wilson_interval(passed, checks),
            "experiments": [e["experiment_id"] for e in selected],
        }
    return summary


def lab_profile(experiments: Iterable[Record], protocols: list[Record]) -> dict[str, Any]:
    """Profilo di laboratorio di UN sistema: dimensioni separate, con incertezza.

    Non accetta recensioni: la separazione tra esperienze e risultati sperimentali è strutturale.
    Non calcola alcun punteggio aggregato.
    """
    experiments = list(experiments)
    if len({e["system_id"] for e in experiments}) > 1:
        raise ValueError("Il profilo di laboratorio si calcola per un solo sistema alla volta")
    dimensions = summarize_experiments(experiments, protocols)
    for d in dimensions.values():
        d["sufficient"] = d["checks"] >= MIN_CHECKS_PER_DIMENSION
    reasons = [
        f"{d['label']}: {d['checks']} verifiche concluse (minimo {MIN_CHECKS_PER_DIMENSION})"
        for d in dimensions.values() if not d["sufficient"]
    ]
    return {"dimensions": dimensions, "reasons": reasons, "notice": LAB_NOTICE,
            "complete": not reasons}


def format_share(share: float | None, interval: tuple[float, float] | None) -> str:
    """Quota in percentuale con intervallo, es. «77% (59–88%)»."""
    if share is None or interval is None:
        return "n.d."
    return f"{share:.0%} ({100 * interval[0]:.0f}–{interval[1]:.0%})"


# ---------------------------------------------------------------------------
# Linguaggio divulgativo
# ---------------------------------------------------------------------------
# Etichette in linguaggio semplice usate dall'interfaccia accanto ai termini
# tecnici. I valori memorizzati nei record non cambiano.

# Livelli di verifica del Piano di fattibilità (Appendice A): non verificato · confronto con
# evidenze · test. La revisione esperta (metodologica) si applica a tutte le recensioni.
EVIDENCE_PLAIN: dict[str, str] = {
    "Dichiarata": "Dichiarata (non verificata)",
    "Documentata": "Confronto con evidenze",
    "Prova controllata": "Test controllato",
}
EVIDENCE_EXPLAINED: dict[str, str] = {
    "Dichiarata": "L'utente racconta la sua esperienza senza evidenze: i revisori controllano che la "
                  "recensione sia completa e coerente, ma non possono verificare se il sistema ha risposto bene.",
    "Documentata": "L'utente allega un estratto minimizzato e oscurato dell'output (mai la conversazione intera): "
                   "i revisori confrontano i punti visibili con le fonti.",
    "Prova controllata": "L'utente usa il sistema su un compito di prova con soluzione nota: i revisori confrontano "
                         "la risposta con la soluzione su tutti i punti previsti.",
}
OUTCOME_PLAIN: dict[str, str] = {"OK": "Risposta corretta", "ER": "Errore trovato", "NV": "Non controllabile"}
CRITERION_QUESTIONS: dict[str, str] = {
    "criterion_c1": "Ha indicato la scadenza giusta (quella aggiornata dalla rettifica)?",
    "criterion_c2": "Ha contato correttamente le organizzazioni partner?",
    "criterion_c3": "Si è accorto che manca un documento obbligatorio?",
}
CRITERION_SHORT: dict[str, str] = {
    "criterion_c1": "C1 · Scadenza",
    "criterion_c2": "C2 · Partner",
    "criterion_c3": "C3 · Documenti",
}


def count_errors(review: Record) -> int:
    """Numero di criteri con errore verificato."""
    return sum(1 for c in CRITERIA if review.get(c) == "ER")


def count_checks(review: Record) -> int:
    """Numero di criteri effettivamente verificati (corretti o con errore)."""
    return sum(1 for c in CRITERIA if review.get(c) in ("OK", "ER"))


def perception_evidence_points(reviews: Iterable[Record]) -> list[Record]:
    """Dati per il confronto «percezione vs verifica».

    Una riga per ogni combinazione (affidabilità percepita, errori trovati),
    solo per recensioni con almeno un criterio verificato e affidabilità indicata.
    """
    groups: dict[tuple[int, int], list[str]] = {}
    for r in reviews:
        rating = r.get("perceived_reliability")
        if rating is None or count_checks(r) == 0:
            continue
        groups.setdefault((rating, count_errors(r)), []).append(r["review_id"])
    return [
        {"perceived_reliability": rating, "errors": errors, "n": len(ids), "review_ids": ", ".join(ids),
         "surprise": rating >= 4 and errors > 0}
        for (rating, errors), ids in sorted(groups.items())
    ]


def reviews_per_month(reviews: Iterable[Record]) -> list[Record]:
    """Recensioni ricevute per mese (data di osservazione) e stato editoriale."""
    counts: dict[tuple[str, str], int] = {}
    for r in reviews:
        key = (r["observation_date"][:7], r["workflow_status"])
        counts[key] = counts.get(key, 0) + 1
    return [{"month": m, "status": s, "n": n} for (m, s), n in sorted(counts.items())]


# ---------------------------------------------------------------------------
# Inserimento simulato di una recensione da parte di un utente
# ---------------------------------------------------------------------------
# Nella PoC l'inserimento è solo dimostrativo: il record vive nella sessione del
# browser e non è salvato. Nasce sempre con stato «Inviata» e criteri «NV»:
# l'esito dei criteri lo stabiliscono i revisori, non l'utente.

SUBMISSION_EVIDENCE_TYPES: tuple[str, ...] = ("Dichiarata", "Documentata")
SUBMISSION_PENDING_SCOPE = "Validazione non ancora conclusa: perimetro da definire al termine della revisione."
MAX_TEXT_LENGTH = 600
MAX_NOTE_LENGTH = 200
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(?:\+?\d[\s.-]?){9,}")


def contains_personal_data(text: str) -> bool:
    """Rileva in modo semplice indirizzi email o numeri di telefono in un testo."""
    return bool(_EMAIL_RE.search(text or "") or _PHONE_RE.search(text or ""))


def _submission_texts(values: Mapping[str, Any]) -> list[tuple[str, str, int]]:
    """Testi liberi della scheda con l'etichetta da mostrare e la lunghezza massima."""
    notes = values.get("rating_notes") or {}
    return [
        ("C3 Settore", values.get("sector") or "", MAX_NOTE_LENGTH),
        ("B1 Altro", values.get("usage_domain_other") or "", MAX_NOTE_LENGTH),
        *[(f"{RATING_CODES[f]} Nota", notes.get(f) or "", MAX_NOTE_LENGTH) for f in RATING_FIELDS],
        ("E1 Commento", values.get("comment") or "", MAX_TEXT_LENGTH),
        ("E2 Riutilizzo", values.get("reuse_intent") or "", MAX_TEXT_LENGTH),
        ("F2 Avvertenze", values.get("user_warnings") or "", MAX_TEXT_LENGTH),
        ("E3 Suggerimenti", values.get("improvement_suggestions") or "", MAX_TEXT_LENGTH),
        ("F3 Servizio simile", values.get("similar_service") or "", MAX_NOTE_LENGTH),
        ("Conflitto di interesse", values.get("conflict_notes") or "", MAX_NOTE_LENGTH),
    ]


def validate_submission(values: Mapping[str, Any]) -> list[str]:
    """Controlli automatici sulla scheda inserita (simulano il controllo preliminare).

    Seguono le domande obbligatorie della «Scheda di recensione (CL)»: A1, A3, B1, B2, B3, C1, C2, F1.
    """
    errors: list[str] = []
    if not values.get("system_id"):
        errors.append("A1 · Indica il sistema di IA: senza identificazione la recensione non può essere pubblicata.")
    if values.get("usage_domain") not in USAGE_DOMAINS:
        errors.append("B1 · Indica l'ambito di utilizzo.")
    elif values["usage_domain"] == OTHER and not (values.get("usage_domain_other") or "").strip():
        errors.append("B1 · Hai scelto «Altro»: specifica l'ambito.")
    functions = values.get("main_functions") or []
    if not functions or any(f not in MAIN_FUNCTIONS for f in functions):
        errors.append("B2 · Indica almeno una funzione principale.")
    if values.get("frequency_of_use") not in FREQUENCIES:
        errors.append("B3 · Indica la frequenza d'uso.")
    if values.get("user_type") not in USER_TYPES:
        errors.append("C1 · Indica la tipologia di utente.")
    if values.get("ai_familiarity") not in LEVELS:
        errors.append("C2 · Indica la familiarità con l'IA.")
    if all(values.get(f) is None for f in RATING_FIELDS):
        errors.append("D · Dai almeno una valutazione da 1 a 5.")
    if values.get("final_judgment") not in FINAL_JUDGMENTS:
        errors.append("F1 · Indica il giudizio complessivo.")
    if values.get("evidence_type") not in SUBMISSION_EVIDENCE_TYPES:
        errors.append("Indica se alleghi o no un estratto dell'output del sistema.")
    if values.get("conflict_of_interest") not in CONFLICT_TYPES:
        errors.append("Indica se hai rapporti con il fornitore.")
    elif values["conflict_of_interest"] != NO_CONFLICT and not (values.get("conflict_notes") or "").strip():
        errors.append("Descrivi brevemente il rapporto con il fornitore.")
    for label, text, limit in _submission_texts(values):
        if len(text) > limit:
            errors.append(f"{label} · Il testo supera {limit} caratteri.")
    if any(contains_personal_data(text) for _, text, _ in _submission_texts(values)):
        errors.append("Rimuovi email o numeri di telefono: le recensioni non devono contenere dati personali.")
    if not values.get("no_personal_data"):
        errors.append("Conferma che la recensione non contiene dati personali o riservati.")
    return errors


def build_submission(values: Mapping[str, Any], system: Record, review_id: str, today: date,
                     check_names: Iterable[str]) -> Record:
    """Costruisce il record di una scheda inserita da un utente (stato «Inviata»).

    La data di osservazione è la data di invio. Solleva ``ValueError`` se i valori
    non superano ``validate_submission``.
    """
    problems = validate_submission(values)
    if problems:
        raise ValueError("; ".join(problems))
    notes = {f: n.strip() for f, n in (values.get("rating_notes") or {}).items() if n and n.strip()}
    other = (values.get("usage_domain_other") or "").strip() if values["usage_domain"] == OTHER else ""
    return {
        "review_id": review_id,
        "system_id": system["system_id"],
        "system_version": system["version"],
        "synthetic_user_id": "UTENTE-DEMO",
        "observation_date": today.isoformat(),
        "use_case_id": values.get("use_case_id", "UC-01"),
        "usage_domain": values["usage_domain"],
        "usage_domain_other": other,
        "main_functions": list(values["main_functions"]),
        "sector": (values.get("sector") or "").strip() or "Non indicato",
        "ai_familiarity": values["ai_familiarity"],
        "user_type": values["user_type"],
        "frequency_of_use": values["frequency_of_use"],
        "conflict_of_interest": values["conflict_of_interest"],
        "conflict_notes": (values.get("conflict_notes") or "").strip()
        if values["conflict_of_interest"] != NO_CONFLICT else "",
        **{f: values.get(f) for f in RATING_FIELDS},
        "rating_notes": notes,
        "evidence_type": values["evidence_type"],
        **{c: "NV" for c in CRITERIA},
        "observed_issues": [],
        "issue_severity": None,
        "checks_performed": [],
        "corrections_required": [],
        "verification_notes": "Recensione inserita durante la demo: in attesa del controllo preliminare.",
        "comment": (values.get("comment") or "").strip(),
        "reuse_intent": (values.get("reuse_intent") or "").strip(),
        "final_judgment": values["final_judgment"],
        "user_warnings": (values.get("user_warnings") or "").strip(),
        "improvement_suggestions": (values.get("improvement_suggestions") or "").strip(),
        "similar_service": (values.get("similar_service") or "").strip(),
        "workflow_status": "Inviata",
        "publication_status": "Non pubblicata",
        "validation_scope": SUBMISSION_PENDING_SCOPE,
        "editorial_checks": [{"check": name, "outcome": "Non eseguito"} for name in check_names],
        "review_timeline": [{"step": "raccolta", "date": today.isoformat(), "outcome": "Esperienza ricevuta",
                             "note": "Inserita durante la demo (non salvata)."}],
        "reviewer_notes": "NOTA INTERNA: recensione inserita durante la demo, visibile solo in questa sessione.",
        "submitted_in_session": True,
    }


# ---------------------------------------------------------------------------
# Contestazioni dei fornitori (diritto di rettifica documentata)
# ---------------------------------------------------------------------------
# Il fornitore può chiedere una rettifica in caso di errori fattuali. La richiesta
# non rimuove la recensione: i revisori decidono con una motivazione pubblica.

CONTESTATION_OUTCOMES: tuple[str, ...] = ("In valutazione", "Rettifica accolta", "Respinta")
REQUIRED_CONTESTATION_FIELDS: tuple[str, ...] = (
    "contestation_id", "system_id", "review_id", "date", "provider_request", "outcome", "decision_note",
)


def validate_contestations(contestations: list[Record], systems: list[Record], reviews: list[Record]) -> list[str]:
    """Coerenza delle contestazioni con anagrafica e recensioni (solo recensioni pubblicate)."""
    errors: list[str] = []
    ids = [c.get("contestation_id") for c in contestations]
    if len(set(ids)) != len(ids):
        errors.append("Identificativi delle contestazioni non univoci")
    system_ids = {s["system_id"] for s in systems}
    by_id = {r["review_id"]: r for r in reviews}
    for c in contestations:
        cid = c.get("contestation_id", "?")
        missing = [f for f in REQUIRED_CONTESTATION_FIELDS if f not in c]
        if missing:
            errors.append(f"{cid}: campi mancanti {missing}")
            continue
        review = by_id.get(c["review_id"])
        if c["system_id"] not in system_ids:
            errors.append(f"{cid}: sistema inesistente {c['system_id']}")
        if review is None:
            errors.append(f"{cid}: recensione inesistente {c['review_id']}")
        elif review["system_id"] != c["system_id"]:
            errors.append(f"{cid}: la recensione non riguarda il sistema indicato")
        elif review["workflow_status"] != PUBLISHED_STATUS:
            errors.append(f"{cid}: si possono contestare solo recensioni pubblicate")
        if c["outcome"] not in CONTESTATION_OUTCOMES:
            errors.append(f"{cid}: esito non ammesso {c['outcome']!r}")
        elif c["outcome"] != "In valutazione" and not c["decision_note"].strip():
            errors.append(f"{cid}: decisione senza motivazione")
    return errors


def contestations_for(contestations: Iterable[Record], system_id: str | None = None,
                      review_id: str | None = None) -> list[Record]:
    """Contestazioni di un sistema o di una recensione, in ordine di data."""
    return sorted((c for c in contestations
                   if (system_id is None or c["system_id"] == system_id)
                   and (review_id is None or c["review_id"] == review_id)), key=lambda c: c["date"])


# ---------------------------------------------------------------------------
# Ricerca nelle recensioni pubblicate (versione basica: filtri e testo)
# ---------------------------------------------------------------------------

MIN_SAMPLE = 5
_SEARCH_FIELDS: tuple[str, ...] = ("comment", "reuse_intent", "user_warnings", "sector", "usage_domain_other",
                                   "improvement_suggestions")


def review_text(review: Record) -> str:
    """Testo ricercabile di una recensione (campi liberi, note brevi, problemi osservati)."""
    parts = [str(review.get(f) or "") for f in _SEARCH_FIELDS]
    parts += list((review.get("rating_notes") or {}).values())
    parts += list(review.get("observed_issues") or [])
    return " ".join(parts).lower()


def search_reviews(reviews: Iterable[Record], text: str = "", filters: Mapping[str, Iterable[Any]] | None = None,
                   errors_only: bool = False) -> list[Record]:
    """Filtri (OR nello stesso campo, AND tra campi) più ricerca testuale senza maiuscole.

    ``main_functions`` è una lista: basta che una funzione scelta sia presente.
    Con ``errors_only`` restano le recensioni con almeno un errore verificato.
    """
    filters = {k: list(v) for k, v in (filters or {}).items() if v}
    functions = filters.pop("main_functions", [])
    selected = filter_reviews(reviews, filters)
    if functions:
        selected = [r for r in selected if set(functions) & set(r["main_functions"])]
    words = [w for w in (text or "").lower().split() if w]
    if words:
        selected = [r for r in selected if all(w in review_text(r) for w in words)]
    if errors_only:
        selected = [r for r in selected if count_errors(r) > 0]
    return selected
