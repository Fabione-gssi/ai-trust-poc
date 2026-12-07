"""AI-TRUST – Proof of Concept dimostrativa (Streamlit).

Avvio: ``streamlit run app.py``

Tutti i dati provengono da ``synthetic_data.py``; tutti i calcoli da
``logic.py``. Questo modulo contiene solo navigazione, componenti grafici e il
rendering delle sei viste. Nessuna vista modifica i record.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

import logic
import synthetic_data as sd

DISCLAIMER = (
    "**AI-TRUST – PoC dimostrativa | Dati interamente sintetici | "
    "Non destinata a valutazioni reali dei sistemi IA**"
)

COLOR_PRIMARY = "#18324F"
COLOR_TEAL = "#287D80"
COLOR_ERROR = "#B03A2E"
COLOR_NEUTRAL = "#9AA5B1"

STATUS_BADGE_COLORS = {
    "Inviata": "gray",
    "In revisione": "blue",
    "Integrazione richiesta": "orange",
    "Approvata": "violet",
    "Pubblicata": "green",
}
OUTCOME_SYMBOLS = {"OK": "✔", "ER": "✖", "NV": "–"}
STAGE_SYMBOLS = {
    "Completata": "✔",
    "In corso": "◐",
    "In attesa di risposta": "⏸",
    "In attesa di pubblicazione": "⏸",
    "Non applicabile": "∅",
    "Eventuale": "○",
    "Da avviare": "○",
}
FIELD_LABELS = {
    "system_id": "Sistema",
    "ai_familiarity": "Familiarità con l'IA",
    "domain_expertise": "Competenza di dominio",
    "workflow_status": "Stato editoriale",
    "evidence_type": "Tipo di evidenza",
    "final_judgment": "Giudizio finale",
}
FIELD_ORDERS = {
    "ai_familiarity": logic.LEVELS,
    "domain_expertise": logic.LEVELS,
    "workflow_status": logic.STATUSES,
    "evidence_type": logic.EVIDENCE_TYPES,
    "final_judgment": logic.FINAL_JUDGMENTS,
}


# ---------------------------------------------------------------------------
# Dati
# ---------------------------------------------------------------------------


@st.cache_data
def load_data() -> dict[str, Any]:
    """Carica e valida il dataset sintetico (una volta per sessione server)."""
    systems = sd.load_systems()
    reviews = sd.load_reviews()
    use_case = sd.load_use_case()
    protocols = sd.load_protocols()
    experiments = sd.load_experiments()
    return {
        "systems": systems,
        "reviews": reviews,
        "use_case": use_case,
        "dossier": sd.load_dossier(),
        "criteria": sd.load_reference_criteria(),
        "reference_table": sd.load_reference_table(),
        "protocols": protocols,
        "experiments": experiments,
        "errors": logic.validate_dataset(systems, reviews, [use_case], protocols, experiments),
    }


def systems_by_id() -> dict[str, dict[str, Any]]:
    return logic.index_by_id(load_data()["systems"], "system_id")


def system_label(system_id: str) -> str:
    system = systems_by_id()[system_id]
    return f"{system['name']} {system['version']}"


def review_label(review: dict[str, Any]) -> str:
    return f"{review['review_id']} – {system_label(review['system_id'])} – {review['workflow_status']}"


def system_trust_score(system_id: str) -> dict[str, Any]:
    data = load_data()
    concluded = logic.get_concluded_experiments(data["experiments"], system_id)
    return logic.compute_trust_score(concluded, data["protocols"])


# ---------------------------------------------------------------------------
# Componenti riutilizzabili
# ---------------------------------------------------------------------------


def view_header(title: str, purpose: str) -> None:
    st.title(title)
    st.markdown(purpose)


def bullet_list(items: list[str], empty_text: str = "Nessun elemento indicato.") -> None:
    if items:
        st.markdown("\n".join(f"- {item}" for item in items))
    else:
        st.caption(empty_text)


def static_table(frame: pd.DataFrame) -> None:
    """Tabella statica compatta: la prima colonna diventa l'intestazione di riga."""
    st.table(frame.set_index(frame.columns[0]))


def readonly_field(label: str, value: Any, key: str) -> None:
    """Campo in sola lettura: mostra come apparirebbe la futura scheda di raccolta."""
    st.text_input(label, value="—" if value in (None, "") else str(value), disabled=True, key=key)


def status_badge(status: str) -> None:
    st.badge(f"Stato editoriale: {status}", color=STATUS_BADGE_COLORS.get(status, "gray"))


def outcome_label(code: str) -> str:
    return f"{OUTCOME_SYMBOLS[code]} {logic.OUTCOME_LABELS[code]}"


