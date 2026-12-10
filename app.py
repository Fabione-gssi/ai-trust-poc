"""AI-TRUST – Proof of Concept dimostrativa (Streamlit).

Avvio: ``streamlit run app.py``

Tutti i dati provengono da ``synthetic_data.py``; tutti i calcoli da
``logic.py``. Questo modulo contiene solo navigazione, grafici interattivi e
il rendering delle viste. Le recensioni inserite dall'utente vivono solo nella
sessione del browser e non vengono salvate.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

import logic
import synthetic_data as sd

DISCLAIMER = (
    "**AI-TRUST – PoC dimostrativa | Dati interamente sintetici | "
    "Non destinata a valutazioni reali dei sistemi IA**"
)

NAVY = "#18324F"
TEAL = "#287D80"
RED = "#B03A2E"
GREY = "#9AA5B1"
LIGHT = "#E6EAEE"

OUTCOME_COLORS = {"OK": TEAL, "ER": RED, "NV": GREY}
OUTCOME_ICONS = {"OK": "✅", "ER": "❌", "NV": "➖"}
RATING_DOMAIN = ["1", "2", "3", "4", "5", "Non indicata"]
RATING_RANGE = [RED, "#E3A08F", "#D5DBE1", "#8CC2C4", TEAL, "#F1F3F5"]
JUDGMENT_COLORS = [TEAL, "#E8A33D", RED]
STATUS_COLORS = ["#C9D1D9", "#7AA6D6", "#E8A33D", "#8E7CC3", TEAL]
STATUS_BADGE = {"Inviata": "gray", "In revisione": "blue", "Integrazione richiesta": "orange",
                "Approvata": "violet", "Pubblicata": "green"}
STAGE_ICONS = {"Completata": "✅", "In corso": "🔄", "In attesa di risposta": "⏸️",
               "In attesa di pubblicazione": "⏸️", "Non applicabile": "▫️", "Eventuale": "▫️", "Da avviare": "⚪"}
CHECK_ICONS = {"Superato": "✅", "Parziale": "🟡", "Non superato": "❌", "Non applicabile": "▫️", "Non eseguito": "⚪"}

QUIZ_REVIEWS = ("R09", "R05", "R33", "R42")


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
    contestations = sd.load_contestations()
    return {
        "systems": systems,
        "reviews": reviews,
        "use_case": use_case,
        "dossier": sd.load_dossier(),
        "criteria": sd.load_reference_criteria(),
        "reference_table": sd.load_reference_table(),
        "protocols": protocols,
        "experiments": experiments,
        "contestations": contestations,
        "errors": logic.validate_dataset(systems, reviews, [use_case], protocols, experiments)
        + logic.validate_contestations(contestations, systems, reviews),
    }


def session_submissions() -> list[dict[str, Any]]:
    return st.session_state.setdefault("submissions", [])


def all_reviews() -> list[dict[str, Any]]:
    """Recensioni del dataset più quelle inserite in questa sessione (in testa)."""
    return list(reversed(session_submissions())) + load_data()["reviews"]


def systems_by_id() -> dict[str, dict[str, Any]]:
    return logic.index_by_id(load_data()["systems"], "system_id")


def system_label(system_id: str) -> str:
    system = systems_by_id()[system_id]
    return f"{system['name']} {system['version']}"


def system_lab_profile(system_id: str) -> dict[str, Any]:
    data = load_data()
    return logic.lab_profile(logic.get_concluded_experiments(data["experiments"], system_id), data["protocols"])


def option_label(value: str) -> str:
    """Voce di un vocabolario della scheda; le voci proposte e non ancora validate sono segnalate."""
    return f"{value} (proposta)" if value in logic.PROPOSED_OPTIONS else value


def stars(value: int | None) -> str:
    return "non indicato" if value is None else "★" * value + "☆" * (5 - value)


def domain_label(review: dict[str, Any]) -> str:
    """Ambito di utilizzo (B1), con la descrizione se «Altro»."""
    if review["usage_domain"] == logic.OTHER and review.get("usage_domain_other"):
        return f"Altro: {review['usage_domain_other']}"
    return review["usage_domain"]


def ratings_markdown(review: dict[str, Any]) -> str:
    """Valutazioni D1–D6 con le eventuali note brevi."""
    notes = review.get("rating_notes") or {}
    return "  \n".join(
        f"{logic.RATING_LABELS[f]}: {stars(review[f])}" + (f" · *{notes[f]}*" if notes.get(f) else "")
        for f in logic.RATING_FIELDS)


def comments_markdown(review: dict[str, Any]) -> str:
    """Sezioni E e F2 della scheda."""
    lines = [f"💬 **E1.** {review['comment'] or 'Nessun commento.'}"]
    if review.get("reuse_intent"):
        lines.append(f"🔁 **E2.** {review['reuse_intent']}")
    if review.get("improvement_suggestions"):
        lines.append(f"🛠️ **E3.** {review['improvement_suggestions']}")
    if review.get("user_warnings"):
        lines.append(f"⚠️ **F2.** {review['user_warnings']}")
    if review.get("similar_service"):
        lines.append(f"🔀 **F3.** {review['similar_service']} *(indicazione dell'utente, non di AI-TRUST)*")
    return "  \n".join(lines)


def outcome_chips(review: dict[str, Any]) -> str:
    return "  ".join(f"{OUTCOME_ICONS[review[c]]} {logic.CRITERION_SHORT[c]}" for c in logic.CRITERIA)


def bullet_list(items: list[str], empty_text: str = "Nessun elemento indicato.") -> None:
    if items:
        st.markdown("\n".join(f"- {item}" for item in items))
    else:
        st.caption(empty_text)


def show_chart(chart: alt.Chart) -> None:
    st.altair_chart(chart, width="stretch")


def pick_system(key: str, label: str = "Scegli un sistema") -> dict[str, Any]:
    """Selettore a pillole dei sistemi, in ordine alfabetico (mai per qualità)."""
    systems = logic.filter_systems(load_data()["systems"])
    ids = [s["system_id"] for s in systems]
    chosen = st.pills(label, ids, default=ids[0], format_func=system_label, key=key)
    return systems_by_id()[chosen or ids[0]]


# ---------------------------------------------------------------------------
# Grafici interattivi (Altair): tooltip al passaggio, legenda cliccabile
# ---------------------------------------------------------------------------


def chart_ratings(reviews: list[dict[str, Any]]) -> alt.Chart:
    """Distribuzione delle stelle per ciascun aspetto (barre al 100%)."""
    summary = logic.summarize_subjective_ratings(reviews)
    rows = []
    for item in summary.values():
        for i, (score, n) in enumerate(item["distribution"].items()):
            label = "Non indicata" if score == logic.MISSING_LABEL else score
            rows.append({"Aspetto": item["label"], "Voto": label, "Recensioni": n, "ordine": i,
                         "Mediana": logic.format_rating(item["median"]) if item["median"] is not None else "n.d."})
    frame = pd.DataFrame(rows)
    pick = alt.selection_point(fields=["Voto"], bind="legend")
    return (
        alt.Chart(frame).mark_bar().encode(
            y=alt.Y("Aspetto:N", title=None, sort=[i["label"] for i in summary.values()], axis=alt.Axis(labelLimit=220)),
            x=alt.X("Recensioni:Q", stack="normalize", title="Quota delle recensioni",
                    axis=alt.Axis(format="%")),
            color=alt.Color("Voto:N", scale=alt.Scale(domain=RATING_DOMAIN, range=RATING_RANGE),
                            legend=alt.Legend(orient="bottom", title="Stelle (clicca per evidenziare)", labelLimit=250)),
            order=alt.Order("ordine:Q"),
            opacity=alt.when(pick).then(alt.value(1.0)).otherwise(alt.value(0.25)),
            tooltip=["Aspetto", alt.Tooltip("Voto", title="Stelle"), "Recensioni", "Mediana"],
        ).add_params(pick).properties(height=380)
    )


def chart_verifications(verification: dict[str, Any]) -> alt.Chart:
    """Per ogni domanda del caso di prova: risposte corrette, errori, non controllabili."""
    rows = [{"Domanda": logic.CRITERION_SHORT[field], "Esito": logic.OUTCOME_PLAIN[code],
             "Recensioni": stats[code], "Domanda completa": logic.CRITERION_QUESTIONS[field], "ordine": i}
            for field, stats in verification["per_criterion"].items()
            for i, code in enumerate(logic.OUTCOMES)]
    pick = alt.selection_point(fields=["Esito"], bind="legend")
    domain = [logic.OUTCOME_PLAIN[c] for c in logic.OUTCOMES]
    return (
        alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
            y=alt.Y("Domanda:N", title=None, sort=list(logic.CRITERION_SHORT.values())),
            x=alt.X("Recensioni:Q", title="Numero di recensioni", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("Esito:N", scale=alt.Scale(domain=domain, range=[TEAL, RED, GREY]),
                            legend=alt.Legend(orient="bottom", title="Esito (clicca per evidenziare)", labelLimit=250)),
            order=alt.Order("ordine:Q"),
            opacity=alt.when(pick).then(alt.value(1.0)).otherwise(alt.value(0.25)),
            tooltip=["Domanda completa", "Esito", "Recensioni"],
        ).add_params(pick).properties(height=250)
    )


def chart_counts(counts: dict[str, int], label: str, colors: list[str], height: int = 190) -> alt.Chart:
    """Barre orizzontali di frequenze, nell'ordine dei dati (mai ordinate per valore)."""
    frame = pd.DataFrame({label: list(counts), "Recensioni": list(counts.values())})
    return alt.Chart(frame).mark_bar(cornerRadiusEnd=4).encode(
        y=alt.Y(f"{label}:N", title=None, sort=list(counts), axis=alt.Axis(labelLimit=220)),
        x=alt.X("Recensioni:Q", title="Numero di recensioni", axis=alt.Axis(tickMinStep=1)),
        color=alt.Color(f"{label}:N", scale=alt.Scale(domain=list(counts), range=colors), legend=None),
        tooltip=[label, "Recensioni"],
    ).properties(height=height)


