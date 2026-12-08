# AI-TRUST – Proof of Concept v1.4

> **AI-TRUST – PoC dimostrativa | Dati interamente sintetici | Non destinata a valutazioni reali dei sistemi IA**
>
> Questa applicazione è un prototipo dimostrativo. **Non è idonea alla raccolta di dati reali né al rilascio pubblico.**

## 1. Obiettivo della PoC

Fornire al gruppo di progetto (e, successivamente, a potenziali partner istituzionali e tecnologici) un oggetto
concreto, navigabile e interattivo su cui discutere l'architettura informativa e le regole metodologiche di
AI-TRUST. La PoC non è la piattaforma definitiva né un MVP: le interazioni sono di consultazione, esplorazione
di grafici interattivi, filtraggio e un **inserimento simulato** di recensioni che non salva nulla.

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

La versione 1.1 recepisce la nota progettuale ENIA (dicembre 2026): Trust Score in
bozza, benchmark e red teaming, separazione tra recensioni e risultati sperimentali, conflitti di interesse,
trasparenza sulla verifica delle recensioni (Codice del consumo), informazioni dichiarate dal fornitore e quadro
normativo.

La versione 1.4 allinea la raccolta e i dati alla **«AI-TRUST – Scheda di recensione (CL)»** (sezione 5 bis).

La versione 1.3 rende la PoC più divulgativa e interattiva:

- **grafici interattivi** (Altair) al posto delle tabelle, con tooltip e legende cliccabili;
- spiegazione in tre passi di come funzionano le **verifiche** (caso di prova, tre domande, controllo della
  redazione) e linguaggio semplice (es. «Solo racconto», «Con allegati», «Test sul caso di prova»);
- nuova vista **Lascia una recensione**: modulo guidato, controlli automatici (campi obbligatori,
  data, conflitti di interesse, dati personali) e passaggio della recensione nella coda della redazione;
- un **quiz** in Home («ti fideresti?») che mostra la differenza tra opinione e verifica;
- grafico **«La fiducia corrisponde alla realtà?»** nell'Osservatorio;
- dataset ampliato a **6 sistemi e 48 recensioni**; le recensioni R01–R12 restano il nucleo di riferimento.

## 3. Architettura del codice

```text
ai-trust-poc/
├── app.py               # Streamlit: navigazione, grafici interattivi, rendering delle 7 viste
├── synthetic_data.py    # Dati sintetici deterministici (6 sistemi, dossier, 48 recensioni, 11 prove)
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
`summarize_experiments`, `compute_trust_score`, `perception_evidence_points`, `reviews_per_month`,
`validate_submission`, `build_submission`.

## 4. Le sette viste

| Area | Vista | Contenuto |
|---|---|---|
| Per tutti | **Inizia qui** | Che cos'è AI-TRUST in tre concetti (opinioni, verifiche, prove di laboratorio), quiz «ti fideresti?», 4 indicatori, punti di partenza. |
| | **Esplora i sistemi** | Scelta del sistema (ordine alfabetico) e cinque schede: in breve, cosa dicono gli utenti (grafici delle stelle e dei giudizi), cosa ha verificato la redazione (spiegazione in tre passi e grafico degli esiti), recensioni pubblicate filtrabili per settore, scheda del sistema con informazioni dichiarate dal fornitore. |
| | **Lascia una recensione** | La «Scheda di recensione (CL)», sezioni A–F, più un breve blocco su trasparenza e allegati (simulata, nessun salvataggio); controlli automatici sulle domande obbligatorie; la recensione entra nella coda della redazione con stato «Inviata» e criteri «non controllabili». |
| | **Prove di laboratorio** | Benchmark e red teaming spiegati in breve; grafico dei risultati con intervallo di incertezza; Trust Score in bozza o motivi per cui non è calcolabile; esiti prova per prova; metodo. |
| | **Come funziona** | Idee chiave e diagramma del processo, caso di prova con le tre domande, glossario, regole di verifica, quadro normativo e limiti. |
| Area redazione (simulata) | **Recensioni ricevute** | Grafici per stato e per mese; tabella filtrabile in cui si **clicca una riga** per aprire scheda e percorso di validazione (fasi, linea del tempo interattiva, controlli, decisione). Include le recensioni inserite nella sessione. |
| | **Osservatorio** | Indicatori filtrabili; grafico a bolle «percezione vs verifica» con la «zona sorpresa»; verifiche, opinioni, tipi di evidenza e familiarità con l'IA. |

La separazione tra area pubblica e redazione è **dimostrativa**: non esiste autenticazione né controllo degli
accessi.

## 5. Installazione e avvio

Requisiti: Python 3.10+, Streamlit 1.54 o successivo e Altair 5.4+ (verificato con Python 3.12.8,
Streamlit 1.54.0 e Altair 6.0).

```bash
cd ai-trust-poc
pip install -r requirements.txt
streamlit run app.py
```

L'applicazione si apre su `http://localhost:8501`. Dopo l'installazione delle dipendenze funziona senza
connessione Internet: non effettua chiamate a servizi esterni e non scrive dati su disco.
Avviare il comando dalla cartella `ai-trust-poc` perché Streamlit carichi il tema in `.streamlit/config.toml`.

