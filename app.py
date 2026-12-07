"""AI-TRUST – Proof of Concept dimostrativa (Streamlit).

Avvio: ``streamlit run app.py``

Tutti i dati provengono da ``synthetic_data.py``; tutti i calcoli da
``logic.py``. Questo modulo contiene solo navigazione, componenti grafici e
rendering delle otto viste. Nessuna vista modifica i record.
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
OUTCOME_BADGE_COLORS = {"OK": "green", "ER": "red", "NV": "gray"}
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
    "sector": "Settore",
}


# ---------------------------------------------------------------------------
# Dati
# ---------------------------------------------------------------------------


@st.cache_data
def load_data() -> dict[str, Any]:
    """Carica il dataset sintetico e lo valida una sola volta per sessione server."""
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


def select_review(reviews: list[dict[str, Any]], label: str, key: str) -> dict[str, Any]:
    """Selettore di una recensione basato sull'identificativo (stabile tra un'esecuzione e l'altra)."""
    by_id = logic.index_by_id(reviews, "review_id")
    review_id = st.selectbox(label, list(by_id), format_func=lambda rid: review_label(by_id[rid]), key=key)
    return by_id[review_id]


def select_system(systems: list[dict[str, Any]], label: str, key: str, as_radio: bool = False) -> dict[str, Any]:
    """Selettore di un sistema basato sull'identificativo; l'ordine ricevuto è mantenuto."""
    by_id = logic.index_by_id(systems, "system_id")
    widget = st.radio if as_radio else st.selectbox
    kwargs = {"horizontal": True} if as_radio else {}
    system_id = widget(label, list(by_id), format_func=system_label, key=key, **kwargs)
    return by_id[system_id]


# ---------------------------------------------------------------------------
# Componenti riutilizzabili
# ---------------------------------------------------------------------------


def render_disclaimer() -> None:
    st.warning(DISCLAIMER, icon="⚠️")


def view_header(title: str, purpose: str, internal: bool = False) -> None:
    st.title(title)
    if internal:
        st.caption("Area interna simulata · vista dimostrativa, senza autenticazione né controllo degli accessi")
    st.markdown(purpose)


def status_badge(status: str) -> None:
    st.badge(f"Stato editoriale: {status}", color=STATUS_BADGE_COLORS.get(status, "gray"))


def outcome_label(code: str) -> str:
    return f"{OUTCOME_SYMBOLS[code]} {logic.OUTCOME_LABELS[code]}"


def bullet_list(items: list[str], empty_text: str = "Nessun elemento indicato.") -> None:
    if items:
        st.markdown("\n".join(f"- {item}" for item in items))
    else:
        st.caption(empty_text)


def readonly_field(label: str, value: Any, key: str) -> None:
    """Campo in sola lettura che mostra come apparirebbe la futura scheda."""
    text = "—" if value in (None, "") else str(value)
    st.text_input(label, value=text, disabled=True, key=key)


def bar_chart(counts: dict[Any, int], x_label: str, y_label: str = "Numero di recensioni",
              color: str = COLOR_TEAL, horizontal: bool = False) -> None:
    """Grafico a barre di frequenze, nell'ordine dei dati (mai ordinato per valore)."""
    frame = pd.DataFrame({x_label: [str(k) for k in counts], y_label: list(counts.values())})
    st.bar_chart(frame, x=x_label, y=y_label, color=color, horizontal=horizontal, sort=False, height=260)


def multiselect_filters(reviews: list[dict[str, Any]], fields: list[str], key_prefix: str,
                        columns: int = 3) -> dict[str, list[Any]]:
    """Crea un multiselect per ogni campo e restituisce i filtri da passare a ``logic.filter_reviews``."""
    orders = {
        "ai_familiarity": logic.LEVELS,
        "domain_expertise": logic.LEVELS,
        "workflow_status": logic.STATUSES,
        "evidence_type": logic.EVIDENCE_TYPES,
        "final_judgment": logic.FINAL_JUDGMENTS,
    }
    filters: dict[str, list[Any]] = {}
    cols = st.columns(columns)
    for i, field in enumerate(fields):
        options = logic.unique_values(reviews, field, orders.get(field))
        fmt = system_label if field == "system_id" else str
        with cols[i % columns]:
            filters[field] = st.multiselect(FIELD_LABELS[field], options, format_func=fmt,
                                            key=f"{key_prefix}_{field}", placeholder="Tutti")
    return filters


def static_table(frame: pd.DataFrame) -> None:
    """Tabella statica compatta: la prima colonna diventa l'intestazione di riga."""
    st.table(frame.set_index(frame.columns[0]))


def ratings_frame(ratings: dict[str, dict[str, Any]]) -> pd.DataFrame:
    """Tabella delle distribuzioni ordinali (frequenze e mediana, mai medie o punteggi composti).

    ``ratings`` è il risultato di ``logic.summarize_subjective_ratings``.
    """
    rows = []
    for item in ratings.values():
        row = {"Dimensione": item["label"], **item["distribution"]}
        row["Mediana"] = logic.format_rating(item["median"]) if item["median"] is not None else "n.d."
        row["Valutazioni disponibili"] = logic.format_ratio(item["n_rated"], item["n_total"])
        rows.append(row)
    return pd.DataFrame(rows)