def select_by_id(records: list[dict[str, Any]], id_field: str, label: str, key: str,
                 format_record, as_radio: bool = False) -> dict[str, Any]:
    """Selettore basato sull'identificativo, stabile tra un'esecuzione e l'altra."""
    by_id = logic.index_by_id(records, id_field)
    widget = st.radio if as_radio else st.selectbox
    extra = {"horizontal": True} if as_radio else {}
    chosen = widget(label, list(by_id), format_func=lambda rid: format_record(by_id[rid]), key=key, **extra)
    return by_id[chosen]


def multiselect_filters(reviews: list[dict[str, Any]], fields: list[str], key_prefix: str) -> dict[str, list[Any]]:
    """Un multiselect per campo; il risultato va passato a ``logic.filter_reviews``."""
    filters: dict[str, list[Any]] = {}
    cols = st.columns(len(fields))
    for col, field in zip(cols, fields):
        options = logic.unique_values(reviews, field, FIELD_ORDERS.get(field))
        fmt = system_label if field == "system_id" else str
        filters[field] = col.multiselect(FIELD_LABELS[field], options, format_func=fmt,
                                         key=f"{key_prefix}_{field}", placeholder="Tutti")
    return filters


def bar_chart(counts: dict[Any, int], label: str, color: str = COLOR_PRIMARY) -> None:
    """Barre orizzontali di frequenze, nell'ordine dei dati (mai ordinate per valore)."""
    frame = pd.DataFrame({label: [str(k) for k in counts], "Numero di recensioni": list(counts.values())})
    st.bar_chart(frame, x=label, y="Numero di recensioni", color=color, horizontal=True, sort=False, height=230)


def ratings_frame(ratings: dict[str, dict[str, Any]]) -> pd.DataFrame:
    """Frequenze e mediana delle valutazioni ordinali (mai medie né punteggi composti)."""
    return pd.DataFrame([{
        "Dimensione": item["label"],
        **item["distribution"],
        "Mediana": logic.format_rating(item["median"]) if item["median"] is not None else "n.d.",
    } for item in ratings.values()])


def criteria_frame(verification: dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Criterio": stats["label"],
        "✔ Soddisfatto": stats["OK"],
        "✖ Errore": stats["ER"],
        "– Non verificato": stats["NV"],
        "Controlli effettuati": logic.format_ratio(stats["checks"], stats["reviews"], "esperienze"),
    } for stats in verification["per_criterion"].values()])


def criteria_chart(verification: dict[str, Any]) -> None:
    frame = criteria_frame(verification)[["Criterio", "✔ Soddisfatto", "✖ Errore", "– Non verificato"]]
    st.bar_chart(frame, x="Criterio", y=["✔ Soddisfatto", "✖ Errore", "– Non verificato"],
                 color=[COLOR_TEAL, COLOR_ERROR, COLOR_NEUTRAL], stack=True, sort=False, horizontal=True,
                 height=230, x_label="Numero di recensioni", y_label="Criterio")


def dimensions_frame(result: dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Dimensione": d["label"],
        "Verifiche superate": logic.format_ratio(d["passed"], d["checks"]),
        "Quota (IC 95%)": logic.format_share(d["share"], d["interval"]),
        "Peso": f"{result['weights'][key]:.0%}",
    } for key, d in result["dimensions"].items()])


def render_trust_score(result: dict[str, Any]) -> None:
    """Trust Score sperimentale con incertezza, oppure i motivi per cui non è calcolabile."""
    if result["status"] == "Calcolato":
        st.metric("Trust Score sperimentale (bozza)", f"{result['value']} / 100")
        st.markdown(f"Intervallo indicativo: **{result['low']}–{result['high']}**")
    else:
        st.metric("Trust Score sperimentale (bozza)", "Non calcolabile")
        bullet_list(result["reasons"])
    st.caption(result["notice"])


def render_process_diagram() -> None:
    steps = ["Utilizzatore", "Raccolta dell'esperienza", "Repository", "Revisione metodologica",
             "Approvazione", "Pubblicazione", "Osservatorio"]
    nodes = "\n".join(f'  s{i} [label="{i}. {name.replace(" ", chr(92) + "n", 1)}"];'
                      for i, name in enumerate(steps, start=1))
    edges = " -> ".join(f"s{i}" for i in range(1, len(steps) + 1))
    st.graphviz_chart(
        "digraph processo {\n"
        '  rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.3;\n'
        f'  node [shape=box, style="rounded,filled", fillcolor="#F4F6F8", color="{COLOR_TEAL}", '
        f'fontname="Helvetica", fontcolor="{COLOR_PRIMARY}", fontsize=12, margin="0.15,0.08"];\n'
        f'  edge [color="{COLOR_PRIMARY}", arrowsize=0.7];\n'
        f"{nodes}\n  {edges};\n}}"
    )


# ---------------------------------------------------------------------------
# Scheda di recensione (sezioni A–F) e percorso di validazione
# ---------------------------------------------------------------------------