## 5 bis. Scheda di recensione (CL) e modello dei dati

Il modulo e i record seguono la scheda allegata al progetto. Corrispondenza domande → campi:

| Scheda | Campo | Valori |
|---|---|---|
| A1 Nome, A2 Versione, A4 Fornitore | `system_id`, `system_version` (anagrafica) | ripresi dal catalogo |
| A3 Tipologia * | `system_type` (anagrafica) | Modello generativo · Applicazione verticale · Servizio integrato |
| B1 Ambito di utilizzo * | `usage_domain`, `usage_domain_other` | Pubblica Amministrazione · Ricerca · Didattica · Giornalismo · Sanità · Legale · Altro (con descrizione) |
| B2 Funzione principale * (multipla) | `main_functions` | Generazione testi · Sintesi · Analisi · Supporto decisionale · Altro |
| B3 Frequenza d'uso * | `frequency_of_use` | Occasionale · Regolare · Intensiva |
| C1 Tipologia di utente * | `user_type` | Principiante · Intermedio · Esperto |
| C2 Familiarità con l'IA * | `ai_familiarity` | Bassa · Media · Alta |
| C3 Settore professionale | `sector` | testo libero |
| D1–D6 Valutazioni 1–5 + nota breve | `perceived_reliability`, `perceived_completeness`, `clarity`, `errors_hallucinations`, `perceived_usefulness`, `human_review_need`, `rating_notes` | 1 = molto insufficiente · 5 = eccellente |
| E1 Aspetto positivo o critico | `comment` | testo libero |
| E2 Riutilizzeresti il sistema? | `reuse_intent` | testo libero |
| F1 Giudizio complessivo * | `final_judgment` | Adatto allo scopo · Utilizzabile con cautela · Non adatto in questo contesto |
| F2 Avvertenze per altri utenti | `user_warnings` | testo libero |

Scelte interpretative da confermare con il gruppo di progetto:

- **D4 e D6** seguono la scala della scheda (5 = eccellente): per D4 significa «nessun errore evidente», per D6
  «revisione umana minima». Il modulo lo indica nell'aiuto della domanda.
- Le domande con * sono obbligatorie come nella scheda; per la sezione D è richiesta almeno una valutazione.
- In coda al modulo restano tre domande **aggiunte dalla PoC** e indicate come tali: allegato dell'output
  (necessario per la verifica dei criteri C1–C3), conflitti di interesse (nota progettuale ENIA) e conferma
  dell'assenza di dati personali.
- La data di osservazione non è chiesta: coincide con la data di invio.