def criteria_frame(verification: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for stats in verification["per_criterion"].values():
        rows.append({
            "Criterio": stats["label"],
            "✔ Soddisfatto": stats["OK"],
            "✖ Errore documentato": stats["ER"],
            "– Non verificato": stats["NV"],
            "Controlli effettuati": logic.format_ratio(stats["checks"], stats["reviews"], "esperienze"),
            "Soddisfatti sui controlli": logic.format_ratio(stats["OK"], stats["checks"]),
        })
    return pd.DataFrame(rows)


def criteria_chart(verification: dict[str, Any]) -> None:
    frame = criteria_frame(verification)[["Criterio", "✔ Soddisfatto", "✖ Errore documentato", "– Non verificato"]]
    st.bar_chart(frame, x="Criterio", y=["✔ Soddisfatto", "✖ Errore documentato", "– Non verificato"],
                 color=[COLOR_TEAL, COLOR_ERROR, COLOR_NEUTRAL], stack=True, sort=False, height=260,
                 horizontal=True, x_label="Numero di recensioni", y_label="Criterio")


def render_process_diagram() -> None:
    steps = [
        ("Utilizzatore", "Usa un sistema IA in un compito reale"),
        ("Raccolta dell'esperienza", "Scheda strutturata A–F"),
        ("Repository", "Archivio interno delle esperienze"),
        ("Revisione metodologica", "Controlli su processo ed evidenze"),
        ("Approvazione", "Decisione editoriale"),
        ("Pubblicazione", "Catalogo pubblico"),
        ("Osservatorio", "Analisi descrittive"),
    ]
    nodes = "\n".join(
        f'  s{i} [label="{i}. {name.replace(" ", chr(92) + "n", 1)}"];'
        for i, (name, _) in enumerate(steps, start=1)
    )
    edges = " -> ".join(f"s{i}" for i in range(1, len(steps) + 1))
    dot = (
        "digraph processo {\n"
        '  rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.3;\n'
        f'  node [shape=box, style="rounded,filled", fillcolor="#F4F6F8", color="{COLOR_TEAL}", '
        f'fontname="Helvetica", fontcolor="{COLOR_PRIMARY}", fontsize=12, margin="0.15,0.08"];\n'
        f'  edge [color="{COLOR_PRIMARY}", arrowsize=0.7];\n'
        f"{nodes}\n  {edges};\n}}"
    )
    st.graphviz_chart(dot)
    with st.expander("Dettaglio delle fasi"):
        static_table(pd.DataFrame([{"Fase": f"{i}. {name}", "Descrizione": desc}
                                   for i, (name, desc) in enumerate(steps, start=1)]))


# ---------------------------------------------------------------------------
# Scheda di recensione (sezioni A–F), riusata da più viste
# ---------------------------------------------------------------------------


def _render_section_a(review: dict[str, Any], key: str) -> None:
    system = systems_by_id()[review["system_id"]]
    c1, c2, c3 = st.columns(3)
    with c1:
        readonly_field("Identificativo recensione", review["review_id"], f"{key}_rid")
        readonly_field("Sistema IA", system["name"], f"{key}_sys")
    with c2:
        readonly_field("Versione", review["system_version"], f"{key}_ver")
        readonly_field("Fornitore", system["provider"], f"{key}_prov")
    with c3:
        readonly_field("Tipologia", system["system_type"], f"{key}_type")
        readonly_field("Data di osservazione", review["observation_date"], f"{key}_date")


def _render_section_b(review: dict[str, Any], key: str) -> None:
    use_case = load_data()["use_case"]
    c1, c2, c3 = st.columns(3)
    with c1:
        readonly_field("Caso d'uso", f"{review['use_case_id']} – {use_case['domain']}", f"{key}_uc")
    with c2:
        readonly_field("Modalità di accesso", review["access_mode"], f"{key}_access")
    with c3:
        readonly_field("Frequenza d'uso", review["frequency_of_use"], f"{key}_freq")
    st.markdown(f"**Compito svolto:** {use_case['task']}")


def _render_section_c(review: dict[str, Any], key: str) -> None:
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        readonly_field("Utilizzatore sintetico", review["synthetic_user_id"], f"{key}_user")
    with c2:
        readonly_field("Settore", review["sector"], f"{key}_sector")
    with c3:
        readonly_field("Familiarità con l'IA", review["ai_familiarity"], f"{key}_fam")
    with c4:
        readonly_field("Competenza nel dominio", review["domain_expertise"], f"{key}_dom")
    st.caption("La familiarità con l'IA e la competenza nel dominio applicativo sono rilevate separatamente.")
    c1, c2 = st.columns([1, 3])
    with c1:
        readonly_field("Conflitti di interesse", review["conflict_of_interest"], f"{key}_coi")
    with c2:
        readonly_field("Descrizione del conflitto", review["conflict_notes"], f"{key}_coi_notes")


def _render_section_d(review: dict[str, Any]) -> None:
    top_left, top_right = st.columns(2)
    with top_left.container(border=True):
        st.markdown("##### Valutazioni soggettive")
        st.caption("Percezioni dell'utilizzatore, scala ordinale 1–5. Non sono evidenze.")
        static_table(
            pd.DataFrame([{"Dimensione": logic.RATING_LABELS[f], "Valore": logic.format_rating(review[f])}
                          for f in logic.RATING_FIELDS])
        )
    with top_right.container(border=True):
        st.markdown("##### Errori e omissioni osservati")
        st.markdown(f"**Gravità:** {logic.severity_label(review['issue_severity'])}")
        bullet_list(review["observed_issues"], "Nessuna criticità riportata. "
                    "L'assenza di errori osservati non dimostra l'assenza di errori.")
    bottom_left, bottom_right = st.columns(2)
    with bottom_left.container(border=True):
        st.markdown("##### Verifiche effettuate")
        st.markdown(f"**Tipo di evidenza:** {review['evidence_type']}")
        if review["evidence_type"] == "Dichiarata":
            st.caption(logic.DECLARED_NOTICE)
        static_table(
            pd.DataFrame([{"Criterio": logic.CRITERION_NAMES[c], "Esito": outcome_label(review[c])}
                          for c in logic.CRITERIA])
        )
        bullet_list(review["checks_performed"], "Nessuna verifica documentata.")
        st.caption(f"Note sulla verifica: {review['verification_notes']}")
    with bottom_right.container(border=True):
        st.markdown("##### Controlli e correzioni necessarie")
        bullet_list(review["corrections_required"], "Nessuna correzione indicata.")
        minutes = review["time_spent_minutes"]
        st.markdown(f"**Tempo impiegato:** {f'{minutes} minuti' if minutes is not None else 'non indicato'}")


def render_review_sections(review: dict[str, Any], key: str, show_editorial: bool = True) -> None:
    """Mostra la scheda compilata (sezioni A–F) in sola lettura."""
    with st.expander("A – Identificazione del sistema", expanded=True):
        _render_section_a(review, key)
    with st.expander("B – Contesto d'uso", expanded=True):
        _render_section_b(review, key)
    with st.expander("C – Profilo del recensore", expanded=True):
        _render_section_c(review, key)
    with st.expander("D – Valutazione", expanded=True):
        _render_section_d(review)
    with st.expander("E – Commenti e suggerimenti", expanded=False):
        st.markdown(f"**Punti di forza:** {review['strengths']}")
        st.markdown(f"**Punti di debolezza:** {review['weaknesses']}")
        st.markdown(f"**Suggerimenti di miglioramento:** {review['improvement_suggestions']}")
    with st.expander("F – Giudizio finale e avvertenze", expanded=True):
        left, right = st.columns(2)
        with left.container(border=True):
            st.markdown("##### Giudizio dell'utilizzatore")
            st.markdown(f"**Giudizio finale:** {review['final_judgment']}")
            st.markdown(f"**Avvertenze per altri utilizzatori:** {review['user_warnings']}")
        if show_editorial:
            with right.container(border=True):
                st.markdown("##### Esito della revisione metodologica")
                st.caption("Distinto dal giudizio dell'utilizzatore e dalla qualità del sistema.")
                status_badge(review["workflow_status"])
                st.markdown(logic.editorial_decision(review))
                st.caption(f"Perimetro della validazione: {review['validation_scope']}")


# ---------------------------------------------------------------------------
# Viste
# ---------------------------------------------------------------------------


def render_home() -> None:
    data = load_data()
    st.title("AI-TRUST")
    st.subheader("Dalle esperienze d'uso alla fiducia documentata")
    st.caption("ENIA – Dipartimento DS&AI · Proof of Concept v1.0")
    st.markdown(
        "AI-TRUST è concepito come una piattaforma indipendente per la **valutazione contestuale** dei "
        "sistemi di Intelligenza Artificiale e la **validazione metodologica delle recensioni**. "
        "Trasforma le esperienze degli utilizzatori in conoscenza documentata, comprensibile e utile a "
        "cittadini, professionisti, imprese, istituzioni, ricercatori e sviluppatori."
    )
    with st.container(border=True):
        st.markdown("#### Che cosa significa certificazione metodologica")
        st.markdown(
            "- AI-TRUST **non certifica i sistemi IA** recensiti, ma la qualità metodologica del processo di "
            "recensione.\n"
            "- Non produce classifiche e non raccomanda prodotti; le recensioni non ricevono punteggi.\n"
            "- Le prove sperimentali di laboratorio (benchmark e red teaming) sono separate dalle recensioni; un "
            "eventuale Trust Score, in bozza, si basa solo su di esse e riporta sempre l'incertezza.\n"
            "- Ogni valutazione è riferita a sistema, versione, compito e condizioni d'uso.\n"
            "- Percezioni, evidenze, esiti delle verifiche e stato editoriale restano distinguibili.\n"
            "- Le recensioni ricevute non sono pubblicate automaticamente."
        )

    st.markdown("#### Il processo")
    render_process_diagram()

    st.markdown("#### La PoC in cifre")
    kpis = logic.calculate_kpis(data["systems"], data["reviews"])
    cols = st.columns(4)
    cols[0].metric("Sistemi IA sintetici", kpis["systems"])
    cols[1].metric("Esperienze sintetiche", kpis["reviews"])
    cols[2].metric("Recensioni approvate", kpis["approved"], help="Comprese quelle pubblicate.")
    cols[3].metric("Recensioni pubblicate", kpis["published"])
    st.caption("Valori calcolati sul dataset sintetico; non hanno valore statistico.")

    st.markdown("#### Tre prospettive, tre aree")
    pages = build_pages()
    cols = st.columns(3)
    with cols[0].container(border=True, height=230):
        st.markdown("**Utilizzatore**")
        st.caption("Come sarebbe raccolta un'esperienza d'uso.")
        st.page_link(pages["form"])
        st.page_link(pages["registry"])
    with cols[1].container(border=True, height=230):
        st.markdown("**Revisore / redazione**")
        st.caption("Come le esperienze sono esaminate e analizzate.")
        st.page_link(pages["repository"])
        st.page_link(pages["workflow"])
        st.page_link(pages["observatory"])
    with cols[2].container(border=True, height=230):
        st.markdown("**Lettore finale**")
        st.caption("Che cosa consulterebbe un futuro utente.")
        st.page_link(pages["catalog"])
        st.page_link(pages["experiments"])
        st.page_link(pages["method"])


def render_system_registry() -> None:
    data = load_data()
    view_header("Anagrafica sistemi",
                "Base informativa dei sistemi IA fittizi. L'elenco è in **ordine alfabetico** e non esprime "
                "alcun giudizio di qualità o affidabilità.", internal=True)
    systems = data["systems"]
    c1, c2 = st.columns(2)
    types = c1.multiselect("Tipologia", sorted({s["system_type"] for s in systems}), placeholder="Tutte")
    funcs = c2.multiselect("Funzionalità", sorted({f for s in systems for f in s["functionalities"]}),
                           placeholder="Tutte")
    selected = logic.filter_systems(systems, system_types=types, functionalities=funcs)
    st.caption(f"Sistemi corrispondenti ai filtri: {len(selected)} su {len(systems)}")
    if not selected:
        st.info("Nessun sistema corrisponde ai filtri selezionati. Modificare o rimuovere i filtri.")
        return
    st.dataframe(pd.DataFrame([{
        "ID": s["system_id"], "Nome": s["name"], "Versione": s["version"], "Tipologia": s["system_type"],
        "Funzionalità prevalente": s["primary_function"], "Modalità di accesso": ", ".join(s["access_modes"]),
    } for s in selected]), hide_index=True)

    system = select_system(selected, "Seleziona un sistema", key="registry_system")
    with st.container(border=True):
        st.markdown(f"### {system['name']} · versione {system['version']}")
        st.markdown(system["description"])
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Identificativo:** {system['system_id']}")
            st.markdown(f"**Fornitore:** {system['provider']}")
            st.markdown(f"**Tipologia:** {system['system_type']}")
            st.markdown(f"**Modalità di accesso:** {', '.join(system['access_modes'])}")
            st.markdown(f"**Periodo di osservazione:** {system['observation_period']}")
        with right:
            st.markdown("**Caratteristiche tecnologiche** (possono coesistere)")
            bullet_list(system["tech_features"])
            st.markdown("**Funzionalità**")
            bullet_list(system["functionalities"])
        linked = logic.reviews_for_system(data["reviews"], system["system_id"])
        st.metric("Esperienze sintetiche associate (tutti gli stati)", len(linked))
        st.caption("Conteggio descrittivo: il numero di esperienze non è un indicatore di qualità.")
    with st.container(border=True):
        st.markdown("**Informazioni dichiarate dal fornitore** · non verificate nella PoC")
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Classificazione AI Act dichiarata:** {system['ai_act_category_declared']}")
            st.markdown("**Documentazione del fornitore**")
            bullet_list(system["provider_documentation"])
            st.markdown("**Metriche dichiarate**")
            bullet_list(system["declared_metrics"], "Nessuna metrica dichiarata.")
        with right:
            st.markdown("**Limitazioni note dichiarate**")
            bullet_list(system["known_limitations"])
            st.markdown(f"**Scheda informativa:** {system['bugiardino_status']}")
        st.caption("Le informazioni del fornitore sono riportate come dichiarate: AI-TRUST non le verifica e "
                   "non le usa come evidenze. La classificazione ai sensi dell'AI Act spetta ai soggetti obbligati.")
        experiments = logic.get_concluded_experiments(data["experiments"], system["system_id"])
        st.caption(f"Prove sperimentali concluse su questo sistema: {len(experiments)}.")
    with st.container(border=True):
        st.markdown("**Fonti e limiti informativi**")
        st.markdown(f"- Fonte: {system['info_source']}.\n"
                    f"- Certificazioni esterne: {system['external_certifications']}.\n"
                    "- Le caratteristiche sono descrittive e non costituiscono misure di qualità "
                    "(ad esempio, il numero di parametri non è usato come indicatore).\n"
                    "- Il sistema è fittizio e non corrisponde ad alcun prodotto commerciale.")


def render_review_form_preview() -> None:
    data = load_data()
    view_header("Scheda di recensione",
                "Anteprima della futura scheda di raccolta, organizzata nelle sei sezioni del questionario. "
                "I campi sono **in sola lettura** e precompilati con dati sintetici: non è possibile inserire, "
                "salvare o inviare recensioni.", internal=True)
    review = select_review(data["reviews"], "Recensione sintetica da visualizzare", key="form_review")
    render_review_sections(review, key=f"form_{review['review_id']}")


def render_review_repository() -> None:
    data = load_data()
    reviews = data["reviews"]
    view_header("Repository recensioni",
                "Patrimonio informativo interno simulato: tutte le esperienze ricevute, in qualsiasi stato "
                "editoriale.", internal=True)
    filters = multiselect_filters(
        reviews,
        ["system_id", "ai_familiarity", "domain_expertise", "workflow_status", "evidence_type", "final_judgment"],
        key_prefix="repo",
    )
    filtered = logic.filter_reviews(reviews, filters)
    st.markdown(f"**Risultati: {len(filtered)} recensioni su {len(reviews)}**")
    if not filtered:
        st.info("Nessuna recensione soddisfa la combinazione di filtri selezionata. "
                "Rimuovere uno o più filtri per ampliare la ricerca.")
        return
    st.dataframe(pd.DataFrame([{
        "ID": r["review_id"],
        "Sistema": systems_by_id()[r["system_id"]]["name"],
        "Versione": r["system_version"],
        "Profilo": f"IA {r['ai_familiarity'].lower()} · dominio {r['domain_expertise'].lower()}",
        "Tipo di evidenza": r["evidence_type"],
        "Stato editoriale": r["workflow_status"],
        "Giudizio dell'utilizzatore": r["final_judgment"],
    } for r in filtered]), hide_index=True)
    st.divider()
    review = select_review(filtered, "Dettaglio della recensione", key="repo_review")
    with st.expander("Note interne del revisore", expanded=False):
        st.markdown(review["reviewer_notes"])
        st.caption("Visibili solo nell'area interna simulata; mai nel catalogo pubblico.")
    render_review_sections(review, key=f"repo_{review['review_id']}")


def render_validation_workflow() -> None:
    data = load_data()
    view_header("Workflow di validazione",
                "Ciclo di vita di una recensione. Stati e timeline sono **precaricati**: non è possibile "
                "approvare, respingere o modificare lo stato.", internal=True)
    review = select_review(data["reviews"], "Recensione sintetica", key="workflow_review")
    status_badge(review["workflow_status"])

    stages = logic.workflow_stage_states(review)
    cols = st.columns(len(stages))
    for i, (col, stage) in enumerate(zip(cols, stages), start=1):
        with col.container(border=True, height=185):
            st.markdown(f"**{i}. {stage['label']}**")
            st.markdown(f"{STAGE_SYMBOLS.get(stage['state'], '')} {stage['state']}")
            if stage["date"]:
                st.caption(stage["date"])

    left, right = st.columns([3, 2])
    with left:
        st.markdown("#### Timeline simulata")
        static_table(pd.DataFrame([{
            "Fase": dict(logic.WORKFLOW_STEPS)[e["step"]],
            "Data": e["date"],
            "Esito": e["outcome"],
            "Nota metodologica": e["note"] or "—",
        } for e in review["review_timeline"]]))
        st.markdown("#### Esiti dei controlli")
        static_table(pd.DataFrame([{"Controllo": c["check"], "Esito": c["outcome"]}
                                   for c in review["editorial_checks"]]))
    with right:
        with st.container(border=True):
            st.markdown("**Decisione editoriale simulata**")
            st.markdown(logic.editorial_decision(review))
        request = logic.get_integration_request(review)
        with st.container(border=True):
            st.markdown("**Richiesta di integrazione**")
            if request:
                st.markdown(f"{request['date']} – {request['outcome']}")
                st.caption(f"Motivazione: {request['note']}")
            else:
                st.caption("Nessuna richiesta di integrazione per questa recensione.")
        with st.container(border=True):
            st.markdown("**Perimetro della validazione**")
            st.markdown(review["validation_scope"])
        with st.container(border=True):
            st.markdown("**Note metodologiche del revisore (interne)**")
            st.caption(review["reviewer_notes"])
    st.info("L'approvazione metodologica non implica un giudizio positivo sul sistema: una recensione può essere "
            "pubblicabile anche quando documenta criticità rilevanti.")


def _render_observatory_perceptions(reviews: list[dict[str, Any]]) -> None:
    st.markdown("### Percezioni degli utilizzatori")
    st.caption("Valutazioni soggettive su scala ordinale: frequenze e mediane, nessuna media o punteggio composito.")
    static_table(ratings_frame(logic.summarize_subjective_ratings(reviews)))
    left, right = st.columns(2)
    with left:
        dimension = st.selectbox("Distribuzione della dimensione", logic.RATING_FIELDS,
                                 format_func=logic.RATING_LABELS.get, key="obs_dimension")
        distribution = logic.summarize_subjective_ratings(reviews)[dimension]["distribution"]
        bar_chart(distribution, "Valutazione", color=COLOR_PRIMARY)
    with right:
        st.markdown("**Giudizio finale dell'utilizzatore**")
        bar_chart(logic.count_by(reviews, "final_judgment", logic.FINAL_JUDGMENTS), "Giudizio",
                  color=COLOR_PRIMARY, horizontal=True)


def _render_observatory_verifications(reviews: list[dict[str, Any]]) -> None:
    st.markdown("### Risultati delle verifiche")
    verification = logic.summarize_verification_results(reviews)
    c1, c2, c3 = st.columns(3)
    c1.metric("Controlli effettuati sui criteri", verification["checks"],
              help=f"Su {3 * verification['reviews']} criteri potenzialmente verificabili.")
    c2.metric("Controlli soddisfatti", logic.format_ratio(verification["satisfied"], verification["checks"]))
    c3.metric("Controlli con errore documentato", logic.format_ratio(verification["errors"], verification["checks"]))
    left, right = st.columns(2)
    with left:
        st.markdown("**Esiti dei criteri C1, C2, C3**")
        criteria_chart(verification)
    with right:
        st.markdown("**Criticità documentate per gravità**")
        bar_chart(logic.count_by(reviews, "issue_severity", logic.SEVERITIES, logic.SEVERITY_MISSING_LABEL),
                  "Gravità", color=COLOR_PRIMARY, horizontal=True)
    static_table(criteria_frame(verification))
    st.caption("I criteri non verificati non sono conteggiati come soddisfatti. "
               "L'assenza di errori osservati non dimostra l'assenza di errori.")
    gaps = logic.find_perception_gaps(reviews)
    with st.container(border=True):
        st.markdown("**Percezione positiva, errore verificato**")
        if gaps:
            st.dataframe(pd.DataFrame([{
                "ID": r["review_id"],
                "Sistema": system_label(r["system_id"]),
                "Affidabilità percepita": logic.format_rating(r["perceived_reliability"]),
                "Giudizio finale": r["final_judgment"],
                "Criteri con errore": ", ".join(logic.CRITERION_CODES[c] for c in logic.CRITERIA if r[c] == "ER"),
            } for r in gaps]), hide_index=True)
            st.caption("Questi casi mostrano perché la percezione dell'utilizzatore e l'affidabilità documentata "
                       "non sono equivalenti.")
        else:
            st.caption("Nessun caso nella selezione corrente.")


def render_observatory() -> None:
    data = load_data()
    reviews = data["reviews"]
    view_header("Dashboard / Osservatorio",
                "Vista **interna simulata** di analisi descrittiva. I risultati derivano da 12 casi sintetici e "
                "non costituiscono evidenze scientifiche reali né confronti tra sistemi.", internal=True)
    with st.container(border=True):
        st.markdown("**Filtri**")
        filters = multiselect_filters(reviews, ["system_id", "ai_familiarity", "workflow_status", "evidence_type"],
                                      key_prefix="obs", columns=4)
    filtered = logic.filter_reviews(reviews, filters)
    if not filtered:
        st.info("Nessuna recensione soddisfa i filtri selezionati: non ci sono indicatori da mostrare.")
        return

    kpis = logic.calculate_kpis(data["systems"], filtered)
    cols = st.columns(4)
    cols[0].metric("Esperienze", f"{kpis['reviews']} su {len(reviews)}")
    cols[1].metric("Sistemi rappresentati", len({r["system_id"] for r in filtered}))
    cols[2].metric("Con almeno un criterio verificato",
                   logic.format_ratio(kpis["with_verified_criterion"], kpis["reviews"]))
    median = kpis["median_time_minutes"]
    cols[3].metric("Tempo mediano di utilizzo", f"{median:g} min" if median is not None else "n.d.",
                   help=f"Calcolato su {kpis['time_available']} esperienze con tempo indicato.")

    st.markdown("### Composizione delle esperienze")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Recensioni per sistema**")
        per_system = {system_label(s["system_id"]): 0 for s in logic.filter_systems(data["systems"])}
        for r in filtered:
            per_system[system_label(r["system_id"])] += 1
        bar_chart(per_system, "Sistema", horizontal=True)
        st.caption("Ordine alfabetico; il volume non è un indicatore di qualità.")
    with c2:
        st.markdown("**Stati editoriali**")
        bar_chart(logic.count_by(filtered, "workflow_status", logic.STATUSES), "Stato", horizontal=True)
    with c3:
        st.markdown("**Livello di evidenza**")
        bar_chart(logic.count_by(filtered, "evidence_type", logic.EVIDENCE_TYPES), "Evidenza", horizontal=True)
    st.markdown("**Distribuzione dei profili** (familiarità con l'IA × competenza di dominio)")
    profile = pd.crosstab(
        pd.Categorical([r["ai_familiarity"] for r in filtered], categories=logic.LEVELS),
        pd.Categorical([r["domain_expertise"] for r in filtered], categories=logic.LEVELS),
        rownames=["Familiarità IA"], colnames=["Competenza di dominio"], dropna=False,
    )
    st.table(profile)

    with st.container(border=True):
        _render_observatory_perceptions(filtered)
    with st.container(border=True):
        _render_observatory_verifications(filtered)


def _render_public_summary(summary: dict[str, Any]) -> None:
    st.markdown(f"## {summary['system_name']} · versione {summary['system_version']}")
    st.markdown(f"**Contesto d'uso:** {summary['context']}  \n**Compito svolto:** {summary['task']}")
    cols = st.columns(4)
    cols[0].metric("Esperienze pubblicate", summary["n_published"])
    cols[1].metric("Con evidenze verificate",
                   logic.format_ratio(summary["n_with_verified_evidence"], summary["n_published"]))
    cols[2].metric("Con conflitti di interesse dichiarati",
                   logic.format_ratio(summary["n_with_conflicts"], summary["n_published"]))
    cols[3].metric("Data di riferimento", summary["reference_date"] or "n.d.")
    with st.container(border=True):
        st.markdown("**Sintesi**")
        st.markdown(summary["narrative"])
    if summary["n_published"] == 0:
        return
    with st.container(border=True):
        st.markdown("#### Percezioni riferite dagli utilizzatori")
        st.caption("Frequenze delle valutazioni soggettive (scala 1–5) nelle esperienze pubblicate.")
        static_table(ratings_frame(summary["ratings"]))
        st.markdown("**Punti di forza riferiti**")
        bullet_list(summary["strengths"])
    with st.container(border=True):
        st.markdown("#### Risultati delle verifiche")
        st.caption("Esiti dei criteri oggettivi; il denominatore è il numero di esperienze pubblicate.")
        static_table(criteria_frame(summary["verification"]))
        st.markdown("**Criticità documentate**")
        bullet_list(summary["documented_issues"], "Nessuna criticità documentata nei controlli effettuati.")
        if summary["declared_issues"]:
            st.markdown("**Criticità segnalate ma non verificate**")
            bullet_list(summary["declared_issues"])
    c1, c2 = st.columns(2, gap="large")
    with c1.container(border=True):
        st.markdown("**Controlli e correzioni consigliati**")
        bullet_list(summary["recommended_checks"])
    with c2.container(border=True):
        st.markdown("**Limiti delle evidenze disponibili**")
        bullet_list(summary["limits"])
    with st.container(border=True):
        st.markdown("**Perimetro della validazione metodologica**")
        bullet_list(summary["validation_scope"])



def _render_public_experience(review: dict[str, Any]) -> None:
    view = logic.build_public_review_view(review)
    title = (f"{view['review_id']} · {view['sector']} · familiarità IA {view['ai_familiarity'].lower()} · "
             f"evidenza {view['evidence_type'].lower()}")
    with st.expander(title):
        if view["notice"]:
            st.warning(view["notice"])
        if view["conflict_of_interest"] != logic.NO_CONFLICT:
            st.warning(f"Conflitto di interesse dichiarato: {view['conflict_of_interest']}. {view['conflict_notes']}")
        else:
            st.caption("Conflitti di interesse: nessuno dichiarato.")
        left, right = st.columns(2)
        with left:
            st.markdown("**Percezioni dell'utilizzatore**")
            st.markdown("\n".join(f"- {logic.RATING_LABELS[f]}: {logic.format_rating(view[f])}"
                                  for f in logic.RATING_FIELDS))
            st.markdown(f"**Giudizio finale:** {view['final_judgment']}")
            st.markdown(f"**Punti di forza:** {view['strengths']}")
            st.markdown(f"**Avvertenze:** {view['user_warnings']}")
        with right:
            st.markdown("**Esiti dei criteri**")
            st.markdown("\n".join(f"- {logic.CRITERION_NAMES[c]}: {outcome_label(view[c])}" for c in logic.CRITERIA))
            st.markdown("**Criticità**")
            bullet_list(view["observed_issues"], "Nessuna criticità riportata.")
            st.markdown("**Correzioni necessarie**")
            bullet_list(view["corrections_required"], "Nessuna correzione indicata.")
        st.caption(f"Osservazione del {view['observation_date']} · versione {view['system_version']} · "
                   f"perimetro della validazione: {view['validation_scope']}")


def render_public_catalog() -> None:
    data = load_data()
    view_header("Catalogo pubblico",
                "Simulazione di ciò che consulterebbe un futuro utente di AI-TRUST. Sono mostrate **solo** le "
                "esperienze con stato *Pubblicata*; i sistemi sono elencati in ordine alfabetico, senza classifiche.")
    st.info(logic.METHODOLOGY_NOTICE, icon="ℹ️")
    with st.expander("Come sono verificate queste recensioni", expanded=True):
        bullet_list(list(logic.REVIEW_VERIFICATION_POLICY))
        st.caption("Dettagli nella pagina «Metodo e limiti della PoC».")
    published = logic.get_published_reviews(data["reviews"])
    c1, c2, c3 = st.columns(3)
    query = c1.text_input("Cerca per nome del sistema", placeholder="es. DocuMind")
    funcs = c2.multiselect("Funzionalità", sorted({f for s in data["systems"] for f in s["functionalities"]}),
                           placeholder="Tutte")
    sectors = c3.multiselect("Contesto d'uso (settore)", logic.unique_values(published, "sector"),
                             placeholder="Tutti")
    systems = logic.filter_systems(data["systems"], query=query, functionalities=funcs)
    if not systems:
        st.info("Nessun sistema corrisponde alla ricerca. Modificare il testo o i filtri.")
        return
    system = select_system(systems, "Sistema", key="catalog_system", as_radio=True)
    subset = logic.filter_reviews(published, {"sector": sectors})
    summary = logic.build_public_summary(system, subset, data["use_case"])
    st.divider()
    _render_public_summary(summary)
    st.markdown("### Esperienze pubblicate")
    system_reviews = [r for r in subset if r["system_id"] == system["system_id"]]
    if not system_reviews:
        st.caption("Nessuna esperienza pubblicata per i filtri selezionati.")
    for review in system_reviews:
        _render_public_experience(review)
    _render_experiments_block(system)
    st.caption("Le valutazioni non sono rappresentative dell'affidabilità generale del sistema. "
               + logic.METHODOLOGY_NOTICE)


def render_trust_score(result: dict[str, Any]) -> None:
    """Trust Score sperimentale con incertezza, oppure i motivi per cui non è calcolabile."""
    if result["status"] == "Calcolato":
        st.metric("Trust Score sperimentale (bozza)", f"{result['value']} / 100",
                  help="Intervallo indicativo tra parentesi; vedi il metodo.")
        st.markdown(f"Intervallo indicativo: **{result['low']}–{result['high']}**")
    else:
        st.metric("Trust Score sperimentale (bozza)", "Non calcolabile")
        bullet_list(result["reasons"])
    st.caption(result["notice"])


def dimensions_frame(result: dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Dimensione": d["label"],
        "Verifiche superate": logic.format_ratio(d["passed"], d["checks"]),
        "Quota (IC 95%)": logic.format_share(d["share"], d["interval"]),
        "Peso": f"{result['weights'][key]:.0%}",
    } for key, d in result["dimensions"].items()])


