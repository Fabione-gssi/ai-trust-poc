# AI-TRUST – Proof of Concept v1.1

> **AI-TRUST – PoC dimostrativa | Dati interamente sintetici | Non destinata a valutazioni reali dei sistemi IA**
>
> Questa applicazione è un prototipo dimostrativo. **Non è idonea alla raccolta di dati reali né al rilascio pubblico.**

## 1. Obiettivo della PoC

Fornire al gruppo di progetto (e, successivamente, a potenziali partner istituzionali e tecnologici) un oggetto
concreto, navigabile e interattivo su cui discutere l'architettura informativa e le regole metodologiche di
AI-TRUST. La PoC non è la piattaforma definitiva né un MVP: tutte le interazioni sono di consultazione,
selezione, navigazione e filtraggio su dati sintetici precaricati.

## 2. Contesto del progetto

AI-TRUST, promosso da ENIA – Dipartimento DS&AI, è concepito come piattaforma indipendente per la valutazione
contestuale dei sistemi di IA e la **validazione metodologica delle recensioni**. Principi riflessi nella PoC:

- si certifica la qualità del **processo di recensione**, non il sistema IA;
- nessuna classifica e nessuna raccomandazione commerciale; le recensioni non ricevono punteggi;
- recensioni e **prove sperimentali di laboratorio** (benchmark, red teaming) sono basi informative separate;
  il **Trust Score**, in bozza, usa solo le prove concluse e riporta sempre la propria incertezza;