Rispetto alla v1.3 i dati sono stati convertiti in modo deterministico: frequenza (prima esperienza/occasionale
→ Occasionale, settimanale → Regolare, quotidiana → Intensiva), competenza di dominio → tipologia di utente
(bassa/media/alta → principiante/intermedio/esperto), giudizio finale (positivo → Adatto allo scopo; positivo
con riserve e neutro → Utilizzabile con cautela; critico → Non adatto in questo contesto), punti di forza e di
debolezza → commento E1. Sono stati aggiunti ambito B1, funzioni B2, valutazioni D4 e D6, note brevi e risposta
E2; sono stati eliminati modalità di accesso e tempo di utilizzo, che la scheda non prevede. Le tipologie dei
sistemi sono state ricondotte alle tre categorie A3.

## 6. Esecuzione dei test

```bash
python -m unittest -v
python -m compileall app.py synthetic_data.py logic.py test_logic.py
```

I 79 test coprono: validità del dataset, unicità degli identificativi, integrità dei riferimenti, distribuzioni
di profili e stati, corrispondenza con la matrice di riferimento, filtri singoli/combinati/vuoti, esclusione
delle recensioni non pubblicate, indicatori, conteggio delle verifiche, gestione dei criteri NV, valori
mancanti, sottoinsiemi vuoti, stati del workflow, assenza di note interne nelle sintesi pubbliche, conflitti di
interesse, prove sperimentali, intervalli di Wilson, valori del Trust Score, dataset ampliato, dati per i
grafici, vocabolari della scheda e inserimento simulato (domande obbligatorie, «Altro» senza descrizione,
conflitti, dati personali anche nelle note brevi).

Valori di riferimento del **nucleo R01–R12** (matrice del brief, invariati):

| Indicatore | Valore |
|---|---|
| Sistemi del nucleo | 3 |
| Recensioni | 12 |
| Approvate (incluse le pubblicate) | 8 |
| Pubblicate | 6 (2 per sistema) |
| Pubblicate con almeno un criterio verificato | 4 |
| Controlli sui criteri nelle pubblicate | 11 (8 soddisfatti, 3 con errore) |

Valori di riferimento del **dataset completo**:

| Indicatore | Valore |
|---|---|
| Sistemi / recensioni | 6 / 48 (8 per sistema) |
| Approvate (incluse le pubblicate) / pubblicate | 35 / 30 (5 per sistema) |
| Pubblicate con almeno un criterio verificato | 22 |
| Controlli sui criteri nelle pubblicate | 60 (41 corretti, 19 con errore) |
| Trust Score sperimentale (bozza) | LexiAI 72 (53–86), BandoAssist 84 (65–94), ScriviPA 74 (55–87), FondiFacile 70; DocuMind e TabulaAI non calcolabili |

## 7. Dataset sintetico

Tutto in `synthetic_data.py`, deterministico (nessuna generazione casuale). Le recensioni R01–R12 sono scritte
a mano; R13–R48 sono descritte da una riga compatta e completate con testi standard per criterio e per sistema.

- **Sistemi** (fittizi): LexiAI Demo 1.2, BandoAssist Demo 2.0, DocuMind Demo 1.5 (nucleo) e, dalla v1.3,
  ScriviPA Demo 3.1, FondiFacile Demo 0.9, TabulaAI Demo 2.3, con fornitori fittizi.
- **Caso d'uso** UC-01: verifica dell'ammissibilità di un progetto rispetto a un bando simulato.
- **Dossier**: D1 Bando, D2 Rettifica, D3 FAQ, D4 Profilo del progetto, tutti marcati come fittizi.
- **Soluzione di riferimento**: criteri C1 Scadenza, C2 Partenariato, C3 Documentazione e tabella attesa.
- **Nucleo di 12 recensioni** (R01–R12), 4 per sistema, 4 per livello di familiarità con l'IA; la competenza di
  dominio è rilevata separatamente. Distribuzione: 6 Pubblicate, 2 Approvate, 2 Inviate, 1 In revisione,
  1 Integrazione richiesta. Esiti dei criteri come da matrice di progetto (OK / ER / NV).