def _render_identification(review: dict[str, Any], key: str) -> None:
    """Sezioni A, B e C: sistema, contesto d'uso, profilo del recensore."""
    system = systems_by_id()[review["system_id"]]
    use_case = load_data()["use_case"]
    with st.expander("A – Identificazione del sistema"):
        c1, c2, c3 = st.columns(3)
        with c1:
            readonly_field("Sistema IA", system["name"], f"{key}_sys")
        with c2:
            readonly_field("Versione", review["system_version"], f"{key}_ver")
        with c3:
            readonly_field("Data di osservazione", review["observation_date"], f"{key}_date")
    with st.expander("B – Contesto d'uso"):
        c1, c2 = st.columns(2)
        with c1:
            readonly_field("Modalità di accesso", review["access_mode"], f"{key}_access")
        with c2:
            readonly_field("Frequenza d'uso", review["frequency_of_use"], f"{key}_freq")
        st.markdown(f"**Compito svolto:** {use_case['task']}")
    with st.expander("C – Profilo del recensore"):
        c1, c2, c3 = st.columns(3)
        with c1:
            readonly_field("Settore", review["sector"], f"{key}_sector")
        with c2:
            readonly_field("Familiarità con l'IA", review["ai_familiarity"], f"{key}_fam")
        with c3:
            readonly_field("Competenza nel dominio", review["domain_expertise"], f"{key}_dom")
        conflict = review["conflict_of_interest"]
        if review["conflict_notes"]:
            conflict += f" – {review['conflict_notes']}"
        readonly_field("Conflitti di interesse", conflict, f"{key}_coi")


def _render_evaluation(review: dict[str, Any]) -> None:
    """Sezione D: percezioni, errori, verifiche e correzioni tenuti separati."""
    with st.expander("D – Valutazione", expanded=True):
        left, right = st.columns(2)
        with left.container(border=True):
            st.markdown("**Valutazioni soggettive** (scala 1–5)")
            static_table(pd.DataFrame([{"Dimensione": logic.RATING_LABELS[f], "Valore": logic.format_rating(review[f])}
                                       for f in logic.RATING_FIELDS]))
        with right.container(border=True):
            st.markdown(f"**Verifiche effettuate** · evidenza {review['evidence_type'].lower()}")
            if review["evidence_type"] == "Dichiarata":
                st.caption(logic.DECLARED_NOTICE)
            static_table(pd.DataFrame([{"Criterio": logic.CRITERION_NAMES[c], "Esito": outcome_label(review[c])}
                                       for c in logic.CRITERIA]))
        left, right = st.columns(2)
        with left.container(border=True):
            st.markdown(f"**Errori e omissioni osservati** · gravità {logic.severity_label(review['issue_severity']).lower()}")
            bullet_list(review["observed_issues"], "Nessuna criticità riportata (non dimostra l'assenza di errori).")
        with right.container(border=True):
            st.markdown("**Controlli e correzioni necessarie**")
            bullet_list(review["corrections_required"], "Nessuna correzione indicata.")


def render_review_form(review: dict[str, Any], key: str) -> None:
    """Scheda compilata in sola lettura, nelle sei sezioni del questionario."""
    _render_identification(review, key)
    _render_evaluation(review)
    with st.expander("E – Commenti e suggerimenti"):
        st.markdown(f"**Punti di forza:** {review['strengths']}  \n"
                    f"**Punti di debolezza:** {review['weaknesses']}  \n"
                    f"**Suggerimenti:** {review['improvement_suggestions']}")
    with st.expander("F – Giudizio finale e avvertenze", expanded=True):
        st.markdown(f"**Giudizio dell'utilizzatore:** {review['final_judgment']}  \n"
                    f"**Avvertenze per altri utilizzatori:** {review['user_warnings']}")
        st.caption("Il giudizio dell'utilizzatore è distinto dall'esito della revisione metodologica.")


def render_validation_path(review: dict[str, Any]) -> None:
    """Fasi del workflow, timeline e decisione simulata della recensione."""
    stages = logic.workflow_stage_states(review)
    cols = st.columns(len(stages))
    for i, (col, stage) in enumerate(zip(cols, stages), start=1):
        with col.container(border=True, height=170):
            st.markdown(f"**{i}. {stage['label']}**")
            st.markdown(f"{STAGE_SYMBOLS.get(stage['state'], '')} {stage['state']}")
            if stage["date"]:
                st.caption(stage["date"])
    with st.container(border=True):
        st.markdown(f"**Decisione simulata:** {logic.editorial_decision(review)}")
        request = logic.get_integration_request(review)
        if request:
            st.markdown(f"**Integrazione richiesta** il {request['date']}: {request['note']}")
        st.markdown(f"**Perimetro della validazione:** {review['validation_scope']}")
    st.markdown("**Timeline**")
    static_table(pd.DataFrame([{
        "Fase": dict(logic.WORKFLOW_STEPS)[e["step"]], "Data": e["date"],
        "Esito": e["outcome"], "Nota": e["note"] or "—",
    } for e in review["review_timeline"]]))
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("**Esiti dei controlli editoriali**")
        static_table(pd.DataFrame([{"Controllo": c["check"], "Esito": c["outcome"]}
                                   for c in review["editorial_checks"]]))
    with right.container(border=True):
        st.markdown("**Nota interna del revisore**")
        st.caption(review["reviewer_notes"])
    st.caption("Stati precaricati: non è possibile approvare, respingere o modificare le recensioni. "
               "L'approvazione metodologica non implica un giudizio positivo sul sistema.")