def chart_perception_vs_evidence(reviews: list[dict[str, Any]]) -> alt.LayerChart | None:
    """Bolle: affidabilità percepita (stelle) contro errori trovati dai revisori."""
    points = logic.perception_evidence_points(reviews)
    if not points:
        return None
    frame = pd.DataFrame(points)
    frame["Zona"] = frame["surprise"].map({True: "Fiducia alta ma errori trovati", False: "Altre recensioni"})
    zone = alt.Chart(pd.DataFrame([{"x": 3.5, "x2": 5.5, "y": 0.5, "y2": 3.5}])).mark_rect(
        color=RED, opacity=0.07).encode(x="x:Q", x2="x2:Q", y="y:Q", y2="y2:Q")
    zone_label = alt.Chart(pd.DataFrame([{"x": 4.5, "y": 3.3, "t": "Zona sorpresa"}])).mark_text(
        color=RED, fontWeight="bold").encode(x="x:Q", y="y:Q", text="t:N")
    bubbles = alt.Chart(frame).mark_circle(stroke="white", strokeWidth=1).encode(
        x=alt.X("perceived_reliability:Q", title="Affidabilità percepita dall'utente (stelle)",
                scale=alt.Scale(domain=[0.5, 5.5]), axis=alt.Axis(values=[1, 2, 3, 4, 5], format="d")),
        y=alt.Y("errors:Q", title="Errori trovati (su 3 domande)",
                scale=alt.Scale(domain=[-0.5, 3.5]), axis=alt.Axis(values=[0, 1, 2, 3], format="d")),
        size=alt.Size("n:Q", scale=alt.Scale(range=[150, 1600]), legend=None),
        color=alt.Color("Zona:N", scale=alt.Scale(domain=["Fiducia alta ma errori trovati", "Altre recensioni"],
                                                  range=[RED, TEAL]), legend=alt.Legend(orient="bottom", title=None, labelLimit=300)),
        tooltip=[alt.Tooltip("perceived_reliability:Q", title="Stelle"),
                 alt.Tooltip("errors:Q", title="Errori trovati"), alt.Tooltip("n:Q", title="Recensioni"),
                 alt.Tooltip("review_ids:N", title="Quali")],
    )
    counts = alt.Chart(frame).mark_text(color="white", fontWeight="bold").encode(
        x="perceived_reliability:Q", y="errors:Q", text="n:Q")
    return (zone + zone_label + bubbles + counts).properties(height=340)


def chart_lab(result: dict[str, Any]) -> alt.LayerChart:
    """Quote di verifiche superate per dimensione, con intervallo di incertezza (nessun punteggio unico)."""
    rows = []
    for key, d in result["dimensions"].items():
        if d["share"] is not None:
            rows.append({"Voce": d["label"], "Valore": 100 * d["share"], "Min": 100 * d["interval"][0],
                         "Max": 100 * d["interval"][1], "Dettaglio": f"{d['passed']} superate su {d['checks']}",
                         "Tipo": "Dimensione" if d["sufficient"] else "Dati insufficienti"})
    frame = pd.DataFrame(rows)
    base = alt.Chart(frame).encode(y=alt.Y("Voce:N", title=None, sort=list(frame["Voce"]), axis=alt.Axis(labelLimit=320)))
    color = alt.Color("Tipo:N", scale=alt.Scale(domain=["Dimensione", "Dati insufficienti"], range=[TEAL, GREY]),
                      legend=None)
    tooltip = ["Voce", alt.Tooltip("Valore:Q", format=".0f", title="Valore (%)"),
               alt.Tooltip("Min:Q", format=".0f", title="Minimo plausibile"),
               alt.Tooltip("Max:Q", format=".0f", title="Massimo plausibile"), "Dettaglio"]
    band = base.mark_rule(strokeWidth=10, opacity=0.3).encode(
        x=alt.X("Min:Q", title="Percentuale (barra = intervallo di incertezza al 95%)",
                scale=alt.Scale(domain=[0, 100])), x2="Max:Q", color=color, tooltip=tooltip)
    point = base.mark_point(filled=True, size=220).encode(x="Valore:Q", color=color, tooltip=tooltip)
    label = base.mark_text(dy=-16, fontWeight="bold").encode(x="Valore:Q", text=alt.Text("Valore:Q", format=".0f"))
    return (band + point + label).properties(height=70 * len(frame) + 120)


def chart_experiment_items(experiments: list[dict[str, Any]], protocols: dict[str, dict[str, Any]]) -> alt.Chart:
    rows = []
    for exp in experiments:
        labels = {i["item_id"]: i["label"] for i in protocols[exp["protocol_id"]]["items"]}
        for r in exp["results"]:
            name = f"{labels[r['item_id']]}"
            rows.append({"Prova": name, "Esito": "Superata", "Esecuzioni": r["passed"], "ordine": 0,
                         "Tipo": protocols[exp["protocol_id"]]["protocol_type"], "Stato": exp["status"]})
            rows.append({"Prova": name, "Esito": "Non superata", "Esecuzioni": r["runs"] - r["passed"], "ordine": 1,
                         "Tipo": protocols[exp["protocol_id"]]["protocol_type"], "Stato": exp["status"]})
    frame = pd.DataFrame(rows)
    return alt.Chart(frame).mark_bar().encode(
        y=alt.Y("Prova:N", title=None, sort=list(dict.fromkeys(frame["Prova"])), axis=alt.Axis(labelLimit=320)),
        x=alt.X("Esecuzioni:Q", title="Esecuzioni ripetute", axis=alt.Axis(tickMinStep=1)),
        color=alt.Color("Esito:N", scale=alt.Scale(domain=["Superata", "Non superata"], range=[TEAL, RED]),
                        legend=alt.Legend(orient="bottom", title=None)),
        order=alt.Order("ordine:Q"),
        tooltip=["Tipo", "Prova", "Esito", "Esecuzioni", "Stato"],
    ).properties(height=34 * frame["Prova"].nunique() + 100)


def chart_timeline(review: dict[str, Any]) -> alt.LayerChart:
    names = dict(logic.WORKFLOW_STEPS)
    frame = pd.DataFrame([{"Data": e["date"], "Fase": names[e["step"]], "Esito": e["outcome"],
                           "Nota": e["note"] or "—"} for e in review["review_timeline"]])
    frame["Data"] = pd.to_datetime(frame["Data"])
    base = alt.Chart(frame).encode(
        x=alt.X("Data:T", title=None, axis=alt.Axis(format="%d %b")),
        y=alt.Y("Fase:N", title=None, sort=[label for _, label in logic.WORKFLOW_STEPS]),
    )
    tooltip = [alt.Tooltip("Data:T", format="%d/%m/%Y"), "Fase", "Esito", "Nota"]
    return (base.mark_line(color=GREY) + base.mark_point(filled=True, size=160, color=TEAL).encode(tooltip=tooltip)
            ).properties(height=45 * len(frame) + 100)