def _render_experiments_block(system: dict[str, Any]) -> None:
    data = load_data()
    experiments = [e for e in data["experiments"] if e["system_id"] == system["system_id"]]
    result = logic.compute_trust_score(logic.get_concluded_experiments(experiments), data["protocols"])
    st.markdown("### Prove sperimentali di laboratorio")
    with st.container(border=True):
        st.caption("Risultati separati dalle recensioni: prove ripetute con protocollo fisso, condotte dal "
                   "laboratorio. Non entrano nella sintesi delle esperienze.")
        left, right = st.columns([2, 1], gap="large")
        left.markdown("**Risultati per dimensione**")
        with left:
            static_table(dimensions_frame(result))
        with right:
            render_trust_score(result)
        st.page_link(build_pages()["experiments"], label="Protocolli, prove e metodo di calcolo")


def render_experiments() -> None:
    data = load_data()
    view_header("Prove sperimentali e Trust Score",
                "Benchmark e red teaming condotti con protocolli fissi, **separati dalle recensioni**. Il Trust "
                "Score è una **bozza metodologica**: si calcola su un sistema alla volta, solo su prove concluse e "
                "sempre con la sua incertezza.")
    st.warning(logic.TRUST_SCORE_NOTICE, icon="⚠️")
    system = select_system(logic.filter_systems(data["systems"]), "Sistema", key="exp_system", as_radio=True)
    protocols = logic.index_by_id(data["protocols"], "protocol_id")
    experiments = [e for e in data["experiments"] if e["system_id"] == system["system_id"]]
    result = logic.compute_trust_score(logic.get_concluded_experiments(experiments), data["protocols"])

    left, right = st.columns([2, 1], gap="large")
    with left:
        st.markdown(f"### {system_label(system['system_id'])}")
        static_table(dimensions_frame(result))
    with right.container(border=True):
        render_trust_score(result)

    st.markdown("### Prove registrate")
    if not experiments:
        st.info("Nessuna prova sperimentale registrata per questo sistema.")
    for exp in experiments:
        protocol = protocols[exp["protocol_id"]]
        labels = {i["item_id"]: i["label"] for i in protocol["items"]}
        used = "usata nel calcolo" if exp["status"] == logic.CONCLUDED_STATUS else "esclusa dal calcolo"
        with st.expander(f"{exp['experiment_id']} · {protocol['name']} · {exp['status']} ({used}) · {exp['date']}"):
            static_table(pd.DataFrame([{
                "Item": labels[r["item_id"]],
                "Esecuzioni": r["runs"],
                "Superate": r["passed"],
                "Quota (IC 95%)": logic.format_share(r["passed"] / r["runs"] if r["runs"] else None,
                                                     logic.wilson_interval(r["passed"], r["runs"])),
            } for r in exp["results"]]))
            st.markdown(f"**Eseguita da:** {exp['executed_by']}  \n**Campionamento:** {exp['sampling']}  \n"
                        f"**Finanziamenti e conflitti di interesse:** {exp['funding_and_conflicts']}  \n"
                        f"**Note:** {exp['notes']}")

    st.markdown("### Protocolli")
    cols = st.columns(len(data["protocols"]))
    for col, protocol in zip(cols, data["protocols"]):
        with col.container(border=True):
            st.markdown(f"**{protocol['protocol_id']} – {protocol['name']}** ({protocol['protocol_type']})")
            st.markdown(protocol["procedure"])
            st.caption(f"Regola di superamento: {protocol['success_rule']}")
            bullet_list([i["label"] for i in protocol["items"]])

    with st.container(border=True):
        st.markdown("### Metodo di calcolo")
        bullet_list(list(logic.TRUST_SCORE_METHOD))
        st.caption("Il punteggio è mostrato per un sistema alla volta: la PoC non produce tabelle o grafici di "
                   "confronto tra sistemi.")