# ---------------------------------------------------------------------------
# Viste
# ---------------------------------------------------------------------------


def render_home() -> None:
    data = load_data()
    st.title("AI-TRUST")
    st.subheader("Dalle esperienze d'uso alla fiducia documentata")
    st.caption("ENIA – Dipartimento DS&AI · Proof of Concept v1.2")
    st.markdown(
        "Piattaforma indipendente per la **valutazione contestuale** dei sistemi di IA e la **validazione "
        "metodologica delle recensioni**: trasforma le esperienze degli utilizzatori in conoscenza documentata."
    )
    with st.container(border=True):
        st.markdown("#### Che cosa significa certificazione metodologica")
        bullet_list([
            "AI-TRUST **non certifica i sistemi IA**: valida la qualità del processo di recensione.",
            "Percezioni degli utilizzatori, evidenze verificate e stato editoriale restano **separati**.",
            "Le recensioni non ricevono punteggi; il **Trust Score**, in bozza, si basa solo su prove di "
            "laboratorio e riporta sempre l'incertezza.",
            "Nessuna classifica, nessuna raccomandazione commerciale, nessuna pubblicazione automatica.",
        ])
    st.markdown("#### Il processo")
    render_process_diagram()

    kpis = logic.calculate_kpis(data["systems"], data["reviews"])
    cols = st.columns(4)
    cols[0].metric("Sistemi IA sintetici", kpis["systems"])
    cols[1].metric("Esperienze sintetiche", kpis["reviews"])
    cols[2].metric("Recensioni approvate", kpis["approved"], help="Comprese quelle pubblicate.")
    cols[3].metric("Recensioni pubblicate", kpis["published"])

    st.markdown("#### Percorso consigliato per la demo")
    pages = build_pages()
    with st.container(border=True):
        st.page_link(pages["catalog"], label="1 · Catalogo pubblico – che cosa vede un lettore (es. DocuMind)")
        st.page_link(pages["reviews"], label="2 · Recensioni – la scheda A–F e il percorso di validazione (es. R09, R07)")
        st.page_link(pages["observatory"], label="3 · Osservatorio – percezioni e verifiche a confronto")
        st.page_link(pages["experiments"], label="4 · Prove e Trust Score – benchmark, red teaming, incertezza")
        st.page_link(pages["method"], label="5 · Metodo – regole, caso di prova, quadro normativo")


def _render_system_card(system: dict[str, Any]) -> None:
    with st.expander(f"Scheda del sistema: {system['name']} {system['version']}"):
        st.markdown(system["description"])
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Fornitore:** {system['provider']}  \n**Tipologia:** {system['system_type']}  \n"
                        f"**Accesso:** {', '.join(system['access_modes'])}")
            st.markdown("**Caratteristiche tecnologiche**")
            bullet_list(system["tech_features"])
        with right:
            st.markdown("**Dichiarato dal fornitore (non verificato)**")
            bullet_list([f"Classificazione AI Act: {system['ai_act_category_declared']}",
                         *[f"Metrica: {m}" for m in system["declared_metrics"]],
                         *[f"Limitazione nota: {m}" for m in system["known_limitations"]],
                         system["bugiardino_status"]])
        st.caption(f"Fonte: {system['info_source']}. Certificazioni: {system['external_certifications']}. "
                   "Sistema fittizio, non corrisponde ad alcun prodotto commerciale.")


def _render_public_summary(summary: dict[str, Any]) -> None:
    cols = st.columns(3)
    cols[0].metric("Esperienze pubblicate", summary["n_published"])
    cols[1].metric("Con evidenze verificate",
                   logic.format_ratio(summary["n_with_verified_evidence"], summary["n_published"]))
    cols[2].metric("Con conflitti di interesse",
                   logic.format_ratio(summary["n_with_conflicts"], summary["n_published"]))
    with st.container(border=True):
        st.markdown(f"**Sintesi** · aggiornata al {summary['reference_date'] or 'n.d.'}")
        st.markdown(summary["narrative"])
    if summary["n_published"] == 0:
        return
    with st.container(border=True):
        st.markdown("#### Percezioni degli utilizzatori")
        static_table(ratings_frame(summary["ratings"]))
        st.caption("Frequenze delle valutazioni 1–5; «Non valutabile» = valore mancante.")
    with st.container(border=True):
        st.markdown("#### Risultati delle verifiche")
        table, issues = st.columns([3, 2], gap="large")
        with table:
            static_table(criteria_frame(summary["verification"]))
        with issues:
            st.markdown("**Criticità documentate**")
            bullet_list(summary["documented_issues"], "Nessuna criticità documentata nei controlli effettuati.")
    with st.expander("Controlli consigliati, limiti delle evidenze e perimetro della validazione"):
        st.markdown("**Controlli e correzioni consigliati**")
        bullet_list(summary["recommended_checks"])
        if summary["declared_issues"]:
            st.markdown("**Criticità segnalate ma non verificate**")
            bullet_list(summary["declared_issues"])
        st.markdown("**Limiti delle evidenze**")
        bullet_list(summary["limits"])
        st.markdown("**Perimetro della validazione**")
        bullet_list(summary["validation_scope"])