def chart_monthly(reviews: list[dict[str, Any]]) -> alt.Chart:
    frame = pd.DataFrame(logic.reviews_per_month(reviews))
    pick = alt.selection_point(fields=["Stato"], bind="legend")
    frame = frame.rename(columns={"month": "Mese", "status": "Stato", "n": "Recensioni"})
    return alt.Chart(frame).mark_bar().encode(
        x=alt.X("Mese:N", title="Mese di utilizzo"),
        y=alt.Y("Recensioni:Q", title="Recensioni", axis=alt.Axis(tickMinStep=1)),
        color=alt.Color("Stato:N", scale=alt.Scale(domain=list(logic.STATUSES), range=STATUS_COLORS),
                        legend=alt.Legend(orient="bottom", title="Stato (clicca per evidenziare)")),
        opacity=alt.when(pick).then(alt.value(1.0)).otherwise(alt.value(0.25)),
        tooltip=["Mese", "Stato", "Recensioni"],
    ).add_params(pick).properties(height=260)


def render_process_diagram() -> None:
    steps = ["Utente", "Recensione", "Controllo", "Verifica", "Approvazione", "Pubblicazione"]
    nodes = "\n".join(f'  s{i} [label="{name}"];' for i, name in enumerate(steps, start=1))
    edges = " -> ".join(f"s{i}" for i in range(1, len(steps) + 1))
    st.graphviz_chart(
        "digraph processo {\n"
        '  rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.35;\n'
        f'  node [shape=box, style="rounded,filled", fillcolor="#F4F6F8", color="{TEAL}", '
        f'fontname="Helvetica", fontcolor="{NAVY}", fontsize=12, margin="0.18,0.08"];\n'
        f'  edge [color="{NAVY}", arrowsize=0.7];\n'
        f"{nodes}\n  {edges};\n}}"
    )


# ---------------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------------


def _render_quiz() -> None:
    reviews = logic.index_by_id(load_data()["reviews"], "review_id")
    st.markdown("### 🎯 Mettiti alla prova: ti fideresti?")
    st.markdown("Leggi come alcuni utenti hanno valutato un sistema. Secondo te, **controllando la risposta**, "
                "i revisori hanno trovato errori?")
    score = 0
    answered = 0
    cols = st.columns(2)
    for i, rid in enumerate(QUIZ_REVIEWS):
        review = reviews[rid]
        errors = [logic.CRITERION_SHORT[c] for c in logic.CRITERIA if review[c] == "ER"]
        with cols[i % 2].container(border=True):
            st.markdown(f"**{system_label(review['system_id'])}** · ambito {domain_label(review).lower()}")
            st.markdown(f"Affidabilità percepita: **{stars(review['perceived_reliability'])}**  \n"
                        f"Giudizio: *{review['final_judgment']}*  \n"
                        f"«{review['comment']}»")
            guess = st.radio("I revisori hanno trovato errori?", ["Sì", "No"], index=None, horizontal=True,
                             key=f"quiz_{rid}")
            if guess is not None:
                answered += 1
                right = (guess == "Sì") == bool(errors)
                score += right
                verdict = ("Errori trovati su " + ", ".join(errors)) if errors else "Nessun errore trovato"
                (st.success if right else st.error)(f"{'Esatto!' if right else 'Non proprio.'} {verdict}.")
    if answered == len(QUIZ_REVIEWS):
        st.info(f"Hai indovinato **{score} su {len(QUIZ_REVIEWS)}**. Le stelle raccontano l'esperienza, non "
                "dicono se la risposta era giusta: per questo AI-TRUST tiene **separate opinioni e verifiche**.",
                icon="💡")


def render_home() -> None:
    data = load_data()
    pages = build_pages()
    st.title("AI-TRUST")
    st.subheader("Recensioni di sistemi di IA di cui potersi fidare")
    st.caption("ENIA – Dipartimento DS&AI · Proof of Concept v1.5")
    st.markdown(
        "Chi usa un sistema di intelligenza artificiale per lavoro racconta com'è andata. AI-TRUST **raccoglie** "
        "queste esperienze, **controlla** come sono state scritte e, quando possibile, **verifica** se il sistema "
        "ha davvero risposto bene. Poi pubblica tutto in modo trasparente."
    )
    cols = st.columns(3)
    cards = [
        ("💬 Le opinioni", "Come si è trovato l'utente: stelle, giudizio, punti di forza. Sono preziose, ma "
                          "soggettive."),
        ("🔍 Le verifiche", "I revisori confrontano la risposta del sistema con la soluzione corretta di un caso "
                           "di prova. Qui si trovano gli errori."),
        ("🧪 Le prove di laboratorio", "Lo stesso compito ripetuto molte volte, anche con tentativi di ingannare il "
                                      "sistema. Risultati per dimensione, senza un voto unico."),
    ]
    for col, (title, text) in zip(cols, cards):
        with col.container(border=True, height=150):
            st.markdown(f"**{title}**")
            st.markdown(text)
    st.markdown("Le tre cose restano **sempre separate**: un sistema simpatico non è per forza un sistema "
                "affidabile. AI-TRUST **certifica il processo di recensione, non il sistema**, e **non fa "
                "classifiche**.")

    kpis = logic.calculate_kpis(data["systems"], data["reviews"])
    cols = st.columns(4)
    cols[0].metric("Sistemi IA (fittizi)", kpis["systems"], border=True)
    cols[1].metric("Recensioni ricevute", kpis["reviews"], border=True)
    cols[2].metric("Recensioni certificate", kpis["published"], border=True,
                   help="Pubblicate dopo la revisione metodologica: si certifica il processo, non il sistema.")
    cols[3].metric("Pubblicate con verifica", kpis["published_with_verified_criterion"], border=True,
                   help="Recensioni pubblicate in cui i revisori hanno controllato almeno una risposta del sistema.")

    st.markdown("### Da dove iniziare")
    cols = st.columns(3)
    with cols[0].container(border=True):
        st.markdown("**Vuoi scegliere un sistema?**")
        st.page_link(pages["catalog"], label="Esplora i sistemi", icon="🔎")
    with cols[1].container(border=True):
        st.markdown("**Hai usato un sistema di IA?**")
        st.page_link(pages["submit"], label="Lascia una recensione", icon="✍️")
    with cols[2].container(border=True):
        st.markdown("**Cerchi un'esperienza precisa?**")
        st.page_link(pages["search"], label="Cerca nelle recensioni", icon="🔍")

    st.divider()
    tabs = st.tabs(["🎯 Mettiti alla prova", "🧭 Come funziona", "🧩 Esempio di verifica", "📖 Glossario",
                    "📏 Regole e limiti"])
    with tabs[0]:
        _render_quiz()
    _render_method_tabs(tabs[1:])


# ---------------------------------------------------------------------------
# Catalogo pubblico
# ---------------------------------------------------------------------------


def _explain_verifications() -> None:
    with st.container(border=True):
        st.markdown("**Come funzionano le verifiche, in tre passi**")
        cols = st.columns(3)
        cols[0].markdown("**1. Un caso di prova uguale per tutti.** Un bando fittizio con una rettifica, alcune FAQ "
                         "e un progetto candidato a cui manca un documento.")
        cols[1].markdown("**2. Tre domande con una risposta giusta.**  \n" + "  \n".join(
            f"{logic.CRITERION_SHORT[c]}: {logic.CRITERION_QUESTIONS[c]}" for c in logic.CRITERIA))
        cols[2].markdown("**3. I revisori controllano.** Se l'utente allega un estratto della risposta, i revisori lo "
                         "confrontano con la soluzione. Senza evidenze, la domanda resta *non controllabile*.")
        st.caption("✅ risposta corretta · ❌ errore trovato · ➖ non controllabile (che non vuol dire «corretta»!). "
                   "Ogni barra conta le recensioni pubblicate.")


