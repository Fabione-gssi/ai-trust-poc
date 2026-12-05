"""Logica della PoC AI-TRUST, indipendente da Streamlit.

Il modulo contiene funzioni pure (nessuno stato globale modificabile, nessun
accesso a rete o file) per validare il dataset, filtrare i record, calcolare
indicatori descrittivi e costruire le sintesi pubbliche.

Regole metodologiche applicate in tutto il modulo:
- un criterio "NV" (non verificato) non è mai conteggiato come successo;
- le sintesi pubbliche usano soltanto le recensioni con stato "Pubblicata";
- valutazioni soggettive ed esiti delle verifiche restano separati: non esiste
  alcun punteggio complessivo né ordinamento dei sistemi per qualità.
"""

from __future__ import annotations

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
FINAL_JUDGMENTS: tuple[str, ...] = ("Positivo", "Positivo con riserve", "Neutro", "Critico")
SEVERITIES: tuple[str, ...] = ("Nessuna osservata", "Bassa", "Media", "Alta")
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

RATING_FIELDS: tuple[str, ...] = (
    "perceived_reliability",
    "perceived_completeness",
    "clarity",
    "perceived_usefulness",
)
RATING_LABELS: dict[str, str] = {
    "perceived_reliability": "Affidabilità percepita",
    "perceived_completeness": "Completezza percepita",
    "clarity": "Chiarezza",
    "perceived_usefulness": "Utilità percepita",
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
    "sector", "ai_familiarity", "domain_expertise", "frequency_of_use", "access_mode",
    *RATING_FIELDS,
    "evidence_type", *CRITERIA, "observed_issues", "issue_severity", "checks_performed",
    "corrections_required", "time_spent_minutes", "verification_notes",
    "strengths", "weaknesses", "improvement_suggestions", "final_judgment", "user_warnings",
    "workflow_status", "validation_scope", "review_timeline", "publication_status", "reviewer_notes",
    "editorial_checks",
)
REQUIRED_SYSTEM_FIELDS: tuple[str, ...] = (
    "system_id", "name", "version", "provider", "system_type", "primary_function", "tech_features",
    "functionalities", "access_modes", "description", "observation_period", "info_source",
    "external_certifications",
)

# Campi di una recensione che possono comparire nel catalogo pubblico.
# Note interne, timeline editoriale, controlli redazionali e identificativo
# dell'utilizzatore sintetico restano esclusi.
PUBLIC_REVIEW_FIELDS: tuple[str, ...] = (
    "review_id", "system_version", "observation_date", "sector", "ai_familiarity", "domain_expertise",
    "frequency_of_use", "access_mode", *RATING_FIELDS, "evidence_type", *CRITERIA, "observed_issues",
    "issue_severity", "checks_performed", "corrections_required", "time_spent_minutes",
    "strengths", "weaknesses", "improvement_suggestions", "final_judgment", "user_warnings",
    "validation_scope",
)

METHODOLOGY_NOTICE = (
    "La validazione metodologica riguarda il processo di recensione e non costituisce "
    "certificazione dell'affidabilità, della sicurezza o della conformità del sistema IA."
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
        "domain_expertise": LEVELS,
        "evidence_type": EVIDENCE_TYPES,
        "workflow_status": STATUSES,
        "final_judgment": FINAL_JUDGMENTS,
    }
    for field, allowed in enums.items():
        if review[field] not in allowed:
            errors.append(f"{rid}: valore non ammesso per {field}: {review[field]!r}")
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
    minutes = review["time_spent_minutes"]
    if minutes is not None and (not isinstance(minutes, int) or minutes < 0):
        errors.append(f"{rid}: tempo di utilizzo non valido {minutes!r}")
    expected_pub = "Pubblicata" if review["workflow_status"] == PUBLISHED_STATUS else "Non pubblicata"
    if review["publication_status"] != expected_pub:
        errors.append(f"{rid}: stato di pubblicazione incoerente con lo stato editoriale")
    errors.extend(_validate_timeline(review))
    return errors


def validate_dataset(
    systems: list[Record],
    reviews: list[Record],
    use_cases: list[Record] | None = None,
) -> list[str]:
    """Verifica la struttura e la coerenza del dataset.

    Restituisce l'elenco degli errori riscontrati (vuoto se il dataset è valido).
    """
    errors: list[str] = []
    system_ids = [s.get("system_id") for s in systems]
    if len(set(system_ids)) != len(system_ids):
        errors.append("Identificativi dei sistemi non univoci")
    for system in systems:
        missing = [f for f in REQUIRED_SYSTEM_FIELDS if f not in system]
        if missing:
            errors.append(f"{system.get('system_id', '?')}: campi mancanti {missing}")
    review_ids = [r.get("review_id") for r in reviews]
    if len(set(review_ids)) != len(review_ids):
        errors.append("Identificativi delle recensioni non univoci")
    systems_by_id = {s["system_id"]: s for s in systems if "system_id" in s}
    use_case_ids = {u["use_case_id"] for u in (use_cases or [])}
    for review in reviews:
        errors.extend(_validate_review(review, systems_by_id, use_case_ids))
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
        "median_time_minutes": safe_median(r.get("time_spent_minutes") for r in reviews),
        "time_available": sum(1 for r in reviews if r.get("time_spent_minutes") is not None),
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
        and (r.get("final_judgment") == "Positivo" or (r.get("perceived_reliability") or 0) >= 4)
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
        "sectors": _unique_in_order(r["sector"] for r in published),
        "ratings": ratings,
        "verification": verification,
        "strengths": _unique_in_order(r["strengths"] for r in published),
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