def _render_public_experience(review: dict[str, Any]) -> None:
    view = logic.build_public_review_view(review)
    with st.expander(f"{view['review_id']} · {view['sector']} · familiarità IA {view['ai_familiarity'].lower()} · "
                     f"evidenza {view['evidence_type'].lower()} · giudizio: {view['final_judgment'].lower()}"):
        if view["notice"]:
            st.caption(view["notice"])
        if view["conflict_of_interest"] != logic.NO_CONFLICT:
            st.warning(f"Conflitto di interesse dichiarato: {view['conflict_of_interest']}. {view['conflict_notes']}")
        left, right = st.columns(2)
        with left:
            st.markdown("**Percezioni**  \n" + "  \n".join(
                f"{logic.RATING_LABELS[f]}: {logic.format_rating(view[f])}" for f in logic.RATING_FIELDS))
            st.markdown(f"**Punti di forza:** {view['strengths']}  \n**Avvertenze:** {view['user_warnings']}")
        with right:
            st.markdown("**Esiti dei criteri**  \n" + "  \n".join(
                f"{logic.CRITERION_NAMES[c]}: {outcome_label(view[c])}" for c in logic.CRITERIA))
            st.markdown("**Criticità**")
            bullet_list(view["observed_issues"], "Nessuna criticità riportata.")


def render_public_catalog() -> None:
    data = load_data()
    view_header("Catalogo pubblico",
                "Ciò che consulterebbe un futuro utente: solo esperienze **pubblicate**, sistemi in ordine "
                "alfabetico, nessuna classifica.")
    st.info(logic.METHODOLOGY_NOTICE, icon="ℹ️")
    with st.expander("Come sono verificate queste recensioni"):
        bullet_list(list(logic.REVIEW_VERIFICATION_POLICY))
    published = logic.get_published_reviews(data["reviews"])
    c1, c2, c3 = st.columns(3)
    query = c1.text_input("Cerca per nome del sistema", placeholder="es. DocuMind")
    funcs = c2.multiselect("Funzionalità", sorted({f for s in data["systems"] for f in s["functionalities"]}),
                           placeholder="Tutte")
    sectors = c3.multiselect("Contesto d'uso (settore)", logic.unique_values(published, "sector"), placeholder="Tutti")
    systems = logic.filter_systems(data["systems"], query=query, functionalities=funcs)
    if not systems:
        st.info("Nessun sistema corrisponde alla ricerca. Modificare il testo o i filtri.")
        return
    system = select_by_id(systems, "system_id", "Sistema", "catalog_system",
                          lambda s: f"{s['name']} {s['version']}", as_radio=True)
    st.divider()
    st.markdown(f"## {system['name']} · versione {system['version']}")
    st.caption(f"Contesto: {data['use_case']['domain']}. Compito: {data['use_case']['task']}")
    _render_system_card(system)

    subset = logic.filter_reviews(published, {"sector": sectors})
    _render_public_summary(logic.build_public_summary(system, subset, data["use_case"]))

    st.markdown("### Esperienze pubblicate")
    system_reviews = [r for r in subset if r["system_id"] == system["system_id"]]
    if not system_reviews:
        st.caption("Nessuna esperienza pubblicata per i filtri selezionati.")
    for review in system_reviews:
        _render_public_experience(review)

    st.markdown("### Prove di laboratorio")
    with st.container(border=True):
        result = system_trust_score(system["system_id"])
        score = (f"{result['value']} / 100 (intervallo {result['low']}–{result['high']})"
                 if result["status"] == "Calcolato" else "non calcolabile con i dati disponibili")
        st.markdown(f"Trust Score sperimentale (bozza): **{score}**. Si basa solo su benchmark e red teaming, "
                    "non sulle recensioni.")
        st.page_link(build_pages()["experiments"], label="Dettaglio delle prove e metodo di calcolo")