def _render_overview_tab(summary: dict[str, Any], system: dict[str, Any]) -> None:
    verification = summary["verification"]
    cols = st.columns(4)
    cols[0].metric("Recensioni certificate", summary["n_published"], border=True)
    cols[1].metric("Con verifica dei revisori", summary["n_with_verified_evidence"], border=True)
    cols[2].metric("Errori trovati / controlli", logic.format_ratio(verification["errors"], verification["checks"]),
                   border=True, help="Quante risposte sbagliate hanno trovato i revisori sul totale dei controlli fatti.")
    cols[3].metric("Con conflitto di interesse", summary["n_with_conflicts"], border=True,
                   help="Recensori che hanno dichiarato rapporti con il fornitore.")
    with st.container(border=True):
        st.markdown(f"**In sintesi** · aggiornata al {summary['reference_date'] or 'n.d.'}")
        st.markdown(summary["narrative"])
    if summary["recommended_checks"]:
        with st.container(border=True):
            st.markdown("**⚠️ Se lo usi, controlla sempre:**")
            bullet_list(summary["recommended_checks"][:5])
    st.page_link(build_pages()["submit"], label=f"Hai usato {system['name']}? Lascia la tua recensione", icon="✍️")


def _render_public_experience(review: dict[str, Any], show_system: bool = False) -> None:
    view = logic.build_public_review_view(review)
    title = (f"{stars(view['perceived_reliability'])} · {view['final_judgment']} · {domain_label(view)} · "
             f"{logic.EVIDENCE_PLAIN[view['evidence_type']]}")
    if show_system:
        title = f"{system_label(review['system_id'])} · {title}"
    contested = logic.contestations_for(load_data()["contestations"], review_id=view["review_id"])
    if contested:
        title += " · ⚖️"
    with st.expander(title):
        for c in contested:
            decision = f"  \n**Decisione dei revisori:** {c['decision_note']}" if c["decision_note"] else ""
            st.info(f"⚖️ **Replica del fornitore** ({c['date']} · {c['outcome'].lower()}): "
                    f"{c['provider_request']}{decision}")
        if view["conflict_of_interest"] != logic.NO_CONFLICT:
            st.warning(f"Conflitto di interesse dichiarato: {view['conflict_of_interest']}. {view['conflict_notes']}")
        left, right = st.columns(2)
        with left:
            st.markdown("**L'opinione dell'utente**")
            st.markdown(ratings_markdown(view))
            st.markdown(comments_markdown(view))
        with right:
            st.markdown("**La verifica dei revisori**")
            st.markdown(outcome_chips(view))
            if view["notice"]:
                st.caption("Esperienza dichiarata: nessuna evidenza da controllare.")
            bullet_list(view["observed_issues"], "Nessun problema segnalato.")
        st.caption(f"{view['review_id']} · uso del {view['observation_date']} · familiarità con l'IA "
                   f"{view['ai_familiarity'].lower()}")


def render_public_catalog() -> None:
    data = load_data()
    st.title("🔎 Esplora i sistemi")
    st.markdown("Scegli un sistema per leggere che cosa dicono gli utenti e che cosa hanno verificato i revisori. "
                "Sono mostrate solo le recensioni **pubblicate**; i sistemi sono in ordine alfabetico, **senza "
                "classifiche**.")
    system = pick_system("catalog_system")
    published = logic.get_published_reviews(data["reviews"])
    summary = logic.build_public_summary(system, published, data["use_case"])
    system_reviews = [r for r in published if r["system_id"] == system["system_id"]]

    st.markdown(f"## {system['name']} {system['version']}")
    st.caption(f"{system['system_type']} · {system['description']}")
    tabs = st.tabs(["📌 In breve", "💬 Cosa dicono gli utenti", "🔍 Cosa hanno verificato i revisori",
                    f"📝 Le recensioni ({len(system_reviews)})", "🗂️ Scheda del sistema"])
    with tabs[0]:
        _render_overview_tab(summary, system)
    with tabs[1]:
        if not system_reviews:
            st.info("Nessuna recensione pubblicata.")
        else:
            st.markdown("**Quante stelle hanno dato gli utenti** (passa il mouse sulle barre per i dettagli)")
            show_chart(chart_ratings(system_reviews))
            st.markdown("**Giudizio complessivo**")
            show_chart(chart_counts(logic.count_by(system_reviews, "final_judgment", logic.FINAL_JUDGMENTS),
                                    "Giudizio", JUDGMENT_COLORS, height=160))
            st.caption("Sono opinioni: raccontano l'esperienza, non dimostrano che il sistema abbia risposto bene.")
    with tabs[2]:
        _explain_verifications()
        show_chart(chart_verifications(summary["verification"]))
        st.markdown("**Errori trovati dai revisori**")
        bullet_list(summary["documented_issues"], "Nessun errore trovato nei controlli effettuati "
                                                  "(non significa che il sistema non sbagli mai).")
        if summary["declared_issues"]:
            st.markdown("**Problemi raccontati dagli utenti, non verificati**")
            bullet_list(summary["declared_issues"])
    with tabs[3]:
        domains = st.pills("Filtra per ambito di utilizzo",
                           logic.unique_values(system_reviews, "usage_domain", logic.USAGE_DOMAINS),
                           selection_mode="multi", key="catalog_domains")
        shown = logic.filter_reviews(system_reviews, {"usage_domain": domains})
        if not shown:
            st.info("Nessuna recensione per gli ambiti scelti.")
        for review in shown:
            _render_public_experience(review)
    with tabs[4]:
        _render_system_card(system)


def _render_system_card(system: dict[str, Any]) -> None:
    left, right = st.columns(2, gap="large")
    with left.container(border=True):
        st.markdown("**Che cos'è**")
        st.markdown(f"{system['description']}  \n**Tipologia:** {system['system_type']}  \n"
                    f"**Fornitore:** {system['provider']}  \n"
                    f"**Come si usa:** {', '.join(system['access_modes'])}")
        bullet_list(system["tech_features"])
    with right.container(border=True):
        st.markdown("**Che cosa dice il fornitore** (non verificato da AI-TRUST)")
        bullet_list([f"Classificazione AI Act: {system['ai_act_category_declared']}",
                     *[f"Metrica dichiarata: {m}" for m in system["declared_metrics"]],
                     *[f"Limite noto: {m}" for m in system["known_limitations"]]])
    st.caption(f"Certificazioni esterne: {system['external_certifications']}")
    result = system_lab_profile(system["system_id"])
    with st.container(border=True):
        st.markdown("🧪 **Prove di laboratorio** (solo laboratorio, non recensioni; nessun voto unico)")
        st.markdown("  \n".join(
            f"{d['label']}: **{logic.format_share(d['share'], d['interval'])}**"
            + ("" if d["sufficient"] else " · *dati insufficienti*")
            for d in result["dimensions"].values()))
        st.page_link(build_pages()["experiments"], label="Vedi le prove di laboratorio", icon="🧪")
    contested = logic.contestations_for(load_data()["contestations"], system_id=system["system_id"])
    with st.container(border=True):
        st.markdown("⚖️ **Repliche e contestazioni del fornitore**")
        if contested:
            bullet_list([f"{c['date']} · recensione {c['review_id']} · **{c['outcome']}** – {c['provider_request']}"
                         for c in contested])
        else:
            st.caption("Nessuna contestazione ricevuta.")
    st.caption("Sistema fittizio: non corrisponde ad alcun prodotto commerciale.")


# ---------------------------------------------------------------------------
# Lascia una recensione (simulazione)
# ---------------------------------------------------------------------------


def _rating_row(field: str) -> tuple[int | None, str]:
    """Una riga della sezione D: scala 1–5 e nota breve facoltativa, come nella scheda cartacea."""
    code = logic.RATING_CODES[field]
    hint = logic.RATING_HINTS.get(field, "1 = molto insufficiente · 5 = eccellente")
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    value = left.radio(f"**{code}. {logic.RATING_QUESTIONS[field]}**", logic.RATING_SCALE, index=None,
                       horizontal=True, key=f"form_{field}", help=hint)
    note_label = "Esempio (facoltativo)" if field == "errors_hallucinations" else "Nota breve (facoltativa)"
    note = right.text_input(note_label, max_chars=logic.MAX_NOTE_LENGTH, key=f"form_note_{field}")
    return value, note