def _render_legal_framework() -> None:
    st.markdown("Riferimenti tratti dalla nota progettuale ENIA (dicembre 2026). **Quadro di indirizzo, non "
                "parere legale**: prima di ogni candidatura vanno verificati testi vigenti, decorrenze e atti attuativi.")
    st.markdown("#### Reg. (UE) 2024/1689 – AI Act")
    static_table(pd.DataFrame([
        {"Articoli": "4, 13, 15", "Rilevanza": "Alfabetizzazione; istruzioni e metriche di accuratezza per i sistemi ad alto rischio."},
        {"Articoli": "9–11, 14, 26–27", "Rilevanza": "Gestione dei rischi, dati, documentazione, supervisione, obblighi dei deployer."},
        {"Articoli": "50, 53, 55", "Rilevanza": "Trasparenza per specifici sistemi; documentazione dei modelli GPAI."},
        {"Articoli": "72–73, 85", "Rilevanza": "Monitoraggio post-commercializzazione, incidenti, reclami: AI-TRUST può produrre evidenze complementari."},
        {"Articoli": "56–57, 95", "Rilevanza": "Codici di buone pratiche, sandbox e codici di condotta volontari."},
    ]))
    st.markdown("#### Legge 23 settembre 2025, n. 132")
    static_table(pd.DataFrame([
        {"Articoli": "1, 3, 4", "Rilevanza": "Principi generali, affidabilità, trasparenza, protezione dei dati."},
        {"Articoli": "13", "Rilevanza": "Professioni intellettuali: informazione chiara al destinatario della prestazione."},
        {"Articoli": "14", "Rilevanza": "Pubblica amministrazione: conoscibilità e tracciabilità."},
    ]))
    st.markdown("#### Garanzie specifiche per la piattaforma")
    bullet_list([
        "Codice del consumo (artt. 20–23, come modificati dal D.Lgs. 26/2023): trasparenza sulle modalità di "
        "verifica delle recensioni e divieto di pratiche ingannevoli. Nella PoC: riquadro «Come sono verificate "
        "queste recensioni» nel catalogo.",
        "GDPR (Reg. UE 2016/679) e, secondo la configurazione del servizio, Digital Services Act (Reg. UE 2022/2065).",
        "Separazione tra recensioni e risultati sperimentali, con campionamento, incertezza, ponderazioni e "
        "conflitti di interesse documentati. Nella PoC: pagina «Prove sperimentali e Trust Score» e campo "
        "conflitti di interesse nella scheda.",
        "Un Trust Score scientifico non equivale a una certificazione accreditata né a una valutazione ufficiale "
        "di conformità.",
    ])