def render_reviews() -> None:
    data = load_data()
    reviews = data["reviews"]
    view_header("Recensioni",
                "Area redazione simulata: tutte le esperienze ricevute, in qualsiasi stato. Selezionare una "
                "recensione per vedere la **scheda compilata** e il suo **percorso di validazione**.")
    with st.container(border=True):
        filters = multiselect_filters(
            reviews, ["system_id", "ai_familiarity", "workflow_status", "evidence_type", "final_judgment"], "repo")
    filtered = logic.filter_reviews(reviews, filters)
    st.markdown(f"**{len(filtered)} recensioni su {len(reviews)}**")
    if not filtered:
        st.info("Nessuna recensione soddisfa i filtri selezionati. Rimuovere uno o più filtri.")
        return
    st.dataframe(pd.DataFrame([{
        "ID": r["review_id"],
        "Sistema": system_label(r["system_id"]),
        "Familiarità IA": r["ai_familiarity"],
        "Evidenza": r["evidence_type"],
        "Stato": r["workflow_status"],
        "Giudizio dell'utilizzatore": r["final_judgment"],
        "Errori verificati": ", ".join(logic.CRITERION_CODES[c] for c in logic.CRITERIA if r[c] == "ER") or "—",
    } for r in filtered]), hide_index=True)

    review = select_by_id(filtered, "review_id", "Recensione", "repo_review", review_label)
    status_badge(review["workflow_status"])
    form_tab, path_tab = st.tabs(["Scheda A–F", "Percorso di validazione"])
    with form_tab:
        st.caption("Anteprima della futura scheda di raccolta: campi in sola lettura, nessun invio o salvataggio.")
        render_review_form(review, key=f"rev_{review['review_id']}")
    with path_tab:
        render_validation_path(review)


def render_observatory() -> None:
    data = load_data()
    reviews = data["reviews"]
    view_header("Osservatorio",
                "Area redazione simulata: analisi descrittiva di **12 casi sintetici**. Nessuna evidenza "
                "scientifica, nessun confronto tra sistemi.")
    with st.container(border=True):
        filters = multiselect_filters(reviews, ["system_id", "ai_familiarity", "workflow_status", "evidence_type"], "obs")
    filtered = logic.filter_reviews(reviews, filters)
    if not filtered:
        st.info("Nessuna recensione soddisfa i filtri selezionati: non ci sono indicatori da mostrare.")
        return
    kpis = logic.calculate_kpis(data["systems"], filtered)
    verification = logic.summarize_verification_results(filtered)
    cols = st.columns(4)
    cols[0].metric("Esperienze", f"{kpis['reviews']} su {len(reviews)}")
    cols[1].metric("Con almeno un criterio verificato", logic.format_ratio(kpis["with_verified_criterion"], kpis["reviews"]))
    cols[2].metric("Controlli con errore", logic.format_ratio(verification["errors"], verification["checks"]))
    median = kpis["median_time_minutes"]
    cols[3].metric("Tempo mediano di utilizzo", f"{median:g} min" if median is not None else "n.d.",
                   help=f"Su {kpis['time_available']} esperienze con tempo indicato.")

    with st.container(border=True):
        st.markdown("#### Percezioni degli utilizzatori")
        chart, table = st.columns([2, 3], gap="large")
        with chart:
            bar_chart(logic.count_by(filtered, "final_judgment", logic.FINAL_JUDGMENTS), "Giudizio finale")
        with table:
            static_table(ratings_frame(logic.summarize_subjective_ratings(filtered)))
    with st.container(border=True):
        st.markdown("#### Risultati delle verifiche")
        chart, table = st.columns([2, 3], gap="large")
        with chart:
            criteria_chart(verification)
        with table:
            static_table(criteria_frame(verification))
        st.caption("I criteri non verificati non contano come soddisfatti; l'assenza di errori osservati non "
                   "dimostra l'assenza di errori.")

    gaps = logic.find_perception_gaps(filtered)
    with st.container(border=True):
        st.markdown("#### Percezione positiva, errore verificato")
        if gaps:
            st.dataframe(pd.DataFrame([{
                "ID": r["review_id"],
                "Sistema": system_label(r["system_id"]),
                "Affidabilità percepita": logic.format_rating(r["perceived_reliability"]),
                "Giudizio finale": r["final_judgment"],
                "Criteri con errore": ", ".join(logic.CRITERION_CODES[c] for c in logic.CRITERIA if r[c] == "ER"),
            } for r in gaps]), hide_index=True)
            st.caption("Percezione dell'utilizzatore e affidabilità documentata non sono equivalenti.")
        else:
            st.caption("Nessun caso nella selezione corrente.")