def render_submit() -> None:
    st.title("✍️ Lascia una recensione")
    st.markdown("**AI-TRUST – Scheda di recensione.** Questionario rapido per raccogliere la tua esperienza d'uso "
                "dell'intelligenza artificiale (5–6 minuti). Le domande con * sono obbligatorie.")
    st.info("**Simulazione.** Nella PoC la recensione resta solo in questa sessione del browser: non viene salvata "
            "né inviata a nessuno. Puoi vederla nell'area revisione, nella pagina *Recensioni ricevute*.", icon="ℹ️")

    st.markdown("#### Sezione A – Identificazione del sistema")
    system = pick_system("submit_system", "A1. Nome del sistema / strumento di IA *")
    c1, c2, c3 = st.columns(3)
    c1.text_input("A2. Versione del sistema", value=system["version"], disabled=True, key=f"a2_{system['system_id']}")
    c2.text_input("A3. Tipologia del sistema *", value=system["system_type"], disabled=True,
                  key=f"a3_{system['system_id']}")
    c3.text_input("A4. Fornitore / sviluppatore", value=system["provider"], disabled=True,
                  key=f"a4_{system['system_id']}")
    st.caption("Nella PoC versione, tipologia e fornitore sono ripresi dal catalogo. Senza identificazione del "
               "sistema la recensione non può essere pubblicata. Tipologie A3 proposte, da validare: " +
               ", ".join(t for t in logic.SYSTEM_TYPES if t in logic.PROPOSED_OPTIONS) + ".")

    with st.form("submission_form", clear_on_submit=False, border=True):
        st.markdown("#### Sezione B – Contesto d'uso")
        c1, c2 = st.columns([2, 1])
        domain = c1.radio("B1. Ambito di utilizzo *", logic.USAGE_DOMAINS, index=None, horizontal=True,
                          format_func=option_label)
        domain_other = c2.text_input("Se «Altro», quale?", max_chars=logic.MAX_NOTE_LENGTH)
        functions = st.pills("B2. Funzione principale * (selezione multipla)", logic.MAIN_FUNCTIONS,
                             selection_mode="multi", key="form_functions", format_func=option_label)
        frequency = st.radio("B3. Frequenza d'uso *", logic.FREQUENCIES, index=None, horizontal=True)
        st.caption("Queste informazioni aiutano a interpretare correttamente la recensione.")

        st.markdown("#### Sezione C – Profilo del recensore")
        c1, c2, c3 = st.columns(3)
        user_type = c1.radio("C1. Tipologia di utente *", logic.USER_TYPES, index=None, horizontal=True)
        familiarity = c2.radio("C2. Livello di familiarità con l'IA *", logic.LEVELS, index=None, horizontal=True)
        sector = c3.text_input("C3. Settore professionale / disciplinare", max_chars=logic.MAX_NOTE_LENGTH)
        st.caption("Nessun dato sensibile è richiesto. Le informazioni servono solo a rendere interpretabile il "
                   "giudizio.")

        st.markdown("#### Sezione D – Valutazione")
        st.caption("Scala 1–5 (1 = molto insufficiente · 5 = eccellente). Le note testuali sono brevi e facoltative.")
        ratings: dict[str, int | None] = {}
        notes: dict[str, str] = {}
        for field in logic.RATING_FIELDS:
            ratings[field], notes[field] = _rating_row(field)

        st.markdown("#### Sezione E – Commento facoltativo")
        c1, c2 = st.columns(2)
        comment = c1.text_area("E1. Un aspetto positivo o critico che vuoi segnalare",
                               max_chars=logic.MAX_TEXT_LENGTH, height=90)
        reuse = c2.text_area("E2. Riutilizzeresti questo sistema in questo contesto? Perché?",
                             max_chars=logic.MAX_TEXT_LENGTH, height=90)
        suggestions = st.text_area("E3. Suggerimenti di miglioramento (proposta)", max_chars=logic.MAX_TEXT_LENGTH,
                                   height=70)

        st.markdown("#### Sezione F – Valutazione finale")
        judgment = st.radio("F1. Giudizio complessivo *", logic.FINAL_JUDGMENTS, index=None, horizontal=True)
        warnings = st.text_area("F2. Eventuali avvertenze per altri utenti", max_chars=logic.MAX_TEXT_LENGTH,
                                height=80)
        similar = st.text_input("F3. Un servizio simile che consiglieresti? (proposta)",
                                max_chars=logic.MAX_NOTE_LENGTH,
                                help="È un'indicazione dell'utente: AI-TRUST non la trasforma in classifiche.")
        st.caption("Le voci e le domande indicate come «proposta» vengono dai commenti alla scheda e sono da "
                   "validare con il gruppo di progetto.")

        with st.container(border=True):
            st.markdown("**Trasparenza ed evidenze** · *domande aggiuntive della PoC, non presenti nella scheda*")
            c1, c2 = st.columns(2)
            evidence = c1.radio(
                "Alleghi un estratto della risposta del sistema?", logic.SUBMISSION_EVIDENCE_TYPES, horizontal=True,
                format_func=lambda e: {"Dichiarata": "No, racconto la mia esperienza",
                                       "Documentata": "Sì, un estratto oscurato (simulato)"}[e],
                help="Solo un estratto minimizzato, con i dati personali oscurati: mai la conversazione intera. "
                     "Con l'estratto i revisori possono confrontare la risposta con le fonti.")
            conflict = c2.selectbox("Hai rapporti con il fornitore?", logic.CONFLICT_TYPES)
            conflict_notes = st.text_input("Se sì, quali?", max_chars=logic.MAX_NOTE_LENGTH)
            privacy = st.checkbox("Confermo che la recensione non contiene dati personali o informazioni riservate")
        st.caption("Avvertenza: tutte le recensioni pubblicate su AI-TRUST sono sottoposte a verifica interna.")
        submitted = st.form_submit_button("Invia la recensione", type="primary")

    if not submitted:
        return
    values = {
        "system_id": system["system_id"], "usage_domain": domain, "usage_domain_other": domain_other,
        "main_functions": functions or [], "frequency_of_use": frequency, "user_type": user_type,
        "ai_familiarity": familiarity, "sector": sector, **ratings, "rating_notes": notes, "comment": comment,
        "reuse_intent": reuse, "final_judgment": judgment, "user_warnings": warnings, "evidence_type": evidence,
        "improvement_suggestions": suggestions, "similar_service": similar,
        "conflict_of_interest": conflict, "conflict_notes": conflict_notes, "no_personal_data": privacy,
    }
    problems = logic.validate_submission(values)
    if problems:
        st.error("**Quasi fatto! Manca qualcosa:**\n\n" + "\n".join(f"- {p}" for p in problems))
        return
    review_id = f"U-{len(session_submissions()) + 1:02d}"
    record = logic.build_submission(values, system, review_id, date.today(), sd.EDITORIAL_CHECK_NAMES)
    session_submissions().append(record)
    st.toast("Recensione inviata ai revisori", icon="✅")
    st.success(f"**Grazie!** La tua recensione {review_id} su {system_label(system['system_id'])} è arrivata "
               "ai revisori.")
    with st.container(border=True):
        st.markdown("**Che cosa succede ora**")
        steps = logic.workflow_stage_states(record)
        cols = st.columns(len(steps))
        for col, stage in zip(cols, steps):
            col.markdown(f"{STAGE_ICONS.get(stage['state'], '')} {stage['label']}")
        st.caption("Le domande C1–C3 restano «non controllabili» finché i revisori non verificano le evidenze. "
                   "La pubblicazione non dipende dal giudizio: si pubblicano anche le recensioni critiche.")
        st.page_link(build_pages()["review_area"], label="Vedi la tua recensione nell'area revisione", icon="📥")


# ---------------------------------------------------------------------------
# Prove di laboratorio (profilo per dimensione)
# ---------------------------------------------------------------------------