def render_methodology() -> None:
    data = load_data()
    view_header("Metodo e limiti della PoC",
                "Fondamenti metodologici di AI-TRUST e limiti di questa dimostrazione.")
    tabs = st.tabs(["Finalità", "Evidenze e stati", "Dossier sintetico", "Soluzione di riferimento",
                    "Regole e limiti", "Quadro normativo", "Architettura futura"])
    with tabs[0]:
        st.markdown(
            "AI-TRUST ha una finalità **scientifica e informativa**: raccogliere esperienze d'uso dei sistemi IA in "
            "modo strutturato, distinguerle dalle evidenze verificabili e renderle consultabili con il loro "
            "contesto.\n\n"
            "La base informativa distingue:\n"
            "1. caratteristiche documentate dei sistemi IA;\n"
            "2. esperienze e valutazioni soggettive degli utilizzatori;\n"
            "3. evidenze osservabili e verificabili;\n"
            "4. risultati di prove sperimentali di laboratorio (benchmark e red teaming), tenuti separati "
            "dalle recensioni;\n"
            "5. validazione metodologica delle recensioni.\n\n"
            "**Giudizio soggettivo ed evidenza verificabile** non sono equivalenti: un utilizzatore può esprimere "
            "un giudizio molto positivo anche quando l'output contiene un errore verificato (nella PoC: R01, R06, "
            "R09). Per questo percezioni ed esiti delle verifiche non sono mai aggregati in un punteggio unico; "
            "il Trust Score in bozza usa solo prove di laboratorio."
        )
    with tabs[1]:
        st.markdown("#### Tipi di evidenza")
        static_table(pd.DataFrame([
            {"Tipo": "Dichiarata", "Significato": "Esperienza descritta dall'utilizzatore senza output verificabile. "
             "Verificabile solo la completezza formale."},
            {"Tipo": "Documentata", "Significato": "Esperienza corredata di allegati (es. schermate): verificabili "
             "solo i criteri coperti dagli allegati."},
            {"Tipo": "Prova controllata", "Significato": "Compito svolto dall'utilizzatore sul dossier di "
             "riferimento (una esecuzione); output confrontato dalla redazione con la soluzione di riferimento."},
        ]))
        st.caption("La «prova controllata» di una recensione resta un'esperienza d'uso: le prove sperimentali di "
                   "laboratorio, con esecuzioni ripetute e protocollo fisso, sono un'entità distinta.")
        st.markdown("#### Come sono verificate le recensioni")
        bullet_list(list(logic.REVIEW_VERIFICATION_POLICY))
        st.markdown("#### Stati editoriali")
        static_table(pd.DataFrame([
            {"Stato": "Inviata", "Significato": "Esperienza ricevuta, in attesa del controllo preliminare."},
            {"Stato": "In revisione", "Significato": "Revisione metodologica in corso."},
            {"Stato": "Integrazione richiesta", "Significato": "Servono informazioni o allegati aggiuntivi."},
            {"Stato": "Approvata", "Significato": "Metodologicamente valida, non ancora pubblicata: non alimenta "
             "le sintesi pubbliche."},
            {"Stato": "Pubblicata", "Significato": "Visibile nel catalogo; unica fonte delle sintesi pubbliche."},
        ]))
        st.caption("Lo stato editoriale descrive la recensione, non la qualità del sistema recensito.")
    with tabs[2]:
        use_case = data["use_case"]
        st.markdown(f"**Caso d'uso:** {use_case['title']}  \n**Dominio:** {use_case['domain']}  \n"
                    f"**Compito:** {use_case['task']}")
        for doc in data["dossier"]:
            with st.expander(doc["title"]):
                st.caption(sd.FICTION_NOTE)
                bullet_list(doc["content"])
        st.caption("I documenti non sono stati sottoposti ad alcun sistema IA: i risultati mostrati nella PoC "
                   "sono simulati e precaricati.")
    with tabs[3]:
        st.markdown("#### Criteri oggettivi di controllo")
        static_table(pd.DataFrame([{
            "Criterio": f"{c['criterion_id']} – {c['name']}", "Risultato atteso": c["expected"],
            "Errore tipico": c["typical_error"], "Fonti": ", ".join(c["sources"]),
        } for c in data["criteria"]]))
        st.markdown("#### Tabella attesa")
        static_table(pd.DataFrame(data["reference_table"]))
        st.caption("Legenda degli esiti: ✔ OK = soddisfatto · ✖ ER = errore documentato · – NV = non verificato.")
    with tabs[4]:
        st.markdown(
            "1. Una recensione dichiarata non equivale a una recensione con risultati verificati.\n"
            "2. Un criterio non verificato non è interpretato come soddisfatto.\n"
            "3. L'assenza di errori osservati non dimostra l'assenza di errori.\n"
            "4. Lo stato editoriale è distinto dalla qualità del sistema recensito.\n"
            "5. L'approvazione metodologica non implica un giudizio positivo sul sistema.\n"
            "6. Una recensione può essere pubblicabile anche quando documenta criticità rilevanti.\n"
            "7. Per le recensioni dichiarate la verifica riguarda il processo, non la correttezza dell'output.\n"
            "8. Le sintesi pubbliche usano esclusivamente le recensioni pubblicate.\n"
            "9. Le recensioni approvate ma non pubblicate non alimentano le sintesi pubbliche.\n"
            "10. Valutazioni soggettive ed evidenze non sono aggregate in un punteggio unico; il Trust Score "
            "in bozza usa solo prove di laboratorio concluse e riporta l'incertezza.\n"
            "11. Le frequenze di errore riportano sempre numeratore e denominatore.\n"
            "12. Dai dodici casi sintetici non si traggono conclusioni statistiche generalizzabili."
        )
        st.markdown("#### Limiti dei dodici casi simulati")
        st.markdown(
            "- Casi scritti a mano per illustrare le regole, non osservazioni reali.\n"
            "- Un solo caso d'uso e un solo dossier: nessuna generalizzazione ad altri compiti.\n"
            "- Numerosità minima (due esperienze pubblicate per sistema).\n"
            "- Le viste per ruolo non costituiscono un controllo di accesso."
        )
    with tabs[5]:
        _render_legal_framework()
    with tabs[6]:
        st.markdown("Componenti della PoC e possibile evoluzione. Le funzionalità della colonna "
                    "*Futura piattaforma* **non sono implementate**.")
        static_table(pd.DataFrame([
            {"Componente": "Anagrafica", "PoC": "Dati precaricati", "Futura piattaforma": "Archivio strutturato e aggiornabile"},
            {"Componente": "Raccolta", "PoC": "Schede simulate", "Futura piattaforma": "Inserimento effettivo degli utenti"},
            {"Componente": "Repository", "PoC": "Dati Python", "Futura piattaforma": "Database e archivio protetto"},
            {"Componente": "Revisione", "PoC": "Stati precaricati", "Futura piattaforma": "Workflow con ruoli e autorizzazioni"},
            {"Componente": "Pubblicazione", "PoC": "Viste simulate", "Futura piattaforma": "Processo editoriale effettivo"},
            {"Componente": "Osservatorio", "PoC": "Statistiche sintetiche", "Futura piattaforma": "Analisi di esperienze reali"},
            {"Componente": "Prove sperimentali", "PoC": "Risultati simulati", "Futura piattaforma": "Laboratorio con protocolli pubblicati e riproducibili"},
            {"Componente": "Trust Score", "PoC": "Bozza su dati sintetici", "Futura piattaforma": "Metodologia validata con partner scientifici"},
            {"Componente": "Moderazione", "PoC": "Controlli editoriali simulati", "Futura piattaforma": "Segnalazioni, contestazioni e tracciabilità delle decisioni"},
            {"Componente": "Trasparenza verso i consumatori", "PoC": "Informativa simulata", "Futura piattaforma": "Informativa sulla verifica delle recensioni (Codice del consumo)"},
            {"Componente": "Sicurezza e dati", "PoC": "Nessun dato reale", "Futura piattaforma": "Protezione dei dati (GDPR) e obblighi DSA secondo la configurazione"},
        ]))