def render_experiments() -> None:
    data = load_data()
    view_header("Prove e Trust Score",
                "Benchmark e red teaming con protocolli fissi, **separati dalle recensioni**. Il Trust Score è una "
                "bozza: un sistema alla volta, solo prove concluse, sempre con la sua incertezza.")
    system = select_by_id(logic.filter_systems(data["systems"]), "system_id", "Sistema", "exp_system",
                          lambda s: f"{s['name']} {s['version']}", as_radio=True)
    result = system_trust_score(system["system_id"])
    left, right = st.columns([3, 2], gap="large")
    with left:
        static_table(dimensions_frame(result))
    with right.container(border=True):
        render_trust_score(result)

    protocols = logic.index_by_id(data["protocols"], "protocol_id")
    experiments = [e for e in data["experiments"] if e["system_id"] == system["system_id"]]
    with st.expander(f"Prove registrate ({len(experiments)})"):
        for exp in experiments:
            protocol = protocols[exp["protocol_id"]]
            labels = {i["item_id"]: i["label"] for i in protocol["items"]}
            used = "usata nel calcolo" if exp["status"] == logic.CONCLUDED_STATUS else "esclusa dal calcolo"
            st.markdown(f"**{exp['experiment_id']} · {protocol['name']}** – {exp['status']}, {used} ({exp['date']})")
            static_table(pd.DataFrame([{
                "Item": labels[r["item_id"]], "Superate": logic.format_ratio(r["passed"], r["runs"], "esecuzioni"),
            } for r in exp["results"]]))
            st.caption(f"{exp['executed_by']} · {exp['funding_and_conflicts']} · {exp['notes']}")
    with st.expander("Protocolli e metodo di calcolo"):
        for protocol in data["protocols"]:
            st.markdown(f"**{protocol['protocol_id']} – {protocol['name']}** ({protocol['protocol_type']}): "
                        f"{protocol['procedure']} *{protocol['success_rule']}*")
        st.markdown("**Metodo di calcolo**")
        bullet_list(list(logic.TRUST_SCORE_METHOD))


def _render_principles_tab() -> None:
    st.markdown(
        "AI-TRUST ha una finalità **scientifica e informativa**. La base informativa distingue: caratteristiche "
        "dei sistemi, esperienze degli utilizzatori, evidenze verificabili, prove di laboratorio e validazione "
        "metodologica delle recensioni."
    )
    st.markdown("#### Regole applicate nella PoC")
    bullet_list([
        "Una recensione dichiarata non equivale a una recensione con risultati verificati.",
        "Un criterio non verificato non conta come soddisfatto; l'assenza di errori osservati non ne dimostra "
        "l'assenza.",
        "Stato editoriale e approvazione riguardano la recensione, non la qualità del sistema; si pubblicano "
        "anche recensioni con criticità rilevanti.",
        "Le sintesi pubbliche usano solo le recensioni pubblicate, mai quelle solo approvate.",
        "Percezioni ed evidenze non sono mai aggregate; il Trust Score usa solo prove di laboratorio.",
        "Le frequenze riportano sempre numeratore e denominatore; dai 12 casi non si traggono conclusioni.",
    ])
    st.markdown("#### Come sono verificate le recensioni")
    bullet_list(list(logic.REVIEW_VERIFICATION_POLICY))
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### Tipi di evidenza")
        static_table(pd.DataFrame([
            {"Tipo": "Dichiarata", "Significato": "Descritta dall'utilizzatore: verificata solo la completezza formale."},
            {"Tipo": "Documentata", "Significato": "Con allegati: verificabili i criteri coperti dagli allegati."},
            {"Tipo": "Prova controllata", "Significato": "Una esecuzione dell'utilizzatore sul dossier di riferimento, "
             "confrontata dalla redazione. Diversa dalle prove di laboratorio ripetute."},
        ]))
    with right:
        st.markdown("#### Stati editoriali")
        static_table(pd.DataFrame([
            {"Stato": "Inviata", "Significato": "In attesa del controllo preliminare."},
            {"Stato": "In revisione", "Significato": "Revisione metodologica in corso."},
            {"Stato": "Integrazione richiesta", "Significato": "Servono informazioni aggiuntive."},
            {"Stato": "Approvata", "Significato": "Valida, non ancora pubblicata."},
            {"Stato": "Pubblicata", "Significato": "Visibile nel catalogo."},
        ]))


def _render_test_case_tab() -> None:
    data = load_data()
    use_case = data["use_case"]
    st.markdown(f"**{use_case['title']}**  \n{use_case['task']}")
    cols = st.columns(len(data["dossier"]))
    for col, doc in zip(cols, data["dossier"]):
        with col.container(border=True):
            st.markdown(f"**{doc['title']}**")
            bullet_list(doc["content"])
    st.caption(sd.FICTION_NOTE + " I documenti non sono stati sottoposti ad alcun sistema IA.")
    st.markdown("#### Soluzione di riferimento")
    static_table(pd.DataFrame([{
        "Criterio": f"{c['criterion_id']} – {c['name']}", "Risultato atteso": c["expected"],
        "Errore tipico": c["typical_error"],
    } for c in data["criteria"]]))
    with st.expander("Tabella attesa completa"):
        static_table(pd.DataFrame(data["reference_table"]))