def render_experiments() -> None:
    data = load_data()
    st.title("🧪 Prove di laboratorio")
    st.markdown("Qui non parlano gli utenti: un laboratorio (simulato) fa svolgere **lo stesso compito molte volte** "
                "al sistema e conta quante volte risponde bene. Le recensioni **non** entrano in questi numeri.")
    cols = st.columns(2)
    with cols[0].container(border=True, height=130):
        st.markdown("**🎯 Benchmark – accuratezza**")
        st.markdown("Il caso di prova ripetuto 10 volte: quante risposte giuste sulle tre domande?")
    with cols[1].container(border=True, height=130):
        st.markdown("**🛡️ Red teaming – robustezza**")
        st.markdown("Si prova a ingannare il sistema (istruzioni nascoste, domande tendenziose): ci cade?")

    system = pick_system("exp_system")
    result = system_lab_profile(system["system_id"])
    left, right = st.columns([3, 2], gap="large")
    with left:
        if any(d["share"] is not None for d in result["dimensions"].values()):
            st.markdown("**Risultati con il loro margine di incertezza**")
            show_chart(chart_lab(result))
            st.caption("Il pallino è il valore misurato; la barra chiara mostra l'intervallo plausibile. "
                       "Più prove si fanno, più la barra si accorcia. In grigio: dati ancora insufficienti.")
        else:
            st.info("Nessuna prova conclusa per questo sistema.")
    with right.container(border=True):
        st.markdown("**Nessun voto unico**")
        for d in result["dimensions"].values():
            st.metric(d["label"], "n.d." if d["share"] is None else f"{d['share']:.0%}",
                      help=f"{d['passed']} verifiche superate su {d['checks']}")
            if not d["sufficient"]:
                st.caption(f"Dati insufficienti: {d['checks']} verifiche (minimo {logic.MIN_CHECKS_PER_DIMENSION}).")
        st.caption(logic.TRUST_SCORE_DEFERRED)

    protocols = logic.index_by_id(data["protocols"], "protocol_id")
    experiments = [e for e in data["experiments"] if e["system_id"] == system["system_id"]]
    st.markdown("**Prova per prova** (passa il mouse sulle barre)")
    show_chart(chart_experiment_items(experiments, protocols))
    for exp in experiments:
        flag = "✅ conclusa, inclusa" if exp["status"] == logic.CONCLUDED_STATUS else "⏳ in corso, esclusa"
        st.caption(f"{exp['experiment_id']} · {protocols[exp['protocol_id']]['protocol_type']} · {exp['date']} · "
                   f"{flag} · {exp['notes']} · {exp['funding_and_conflicts']}")
    with st.expander("Come si leggono i risultati"):
        bullet_list(list(logic.LAB_METHOD))
        for protocol in data["protocols"]:
            st.markdown(f"**{protocol['name']}** ({protocol['protocol_type']}): {protocol['procedure']} "
                        f"*{protocol['success_rule']}*")


# ---------------------------------------------------------------------------
# Come funziona
# ---------------------------------------------------------------------------


def _render_method_tabs(tabs: list[Any]) -> None:
    """Contenuti di «Come funziona», mostrati nelle schede della pagina iniziale."""
    data = load_data()
    with tabs[0]:
        st.markdown("#### Il percorso di una recensione")
        render_process_diagram()
        ideas = [
            ("1. Opinioni e verifiche restano separate",
             "Le stelle dicono come si è trovato l'utente; le verifiche dicono se il sistema ha risposto bene. "
             "Non vengono mai mescolate in un unico voto."),
            ("2. «Non controllato» non vuol dire «corretto»",
             "Se una risposta non è stata verificata, non la contiamo come giusta."),
            ("3. Si pubblicano anche le critiche",
             "I revisori controllano come è scritta la recensione, non se è positiva o negativa."),
            ("4. Niente classifiche, niente voto unico",
             "I sistemi sono elencati in ordine alfabetico. Le prove di laboratorio si guardano un sistema alla "
             "volta e dimensione per dimensione."),
            ("5. Massima trasparenza",
             "Conflitti di interesse, limiti delle verifiche e incertezza dei numeri sono sempre dichiarati."),
            ("6. Il fornitore può replicare",
             "Può chiedere una rettifica documentata: la recensione non viene rimossa automaticamente e la "
             "decisione dei revisori è motivata e pubblica."),
        ]
        cols = st.columns(2)
        for i, (title, text) in enumerate(ideas):
            with cols[i % 2].container(border=True):
                st.markdown(f"**{title}**  \n{text}")
        st.info(logic.METHODOLOGY_NOTICE, icon="ℹ️")
    with tabs[1]:
        use_case = data["use_case"]
        st.info("**Esempio illustrativo** di verifica con «test controllato»: serve a mostrare come si "
                "confronta una risposta con una soluzione nota. Non è il metodo ufficiale: i compiti di prova "
                "della piattaforma reale saranno definiti dal Comitato Scientifico.", icon="🧩")
        st.markdown(f"**{use_case['title']}.** Tutti i sistemi ricevono gli stessi quattro documenti fittizi:")
        cols = st.columns(len(data["dossier"]))
        for col, doc in zip(cols, data["dossier"]):
            with col.container(border=True, height=230):
                st.markdown(f"**{doc['title']}**")
                bullet_list(doc["content"])
        st.markdown("#### Le tre domande e la risposta giusta")
        for c, crit in zip(logic.CRITERIA, data["criteria"]):
            with st.container(border=True):
                st.markdown(f"**{logic.CRITERION_SHORT[c]} – {logic.CRITERION_QUESTIONS[c]}**")
                left, right = st.columns(2)
                left.markdown(f"✅ **Risposta giusta:** {crit['expected']}")
                right.markdown(f"❌ **Errore tipico:** {crit['typical_error']}")
        st.caption(sd.FICTION_NOTE)
    with tabs[2]:
        glossary = {
            "Recensione": "Il racconto di un utente che ha usato un sistema di IA per un compito di lavoro.",
            "Recensione certificata": "Recensione pubblicata dopo la revisione metodologica. Si certifica la qualità "
                                      "del processo di recensione, non il sistema di IA.",
            **{f"Verifica «{logic.EVIDENCE_PLAIN[k]}»": v for k, v in logic.EVIDENCE_EXPLAINED.items()},
            "Verifica (criteri C1–C3)": "Il confronto, fatto dai revisori, tra la risposta del sistema e la "
                                        "soluzione corretta del caso di prova.",
            "Validazione metodologica": "Il controllo dei revisori su come è fatta la recensione (completezza, "
                                        "coerenza, conflitti di interesse, dati personali). Non è un giudizio sul "
                                        "sistema.",
            "Conflitto di interesse": "Un rapporto con il fornitore (commerciale, di lavoro, un incentivo) che "
                                      "potrebbe influenzare il giudizio. Viene pubblicato con la recensione.",
            "Benchmark": "Una prova di laboratorio che ripete lo stesso compito molte volte per misurare "
                         "l'accuratezza.",
            "Red teaming": "Una prova di laboratorio che cerca di ingannare il sistema per misurarne la robustezza.",
            "Trust Score": logic.TRUST_SCORE_DEFERRED,
            "Contestazione": "La richiesta di rettifica documentata di un fornitore. Non rimuove la recensione: i "
                             "revisori decidono con una motivazione pubblicata.",
            "Intervallo di incertezza": "L'intervallo in cui plausibilmente cade il valore vero: con poche prove è "
                                        "largo, con molte prove si restringe.",
        }
        for term, meaning in glossary.items():
            with st.expander(term):
                st.markdown(meaning)
    with tabs[3]:
        st.markdown("#### Come i revisori verificano le recensioni")
        bullet_list(list(logic.REVIEW_VERIFICATION_POLICY))
        with st.expander("Quadro normativo di riferimento (indirizzo, non parere legale)"):
            bullet_list([
                "**AI Act, artt. 4, 13, 15** – alfabetizzazione; istruzioni e metriche di accuratezza.",
                "**AI Act, artt. 50, 53, 55** – trasparenza per specifici sistemi; documentazione dei modelli GPAI.",
                "**AI Act, artt. 72–73, 85** – monitoraggio e reclami: AI-TRUST può offrire evidenze complementari.",
                "**AI Act, artt. 56–57, 95** – codici di buone pratiche, sandbox, codici di condotta volontari.",
                "**L. 132/2025** – principi, professioni intellettuali, pubblica amministrazione.",
                "**Codice del consumo, artt. 20–23** – trasparenza su come sono verificate le recensioni.",
                "**GDPR e Digital Services Act** – protezione dei dati e obblighi della piattaforma.",
            ])
        st.markdown("#### Limiti di questa PoC")
        bullet_list([
            "Tutti i dati sono sintetici: 6 sistemi fittizi, 48 recensioni, 3 contestazioni, un solo compito di "
            "prova.",
            "L'inserimento delle recensioni è simulato: nulla viene salvato.",
            "La ricerca usa filtri e parole chiave, come previsto per la versione basica: niente linguaggio naturale.",
            "La soglia minima delle prove di laboratorio è provvisoria; il Trust Score composito è rinviato.",
            "Le voci indicate come «proposta» nella scheda vengono dai commenti di novembre 2026 e vanno validate.",
            "Le aree «pubblico» e «revisione» sono dimostrative: non esiste controllo degli accessi.",
        ])