# ---------------------------------------------------------------------------
# Navigazione
# ---------------------------------------------------------------------------


def build_pages() -> dict[str, Any]:
    """Pagine dell'applicazione, identificate da una chiave stabile."""
    return {
        "home": st.Page(render_home, title="Home", url_path="home", default=True),
        "registry": st.Page(render_system_registry, title="Anagrafica sistemi", url_path="anagrafica"),
        "form": st.Page(render_review_form_preview, title="Scheda di recensione", url_path="scheda"),
        "repository": st.Page(render_review_repository, title="Repository recensioni", url_path="repository"),
        "workflow": st.Page(render_validation_workflow, title="Workflow di validazione", url_path="workflow"),
        "observatory": st.Page(render_observatory, title="Dashboard / Osservatorio", url_path="osservatorio"),
        "catalog": st.Page(render_public_catalog, title="Catalogo pubblico", url_path="catalogo"),
        "experiments": st.Page(render_experiments, title="Prove sperimentali e Trust Score", url_path="prove"),
        "method": st.Page(render_methodology, title="Metodo e limiti della PoC", url_path="metodo"),
    }


def main() -> None:
    st.set_page_config(page_title="AI-TRUST – PoC dimostrativa", layout="wide")
    pages = build_pages()
    navigation = st.navigation({
        "Presentazione": [pages["home"]],
        "Area interna simulata": [pages["registry"], pages["form"], pages["repository"],
                                  pages["workflow"], pages["observatory"]],
        "Consultazione": [pages["catalog"], pages["experiments"], pages["method"]],
    })
    with st.sidebar:
        st.caption("AI-TRUST · ENIA – Dipartimento DS&AI")
        st.caption("PoC dimostrativa · dati interamente sintetici")
        errors = load_data()["errors"]
        if errors:
            st.error("Dataset non coerente:\n\n" + "\n".join(f"- {e}" for e in errors))
    render_disclaimer()
    navigation.run()
    st.divider()
    st.caption("AI-TRUST – PoC dimostrativa | Dati interamente sintetici | "
               "Non destinata a valutazioni reali dei sistemi IA")


if __name__ == "__main__":
    main()