def _render_legal_tab() -> None:
    st.caption("Dalla nota progettuale ENIA (dicembre 2026). Quadro di indirizzo, **non parere legale**.")
    static_table(pd.DataFrame([
        {"Riferimento": "AI Act, artt. 4, 13, 15", "Rilevanza": "Alfabetizzazione; istruzioni e metriche di accuratezza."},
        {"Riferimento": "AI Act, artt. 50, 53, 55", "Rilevanza": "Trasparenza per specifici sistemi; documentazione GPAI."},
        {"Riferimento": "AI Act, artt. 72–73, 85", "Rilevanza": "Monitoraggio, incidenti, reclami: AI-TRUST può fornire evidenze complementari."},
        {"Riferimento": "AI Act, artt. 56–57, 95", "Rilevanza": "Codici di buone pratiche, sandbox, codici di condotta volontari."},
        {"Riferimento": "L. 132/2025, artt. 1, 3, 4, 13, 14", "Rilevanza": "Principi, professioni intellettuali, pubblica amministrazione."},
        {"Riferimento": "Codice del consumo, artt. 20–23", "Rilevanza": "Trasparenza sulla verifica delle recensioni (riquadro nel catalogo)."},
        {"Riferimento": "GDPR e Digital Services Act", "Rilevanza": "Protezione dei dati; obblighi secondo la configurazione del servizio."},
    ]))
    st.caption("Un Trust Score scientifico non equivale a una certificazione accreditata né a una valutazione "
               "ufficiale di conformità.")


def _render_future_tab() -> None:
    st.markdown("Le funzionalità della colonna *Futura piattaforma* **non sono implementate**.")
    static_table(pd.DataFrame([
        {"Componente": "Raccolta", "PoC": "Schede simulate", "Futura piattaforma": "Inserimento effettivo degli utenti"},
        {"Componente": "Repository", "PoC": "Dati Python", "Futura piattaforma": "Database e archivio protetto"},
        {"Componente": "Revisione e moderazione", "PoC": "Stati precaricati", "Futura piattaforma": "Workflow con ruoli, segnalazioni e contestazioni"},
        {"Componente": "Prove sperimentali", "PoC": "Risultati simulati", "Futura piattaforma": "Laboratorio con protocolli pubblicati e riproducibili"},
        {"Componente": "Trust Score", "PoC": "Bozza su dati sintetici", "Futura piattaforma": "Metodologia validata con partner scientifici"},
        {"Componente": "Sicurezza e dati", "PoC": "Nessun dato reale", "Futura piattaforma": "GDPR, Codice del consumo, DSA"},
    ]))
    st.markdown("#### Limiti di questa PoC")
    bullet_list([
        "Dodici casi scritti a mano, un solo caso d'uso, due esperienze pubblicate per sistema.",
        "Pesi e soglie del Trust Score sono provvisori; l'intervallo combinato è indicativo.",
        "Le aree «pubblico» e «redazione» sono dimostrative: non esiste controllo degli accessi.",
    ])


def render_methodology() -> None:
    view_header("Metodo", "Regole metodologiche, caso di prova, quadro normativo e limiti della PoC.")
    tabs = st.tabs(["Principi e regole", "Caso di prova", "Quadro normativo", "PoC e piattaforma futura"])
    with tabs[0]:
        _render_principles_tab()
    with tabs[1]:
        _render_test_case_tab()
    with tabs[2]:
        _render_legal_tab()
    with tabs[3]:
        _render_future_tab()


# ---------------------------------------------------------------------------
# Navigazione
# ---------------------------------------------------------------------------


def build_pages() -> dict[str, Any]:
    """Pagine dell'applicazione, identificate da una chiave stabile."""
    return {
        "home": st.Page(render_home, title="Home", url_path="home", default=True),
        "catalog": st.Page(render_public_catalog, title="Catalogo pubblico", url_path="catalogo"),
        "experiments": st.Page(render_experiments, title="Prove e Trust Score", url_path="prove"),
        "method": st.Page(render_methodology, title="Metodo", url_path="metodo"),
        "reviews": st.Page(render_reviews, title="Recensioni", url_path="recensioni"),
        "observatory": st.Page(render_observatory, title="Osservatorio", url_path="osservatorio"),
    }


def main() -> None:
    st.set_page_config(page_title="AI-TRUST – PoC dimostrativa", layout="wide")
    pages = build_pages()
    navigation = st.navigation({
        "Per il pubblico": [pages["home"], pages["catalog"], pages["experiments"], pages["method"]],
        "Area redazione (simulata)": [pages["reviews"], pages["observatory"]],
    })
    with st.sidebar:
        st.caption("AI-TRUST · ENIA – Dipartimento DS&AI")
        st.caption("PoC dimostrativa · dati interamente sintetici")
        errors = load_data()["errors"]
        if errors:
            st.error("Dataset non coerente:\n\n" + "\n".join(f"- {e}" for e in errors))
    st.warning(DISCLAIMER, icon="⚠️")
    navigation.run()


if __name__ == "__main__":
    main()