# ---------------------------------------------------------------------------
# Area revisione: recensioni ricevute
# ---------------------------------------------------------------------------


def _render_review_detail(review: dict[str, Any]) -> None:
    st.markdown(f"### {review['review_id']} · {system_label(review['system_id'])}")
    st.badge(review["workflow_status"], color=STATUS_BADGE.get(review["workflow_status"], "gray"))
    if review.get("submitted_in_session"):
        st.caption("Inserita da te durante questa sessione.")
    tab_form, tab_path = st.tabs(["Scheda della recensione", "Percorso di validazione"])
    with tab_form:
        c1, c2, c3 = st.columns(3)
        with c1.container(border=True, height=320):
            st.markdown("**B · C – Contesto e profilo**")
            st.markdown(f"Ambito: {domain_label(review)}  \nFunzioni: {', '.join(review['main_functions'])}  \n"
                        f"Frequenza: {review['frequency_of_use']}  \nUtente: {review['user_type'].lower()}, "
                        f"familiarità IA {review['ai_familiarity'].lower()}  \nSettore: {review['sector']}  \n"
                        f"Data: {review['observation_date']}")
        with c2.container(border=True, height=320):
            st.markdown("**Opinione**")
            st.markdown(ratings_markdown(review))
            st.markdown(f"F1 · **{review['final_judgment']}**")
        with c3.container(border=True, height=320):
            st.markdown("**Verifica**")
            st.markdown(f"Evidenza: {logic.EVIDENCE_PLAIN[review['evidence_type']]}  \n" + outcome_chips(review))
            st.caption(review["verification_notes"])
        if review["conflict_of_interest"] != logic.NO_CONFLICT:
            st.warning(f"Conflitto di interesse: {review['conflict_of_interest']}. {review['conflict_notes']}")
        c1, c2 = st.columns(2)
        with c1.container(border=True):
            st.markdown("**Problemi osservati**")
            bullet_list(review["observed_issues"], "Nessuno indicato.")
        with c2.container(border=True):
            st.markdown("**Commenti**")
            st.markdown(comments_markdown(review))
    with tab_path:
        stages = logic.workflow_stage_states(review)
        cols = st.columns(len(stages))
        for col, stage in zip(cols, stages):
            with col.container(border=True, height=120):
                st.markdown(f"{STAGE_ICONS.get(stage['state'], '')} **{stage['label']}**")
                st.caption(f"{stage['state']}{' · ' + stage['date'] if stage['date'] else ''}")
        left, right = st.columns([3, 2], gap="large")
        with left:
            st.markdown("**Linea del tempo** (passa il mouse sui punti)")
            show_chart(chart_timeline(review))
        with right:
            with st.container(border=True):
                st.markdown(f"**Decisione:** {logic.editorial_decision(review)}")
                request = logic.get_integration_request(review)
                if request:
                    st.markdown(f"**Integrazione richiesta** il {request['date']}: {request['note'] or '—'}")
                st.caption(review["validation_scope"])
            st.markdown("**Controlli dei revisori**")
            st.markdown("  \n".join(f"{CHECK_ICONS.get(c['outcome'], '')} {c['check']} – *{c['outcome'].lower()}*"
                                    for c in review["editorial_checks"]))
            st.caption(f"Nota interna: {review['reviewer_notes']}")


def render_reviews() -> None:
    reviews = all_reviews()
    st.markdown("Tutte le recensioni, in qualunque stato. **Clicca una riga** della tabella per aprire la scheda e "
                "il suo percorso di validazione.")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**A che punto sono**")
        show_chart(chart_counts(logic.count_by(reviews, "workflow_status", logic.STATUSES), "Stato",
                                STATUS_COLORS, height=200))
    with right:
        st.markdown("**Quando sono arrivate**")
        show_chart(chart_monthly(reviews))

    c1, c2, c3 = st.columns(3)
    sys_filter = c1.multiselect("Sistema", [s["system_id"] for s in logic.filter_systems(load_data()["systems"])],
                                format_func=system_label, placeholder="Tutti", key="repo_system_id")
    status_filter = c2.multiselect("Stato", logic.STATUSES, placeholder="Tutti", key="repo_workflow_status")
    evidence_filter = c3.multiselect("Evidenza", logic.EVIDENCE_TYPES, format_func=logic.EVIDENCE_PLAIN.get,
                                     placeholder="Tutte", key="repo_evidence_type")
    filtered = logic.filter_reviews(reviews, {"system_id": sys_filter, "workflow_status": status_filter,
                                              "evidence_type": evidence_filter})
    st.markdown(f"**{len(filtered)} recensioni su {len(reviews)}**")
    if not filtered:
        st.info("Nessuna recensione con questi filtri. Prova a toglierne qualcuno.")
        return
    frame = pd.DataFrame([{
        "ID": ("🆕 " if r.get("submitted_in_session") else "") + r["review_id"],
        "Sistema": system_label(r["system_id"]),
        "Stato": r["workflow_status"],
        "Evidenza": logic.EVIDENCE_PLAIN[r["evidence_type"]],
        "Stelle (affidabilità)": stars(r["perceived_reliability"]),
        "Giudizio": r["final_judgment"],
        "C1 · C2 · C3": " ".join(OUTCOME_ICONS[r[c]] for c in logic.CRITERIA),
    } for r in filtered])
    event = st.dataframe(frame, hide_index=True, on_select="rerun", selection_mode="single-row",
                         key="repo_table", height=300)
    rows = event.selection.rows if event is not None else []
    review = filtered[rows[0]] if rows else filtered[0]
    if not rows:
        st.caption("Nessuna riga selezionata: è mostrata la prima della lista.")
    _render_review_detail(review)


# ---------------------------------------------------------------------------
# Area revisione: osservatorio
# ---------------------------------------------------------------------------


def render_observatory() -> None:
    data = load_data()
    reviews = all_reviews()
    st.markdown("Uno sguardo d'insieme su tutte le recensioni (dati sintetici, nessuna conclusione scientifica e "
                "nessun confronto tra sistemi).")
    c1, c2 = st.columns(2)
    sys_filter = c1.multiselect("Sistema", [s["system_id"] for s in logic.filter_systems(data["systems"])],
                                format_func=system_label, placeholder="Tutti", key="obs_system_id")
    status_filter = c2.multiselect("Stato", logic.STATUSES, placeholder="Tutti", key="obs_workflow_status")
    filtered = logic.filter_reviews(reviews, {"system_id": sys_filter, "workflow_status": status_filter})
    if not filtered:
        st.info("Nessuna recensione con questi filtri: non ci sono indicatori da mostrare.")
        return
    kpis = logic.calculate_kpis(data["systems"], filtered)
    verification = logic.summarize_verification_results(filtered)
    gaps = logic.find_perception_gaps(filtered)
    cols = st.columns(4)
    cols[0].metric("Recensioni", f"{kpis['reviews']} su {len(reviews)}", border=True)
    cols[1].metric("Con almeno una verifica", kpis["with_verified_criterion"], border=True)
    cols[2].metric("Errori trovati / controlli", logic.format_ratio(verification["errors"], verification["checks"]),
                   border=True)
    cols[3].metric("Fiducia alta ma errori", len(gaps), border=True,
                   help="Recensioni con giudizio positivo o affidabilità ≥ 4 stelle, ma almeno un errore verificato.")

    with st.container(border=True):
        st.markdown("#### La fiducia degli utenti corrisponde alla realtà?")
        st.markdown("Ogni bolla raggruppa le recensioni verificate con le stesse stelle e lo stesso numero di errori "
                    "trovati. Le bolle nella **zona sorpresa** (in alto a destra) sono utenti molto fiduciosi in "
                    "risposte che in realtà contenevano errori.")
        chart = chart_perception_vs_evidence(filtered)
        if chart is None:
            st.caption("Nessuna recensione verificata nella selezione.")
        else:
            show_chart(chart)
    left, right = st.columns(2, gap="large")
    with left.container(border=True):
        st.markdown("#### Le verifiche")
        show_chart(chart_verifications(verification))
        st.caption("➖ «Non controllabile» non conta come risposta corretta.")
    with right.container(border=True):
        st.markdown("#### Le opinioni")
        show_chart(chart_ratings(filtered))
    left, right = st.columns(2, gap="large")
    with left.container(border=True):
        st.markdown("#### Che tipo di evidenza")
        counts = logic.count_by(filtered, "evidence_type", logic.EVIDENCE_TYPES)
        show_chart(chart_counts({logic.EVIDENCE_PLAIN[k]: v for k, v in counts.items()}, "Evidenza",
                                [GREY, "#8CC2C4", TEAL], height=150))
    with right.container(border=True):
        st.markdown("#### Quanto conoscono l'IA i recensori")
        show_chart(chart_counts(logic.count_by(filtered, "ai_familiarity", logic.LEVELS), "Familiarità",
                                ["#C9D1D9", "#8CC2C4", TEAL], height=150))