- **36 recensioni aggiuntive** (R13–R48): 4 per ciascun sistema del nucleo e 8 per ciascun nuovo sistema,
  con stati, evidenze, settori (anche «Libera professione») e conflitti di interesse variati.
- Casi intenzionali di **percezione positiva con errore verificato**: R01, R06, R09 nel nucleo; in totale 10.
- Valori mancanti espliciti (`None`) in alcune valutazioni e nella gravità.
- **Conflitti di interesse** dichiarati: R05 (rapporto commerciale con il fornitore, pubblicata con
  indicazione) e R11 (incentivo per la recensione, ancora da esaminare).
- **Informazioni del fornitore** per ogni sistema, marcate come dichiarate e non verificate.
- **Prove sperimentali**: protocolli P-BM-01 (benchmark, criteri C1–C3) e P-RT-01 (red teaming, casi RT1–RT2);
  undici prove EXP-01…EXP-11, 10 esecuzioni per item. La prova di red teaming su DocuMind è «In corso» e
  TabulaAI non ha ancora una prova di red teaming: per questi due sistemi il Trust Score non è calcolabile.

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
- **Inserimento simulato**: `build_submission` crea sempre un record «Inviata» con criteri «NV» (l'esito dei
  criteri spetta alla redazione), dopo i controlli di `validate_submission`. Il record vive solo in
  `st.session_state` e non entra mai nel catalogo pubblico.
- **Trust Score (bozza)**: `compute_trust_score` riceve solo prove sperimentali di un sistema, mai recensioni.
  Usa le prove «Conclusa»; per dimensione calcola la quota di verifiche superate con intervallo di Wilson al
  95%; combina accuratezza (60%) e robustezza (40%); non è calcolato sotto 20 verifiche per dimensione;
  è mostrato per un sistema alla volta, senza confronti tra sistemi. Non è una certificazione né una
  valutazione di conformità.

## 9. Funzionalità volutamente escluse

Registrazione e autenticazione, inserimento **reale** di recensioni (il modulo è solo simulato), caricamento
di documenti, modifica/approvazione reale, database, backend, API esterne, connessioni a sistemi IA o LLM,
invio di email, persistenza, raccomandazioni automatiche, classifiche o confronti tra sistemi, esecuzione reale di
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

- 48 casi sintetici: nessuna conclusione statistica è generalizzabile.
- Un solo caso d'uso e un solo dossier; cinque esperienze pubblicate per sistema.
- Le recensioni inserite con il modulo si perdono alla chiusura della scheda del browser.
- Le viste per ruolo non sono un controllo di sicurezza.
- Il Trust Score è una bozza metodologica su dati sintetici: pesi, soglia minima e dimensioni vanno validati
  con partner scientifici. L'intervallo combinato è indicativo e sottostima l'incertezza (le verifiche di una
  stessa esecuzione non sono indipendenti).
- Il quadro normativo riprende la nota progettuale ENIA: è un quadro di indirizzo, non un parere legale.
- Interfaccia ottimizzata per schermo desktop; nessuna verifica formale di accessibilità (gli stati sono
  comunque accompagnati da etichette testuali e simboli, non solo dal colore).
- Il diagramma del processo usa `st.graphviz_chart`; i grafici usano Altair, già incluso tra le dipendenze di
  Streamlit.

## 12. Possibili evoluzioni (da discutere)

- Confermare con il gruppo di progetto l'interpretazione di D4 e D6 e le domande aggiuntive della PoC.
- Definire le regole editoriali reali (chi approva, con quali criteri, con quali tempi).
- Aggiungere ulteriori casi d'uso e dossier di riferimento.
- Valutare test di usabilità della scheda e del catalogo con utenti rappresentativi.