- ogni valutazione è contestualizzata (sistema, versione, compito, condizioni d'uso);
- percezioni, evidenze, esiti delle verifiche e stato editoriale restano distinguibili;
- nessuna pubblicazione automatica delle recensioni.

La versione 1.1 recepisce la nota progettuale ENIA *Bugiardino e AI-Trust* (dicembre 2026): Trust Score in
bozza, benchmark e red teaming, separazione tra recensioni e risultati sperimentali, conflitti di interesse,
trasparenza sulla verifica delle recensioni (Codice del consumo), informazioni dichiarate dal fornitore e quadro
normativo.

## 3. Architettura del codice

```text
ai-trust-poc/
├── app.py               # Streamlit: navigazione, componenti grafici, rendering delle 9 viste
├── synthetic_data.py    # Dati sintetici deterministici (sistemi, dossier, 12 recensioni, prove)
├── logic.py             # Funzioni pure: validazione, filtri, indicatori, sintesi pubbliche, workflow
├── test_logic.py        # Test automatici (unittest)
├── requirements.txt
├── README.md
└── .streamlit/config.toml  # Tema (palette istituzionale) e disattivazione delle statistiche d'uso
```

Flusso: `synthetic_data` → `logic` → `app`. `logic.py` non importa Streamlit ed è interamente testabile;
`app.py` non contiene calcoli statistici propri e non modifica mai i record (i loader restituiscono copie).

Funzioni principali di `logic.py`: `validate_dataset`, `filter_reviews`, `filter_systems`,
`get_published_reviews`, `get_approved_reviews`, `calculate_kpis`, `summarize_subjective_ratings`,
`summarize_verification_results`, `find_perception_gaps`, `workflow_stage_states`,
`build_public_review_view`, `build_public_summary`, `validate_experiments`, `wilson_interval`,
`summarize_experiments`, `compute_trust_score`.

## 4. Le nove viste

| Gruppo | Vista | Contenuto |
|---|---|---|
| Presentazione | **Home** | Missione, significato della certificazione metodologica, diagramma del processo, 4 indicatori calcolati, accesso alle sezioni per prospettiva (utilizzatore, revisore, lettore). |
| Area interna simulata | **Anagrafica sistemi** | Elenco alfabetico, filtri per tipologia e funzionalità, scheda del sistema, informazioni dichiarate dal fornitore (classificazione AI Act, documentazione, metriche, limitazioni, collegamento al Bugiardino), fonti e limiti informativi. |
| | **Scheda di recensione** | Le sei sezioni A–F del questionario in sola lettura, con i conflitti di interesse dichiarati nella sezione C; la sezione D separa valutazioni soggettive, errori osservati, verifiche effettuate, correzioni necessarie. |
| | **Repository recensioni** | Tabella delle 12 recensioni, 6 filtri combinabili, conteggio risultati, dettaglio del record, gestione del caso "nessun risultato". |
| | **Workflow di validazione** | Sei fasi con stato derivato dal record, timeline, esiti dei controlli, richiesta di integrazione, decisione simulata, perimetro della validazione. |
| | **Dashboard / Osservatorio** | Indicatori e grafici descrittivi filtrabili; aree separate *Percezioni degli utilizzatori* e *Risultati delle verifiche*; casi "percezione positiva / errore verificato". |
| Consultazione | **Catalogo pubblico** | Riquadro «Come sono verificate queste recensioni», ricerca e filtri, sintesi pubblica deterministica per sistema (solo recensioni pubblicate), esperienze pubblicate con conflitti di interesse, blocco separato con le prove di laboratorio, avvertenza metodologica sempre visibile. |
| | **Prove sperimentali e Trust Score** | Un sistema alla volta: risultati per dimensione con intervallo di confidenza, Trust Score in bozza (o motivi per cui non è calcolabile), prove registrate, protocolli, metodo di calcolo. |
| | **Metodo e limiti della PoC** | Finalità, tipi di evidenza, stati editoriali, verifica delle recensioni, dossier fittizio, soluzione di riferimento C1–C3, regole, limiti, quadro normativo, architettura PoC vs futura piattaforma. |

La separazione delle viste per ruolo è **dimostrativa**: non esiste autenticazione né controllo degli accessi.

## 5. Installazione e avvio

Requisiti: Python 3.10+ e Streamlit 1.54 o successivo (verificato con Python 3.12.8 e Streamlit 1.54.0).

```bash
cd ai-trust-poc
pip install -r requirements.txt
streamlit run app.py
```

L'applicazione si apre su `http://localhost:8501`. Dopo l'installazione delle dipendenze funziona senza
connessione Internet: non effettua chiamate a servizi esterni e non scrive dati su disco.
Avviare il comando dalla cartella `ai-trust-poc` perché Streamlit carichi il tema in `.streamlit/config.toml`.

## 6. Esecuzione dei test

```bash
python -m unittest -v
python -m compileall app.py synthetic_data.py logic.py test_logic.py
```

I 61 test coprono: validità del dataset, unicità degli identificativi, integrità dei riferimenti, distribuzioni
di profili e stati, corrispondenza con la matrice di riferimento, filtri singoli/combinati/vuoti, esclusione
delle recensioni non pubblicate, indicatori, conteggio delle verifiche, gestione dei criteri NV, valori
mancanti, sottoinsiemi vuoti, stati del workflow, assenza di note interne nelle sintesi pubbliche, conflitti di
interesse, validità delle prove sperimentali, intervalli di Wilson, esclusione delle prove in corso, valori del
Trust Score, casi non calcolabili, indipendenza del Trust Score dalle recensioni.

Valori di riferimento verificati dai test sul dataset non filtrato:

| Indicatore | Valore |
|---|---|
| Sistemi | 3 |
| Recensioni | 12 |
| Approvate (incluse le pubblicate) | 8 |
| Pubblicate | 6 (2 per sistema) |
| Pubblicate con almeno un criterio verificato | 4 |
| Controlli sui criteri nelle pubblicate | 11 (8 soddisfatti, 3 con errore) |
| Trust Score sperimentale (bozza) | LexiAI 72 (53–86), BandoAssist 84 (65–94), DocuMind non calcolabile |

## 7. Dataset sintetico

Tutto in `synthetic_data.py`, scritto a mano e deterministico (nessuna generazione casuale).

- **Sistemi** (fittizi): LexiAI Demo 1.2, BandoAssist Demo 2.0, DocuMind Demo 1.5, con fornitori fittizi.
- **Caso d'uso** UC-01: verifica dell'ammissibilità di un progetto rispetto a un bando simulato.
- **Dossier**: D1 Bando, D2 Rettifica, D3 FAQ, D4 Profilo del progetto, tutti marcati come fittizi.
- **Soluzione di riferimento**: criteri C1 Scadenza, C2 Partenariato, C3 Documentazione e tabella attesa.
- **12 recensioni** (R01–R12), 4 per sistema, 4 per livello di familiarità con l'IA; la competenza di
  dominio è rilevata separatamente. Distribuzione: 6 Pubblicate, 2 Approvate, 2 Inviate, 1 In revisione,
  1 Integrazione richiesta. Esiti dei criteri come da matrice di progetto (OK / ER / NV).
- Casi intenzionali di **percezione positiva con errore verificato**: R01 (C2), R06 (C2), R09 (C1).
- Valori mancanti espliciti (`None`) in alcune valutazioni, nel tempo di utilizzo e nella gravità.
- **Conflitti di interesse** dichiarati: R05 (rapporto commerciale con il fornitore, pubblicata con
  indicazione) e R11 (incentivo per la recensione, ancora da esaminare).
- **Informazioni del fornitore** per ogni sistema, marcate come dichiarate e non verificate.
- **Prove sperimentali**: protocolli P-BM-01 (benchmark, criteri C1–C3) e P-RT-01 (red teaming, casi RT1–RT2);
  sei prove EXP-01…EXP-06, 10 esecuzioni per item. La prova di red teaming su DocuMind è «In corso» ed è
  esclusa dal calcolo: per questo il suo Trust Score non è calcolabile.

## 8. Regole di validazione e pubblicazione simulate

- Le sintesi pubbliche usano **solo** le recensioni `Pubblicata`; le `Approvata` non le alimentano.
- `NV` non è mai conteggiato come successo; le frequenze riportano sempre numeratore e denominatore.
- Una recensione `Dichiarata` non può avere criteri verificati (controllato da `validate_dataset`) e nel
  catalogo riporta che la verifica riguarda la completezza formale, non la correttezza dell'output.
- Valutazioni soggettive ed evidenze non sono mai aggregate; le scale ordinali sono descritte con frequenze e
  mediane.
- La timeline di ciascun record deve essere coerente con il suo stato (es. una recensione `Inviata` non può
  avere fasi di approvazione o pubblicazione): `validate_dataset` lo verifica e l'app mostra un errore in
  sidebar se il dataset viene reso incoerente.
- Il catalogo pubblico espone solo i campi elencati in `logic.PUBLIC_REVIEW_FIELDS`: note dei revisori,
  timeline editoriale, controlli redazionali e identificativo dell'utilizzatore sintetico sono esclusi.
- La pubblicazione non dipende dal giudizio espresso; i conflitti di interesse dichiarati sono pubblicati con
  l'esperienza (`logic.REVIEW_VERIFICATION_POLICY`, mostrata nel catalogo).
- **Trust Score (bozza)**: `compute_trust_score` riceve solo prove sperimentali di un sistema, mai recensioni.
  Usa le prove «Conclusa»; per dimensione calcola la quota di verifiche superate con intervallo di Wilson al
  95%; combina accuratezza (60%) e robustezza (40%); non è calcolato sotto 20 verifiche per dimensione;
  è mostrato per un sistema alla volta, senza confronti tra sistemi. Non è una certificazione né una
  valutazione di conformità.

## 9. Funzionalità volutamente escluse

Registrazione e autenticazione, inserimento di recensioni, form operativi, caricamento di documenti,
modifica/approvazione reale, database, backend, API esterne, connessioni a sistemi IA o LLM, invio di email,
persistenza, raccomandazioni automatiche, classifiche o confronti tra sistemi, esecuzione reale di
benchmark o red teaming, deployment automatico.

## 10. Modificare i dati e aggiungere viste

- **Dati**: modificare le strutture in `synthetic_data.py` e rieseguire `python -m unittest -v`. Alcuni test
  fissano intenzionalmente la matrice di riferimento e i valori attesi: se si cambia deliberatamente il
  dataset, aggiornare anche i test corrispondenti. `validate_dataset` segnala campi mancanti, valori non
  ammessi, timeline incoerenti.
- **Vocabolari** (stati, evidenze, livelli, giudizi): costanti all'inizio di `logic.py`.
- **Nuova vista**: scrivere una funzione `render_<nome>()` in `app.py` che usi solo funzioni di `logic.py`,
  aggiungerla a `build_pages()` e al gruppo desiderato in `main()`.

## 11. Limiti tecnici e metodologici

- Dodici casi sintetici scritti a mano: nessuna conclusione statistica è generalizzabile.
- Un solo caso d'uso e un solo dossier; due esperienze pubblicate per sistema.
- Le viste per ruolo non sono un controllo di sicurezza.
- Il Trust Score è una bozza metodologica su dati sintetici: pesi, soglia minima e dimensioni vanno validati
  con partner scientifici. L'intervallo combinato è indicativo e sottostima l'incertezza (le verifiche di una
  stessa esecuzione non sono indipendenti).
- Il quadro normativo riprende la nota progettuale ENIA: è un quadro di indirizzo, non un parere legale.
- Interfaccia ottimizzata per schermo desktop; nessuna verifica formale di accessibilità (gli stati sono
  comunque accompagnati da etichette testuali e simboli, non solo dal colore).
- Il diagramma del processo usa `st.graphviz_chart`, renderizzato dal frontend di Streamlit senza dipendenze
  aggiuntive.

## 12. Possibili evoluzioni (da discutere)

- Raffinare il questionario A–F e i vocabolari controllati con il gruppo di progetto.
- Definire le regole editoriali reali (chi approva, con quali criteri, con quali tempi).
- Aggiungere ulteriori casi d'uso e dossier di riferimento.
- Valutare test di usabilità della scheda e del catalogo con utenti rappresentativi.