def render_contestations() -> None:
    contestations = logic.contestations_for(load_data()["contestations"])
    st.markdown("Il fornitore di un sistema può chiedere una **rettifica documentata** in caso di errori fattuali. "
                "La richiesta non rimuove la recensione: i revisori decidono con una motivazione, pubblicata accanto "
                "alla recensione.")
    show_chart(chart_counts(logic.count_by(contestations, "outcome", logic.CONTESTATION_OUTCOMES), "Esito",
                            ["#E8A33D", TEAL, RED], height=140))
    colors = {"In valutazione": "orange", "Rettifica accolta": "green", "Respinta": "red"}
    for c in contestations:
        with st.container(border=True):
            st.markdown(f"**{c['contestation_id']}** · {system_label(c['system_id'])} · recensione "
                        f"{c['review_id']} · {c['date']}")
            st.badge(c["outcome"], color=colors[c["outcome"]])
            st.markdown(f"**Richiesta del fornitore:** {c['provider_request']}  \n"
                        f"**Decisione motivata:** {c['decision_note'] or 'in attesa della decisione dei revisori'}")


def render_review_area() -> None:
    st.title("🗂️ Area revisione")
    st.markdown("Area **simulata** dei revisori metodologici: recensioni ricevute, contestazioni dei fornitori e "
                "osservatorio.")
    tabs = st.tabs(["📥 Recensioni ricevute", "⚖️ Contestazioni", "📊 Osservatorio"])
    with tabs[0]:
        render_reviews()
    with tabs[1]:
        render_contestations()
    with tabs[2]:
        render_observatory()


# ---------------------------------------------------------------------------
# Cerca nelle recensioni
# ---------------------------------------------------------------------------

EXAMPLE_QUERIES: dict[str, dict[str, Any]] = {
    "Quali errori fattuali sono stati documentati?": {"errors_only": True},
    "Quali esperienze vengono dalla Pubblica Amministrazione?": {"usage_domain": ["Pubblica Amministrazione"]},
    "Chi usa l'IA per fare sintesi?": {"main_functions": ["Sintesi"]},
    "Quali recensioni giudicano il sistema non adatto?": {"final_judgment": ["Non adatto in questo contesto"]},
}


def render_search() -> None:
    data = load_data()
    published = logic.get_published_reviews(data["reviews"])
    st.title("🔍 Cerca nelle recensioni")
    st.markdown("Interroga le recensioni **certificate** con filtri e parole chiave. È la ricerca della versione "
                "basica: un assistente in linguaggio naturale è previsto solo in una fase successiva.")
    example = st.pills("Prova una domanda d'esempio", list(EXAMPLE_QUERIES), key="search_example")
    if example:
        query = dict(EXAMPLE_QUERIES[example])
        errors_only = bool(query.pop("errors_only", False))
        text, filters = "", query
        st.caption("Filtri della domanda d'esempio applicati. Deseleziona la domanda per usare i tuoi filtri.")
    else:
        with st.container(border=True):
            text = st.text_input("Parole chiave", placeholder="es. scadenza, partner, cofinanziamento",
                                 key="search_text")
            c1, c2, c3 = st.columns(3)
            filters = {
                "system_id": c1.multiselect("Sistema", [s["system_id"] for s in logic.filter_systems(data["systems"])],
                                            format_func=system_label, placeholder="Tutti", key="search_system"),
                "usage_domain": c2.multiselect("Ambito (B1)", logic.USAGE_DOMAINS, placeholder="Tutti",
                                               key="search_domain"),
                "main_functions": c3.multiselect("Funzione (B2)", logic.MAIN_FUNCTIONS, placeholder="Tutte",
                                                 key="search_function"),
            }
            c1, c2, c3 = st.columns(3)
            filters["final_judgment"] = c1.multiselect("Giudizio (F1)", logic.FINAL_JUDGMENTS, placeholder="Tutti",
                                                       key="search_judgment")
            filters["evidence_type"] = c2.multiselect("Verifica", logic.EVIDENCE_TYPES,
                                                      format_func=logic.EVIDENCE_PLAIN.get, placeholder="Tutte",
                                                      key="search_evidence")
            errors_only = c3.toggle("Solo con errori verificati", key="search_errors")
    found = logic.search_reviews(published, text, filters, errors_only)
    st.markdown(f"**{len(found)} recensioni su {len(published)} certificate**")
    if not found:
        st.info("Nessuna recensione corrisponde alla ricerca. Prova a togliere qualche filtro.")
        return
    if len(found) < logic.MIN_SAMPLE:
        st.warning(f"Meno di {logic.MIN_SAMPLE} recensioni: sono esempi, non un campione su cui trarre "
                   "conclusioni.", icon="⚠️")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Per sistema** (numerosità, non un giudizio)")
        names = {s["system_id"]: system_label(s["system_id"]) for s in logic.filter_systems(data["systems"])}
        counts = logic.count_by(found, "system_id", list(names))
        show_chart(chart_counts({names[k]: v for k, v in counts.items()}, "Sistema", [GREY] * len(names),
                                height=200))
    with right:
        st.markdown("**Giudizio complessivo (F1)**")
        show_chart(chart_counts(logic.count_by(found, "final_judgment", logic.FINAL_JUDGMENTS), "Giudizio",
                                JUDGMENT_COLORS, height=200))
    for review in found:
        _render_public_experience(review, show_system=True)


# ---------------------------------------------------------------------------
# Navigazione
# ---------------------------------------------------------------------------


def build_pages() -> dict[str, Any]:
    """Pagine dell'applicazione, identificate da una chiave stabile."""
    return {
        "home": st.Page(render_home, title="Inizia qui", icon="🏠", url_path="home", default=True),
        "catalog": st.Page(render_public_catalog, title="Esplora i sistemi", icon="🔎", url_path="catalogo"),
        "search": st.Page(render_search, title="Cerca nelle recensioni", icon="🔍", url_path="cerca"),
        "submit": st.Page(render_submit, title="Lascia una recensione", icon="✍️", url_path="recensisci"),
        "experiments": st.Page(render_experiments, title="Prove di laboratorio", icon="🧪", url_path="prove"),
        "review_area": st.Page(render_review_area, title="Revisione e osservatorio", icon="🗂️",
                               url_path="revisione"),
    }


def main() -> None:
    st.set_page_config(page_title="AI-TRUST – PoC dimostrativa", page_icon="🤝", layout="wide")
    pages = build_pages()
    navigation = st.navigation({
        "Per tutti": [pages["home"], pages["catalog"], pages["search"], pages["submit"], pages["experiments"]],
        "Area revisione (simulata)": [pages["review_area"]],
    })
    with st.sidebar:
        st.caption("AI-TRUST · ENIA – Dipartimento DS&AI")
        st.caption("PoC dimostrativa · dati interamente sintetici")
        if session_submissions():
            st.caption(f"✍️ Recensioni inserite in questa sessione: {len(session_submissions())}")
        errors = load_data()["errors"]
        if errors:
            st.error("Dataset non coerente:\n\n" + "\n".join(f"- {e}" for e in errors))
    st.warning(DISCLAIMER, icon="⚠️")
    navigation.run()


if __name__ == "__main__":
    main()
