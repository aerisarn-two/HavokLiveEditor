# Havok Live Editor · Modificare le creature e provarle in gioco

[English](manual.md) · [Elenco dei progetti](creature-table.md) · [Galleria degli attori](../screenshots/2026-12-24-actor-controls/README.md)

## Installazione normale con SKSE

Usa Skyrim SE **1.7.104.0** (Steam, Windows x64), SKSE 2.3.1, Address Library
v13 e il runtime Visual C++ x64. Scarica **HavokLiveEditor-win64.zip** da
[GitHub Releases](https://github.com/aerisarn-two/HavokLiveEditor/releases) e installalo come
mod oppure estrailo sotto `Data`. Verifica che `HavokLiveEditor.dll` e
`versionlib-1-7-104-0.bin` siano in `Data/SKSE/Plugins`. [Guida illustrata](../README.md).

Avvia il gioco con `skse64_loader.exe`, carica una partita e premi **F10**
vicino all’attore. Scegli la riga con **↑/↓**, premi **Invio** e aspetta
**Stock read**. **P** fissa un riferimento per il confronto. In MOVT scegli
la direzione con **←/→** e l’andatura con **G**. **PgSu/PgGiù** cambiano la
scala di 5 punti percentuali, di 0,1 con **Maiusc**. Con **F8** attiva
l’anteprima: a **Preview read** confronta **Actor** e **Returned**. Sono limiti,
mentre **World XY** misura lo spostamento effettivo. Premi di nuovo **F8** per
ritornare a **Stock read**. **Home** azzera la modifica, **Backspace** chiude
il pannello. Cambiando attore annulli l’anteprima.

Puoi fare una cattura per avvio. **Fine**, un nuovo caricamento, una nuova
partita o l’esaurimento degli 8.192 campioni condivisi chiudono la cattura
attiva e annullano l’anteprima. Per ripetere la prova riavvia Skyrim.

## Laboratorio

Le sezioni numerate richiedono il workspace Linux/Wine, il launcher di debug,
HKSK e Replay. Lo ZIP per SKSE offre l’elenco, le letture e l’anteprima
temporanea MOVT; i pannelli aggiuntivi e il salvataggio richiedono il laboratorio.

**Il progetto è ciò che modifichi. Gli attori servono a misurare il risultato.**
Per la prima prova usa due cavalli: A riceve la modifica, B è il controllo.
Prima del salvataggio confrontali sullo stesso movimento. Dopo un salvataggio
condiviso, riavvia e verifica che **entrambi** carichino la modifica.

## 1. Prima prova, senza scrivere nel gioco

Questi comandi sono per il workspace Linux già configurato con Skyrim SE
1.7.104.0, SKSE 2.3.1 Debug, CommonLib e Address Library v13.
Usa il desktop grafico e avvia una sessione alla volta. Il programma richiama
`./debug-skse.sh runtime` nel prefisso Wine dedicato. Se trova già un
`SkyrimCustom.ini` nella cartella Documenti del profilo, si ferma.
[Prerequisiti e ambiente](../research/README.md#gameplay-probes).

```bash
cd ~/Dev/skyrim
export DOTNET_ROOT="$HOME/.dotnet"
bash HavokLiveEditor/build.sh
python3 HavokLiveEditor/research/verify.py
python3 HavokLiveEditor/research/actors.py --graph-smoke horse --screenshot
```

Il test prepara due cavalli nella cella `QASmoke`, invia lo stesso attacco a
30 aggiornamenti video di distanza e termina da solo. Cerca due risultati
con ID attore e grafo diversi, stesso `template`, `clone` diversi, `binding: 1`
e transizioni **0 → 21 → 0**. Il controllo verifica anche la ricezione di
`HitFrame` e `returnToDefault`. Per ripetere l'analisi senza aprire Skyrim:

```bash
python3 HavokLiveEditor/research/actors.py --graph-smoke horse --offline
```

I risultati sono in `build/havok-live/graph-horse.{json,log,png}`. Conserva
una copia prima di ripetere lo stesso test. `--offline` legge l'ultima
cattura: per verificare un salvataggio serve un **nuovo processo**.

## 2. Scegliere l'attore e leggere il grafo

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --inspect-graph
```

1. In **Actors** seleziona una riga con il mouse o **↑/↓**, poi **Invio**.
   Annota l'ID dell'attore e il numero `G` del grafo. **Backspace** chiude
   il pannello, **Fine** termina la prova. La sessione termina anche da sola.
2. Scegli **Event → HitFrame → Arm trace** e premi **Replay Attack2**.
   In **States** cerca `RootBehavior` 21, `Attack1Behavior` 1 e la clip
   `Attack2`. In **Signals** verifica il cambio di stato: il solo invio
   dell'evento non dimostra che l'attore abbia attaccato.
3. Usa **<** e **>** per confrontare i campioni prima e dopo l'evento.
   **Variables** evidenzia le variazioni, **Source** mostra il file e i
   collegamenti. **Go live** torna al presente. Ripeti sul secondo attore.
4. **Hold trace** ferma la visualizzazione. Per avanzare davvero di un passo,
   sul primo cavallo con dati originali premi **Hold graph after HitFrame**
   prima di **Replay Attack2**, quindi **Step graph** e **Resume**.
   Il mondo continua a muoversi; il blocco scade dopo 120 aggiornamenti video.

`T` identifica un modello condivisibile, `C` la copia attiva. Dopo una
disattivazione scegli la nuova riga. Gli identificativi valgono solo nella
sessione corrente. [Esempio a schermo](../screenshots/2026-12-24-graph-horse.png) ·
[Guida al debugger](graph-debugger.md).

### Provare una transizione privata sul primo cavallo

Usa il comando precedente con i dati originali, senza modifiche HKX o
AnimationData. Se la traccia è ferma, premi **Go live**. Attendi che `RootBehavior` sia
nello stato 0. Sul primo cavallo premi **Preview Attack2 -> Attack1 once**.
Il pulsante invia già l'attacco. Cerca `attackStart_Attack2 #129` insieme
a **Private Attack1**, stato annidato 0 e `Attack1` con binding 0.
Attendi il ritorno allo stato 0 e premi **Replay Attack2**: devi rivedere
lo stato annidato 1 e il binding 1. Ripeti il normale attacco su B.

La prova usa due transizioni già presenti e dura un solo attacco. Non
salva il grafo. **Cancel private preview** annulla una richiesta in attesa,
senza interrompere un attacco iniziato. **Source** continua a mostrare
il file originale. [Esempio in gioco](../screenshots/2026-12-24-graph-private.png).

### Aprire il progetto di una mod

Parti dall’HKX di progetto. Questo esempio legge i file sciolti della mod
sopra l’archivio originale delle animazioni. Per aggiungere altri archivi,
ripeti `--bsa /percorso/Mod.bsa` nell’ordine di caricamento.

```bash
python3 HavokLiveEditor/research/graph_trace.py --data /percorso/Data \
  --project-hkx "meshes/actors/MyCreature/MyProject.hkx" > /tmp/opencode/my-project.json
```

Controlla `character`, `rig`, `entry`, `origins`, `references` e `slots`.
Per ogni clip confronta **Source → Character slots** con il binding attivo.
`none` indica che il personaggio non elenca quel percorso; `missing HKX`
indica che il file non è stato trovato. Sono due problemi distinti.
Questa lettura non richiede NPC o cache. Per una prova dal vivo con HKX
sciolti installati e AnimationData nel file unificato, indica la base NPC:

```bash
python3 HavokLiveEditor/research/actors.py --inspect-graph --project MyProject \
  --actor-base 001234:MyMod.esp --graph-plugin MyMod.esp
```

Usa l’ID locale e il plugin che definisce l’NPC. Ripeti `--graph-plugin`
per i plugin aggiuntivi **già attivi** nell’ordine di caricamento. Scegli
un NPC con razza propria, senza template. Il launcher verifica il progetto
della razza e crea due esemplari in QASmoke. La sostituzione del grafo e
l’avanzamento a passi restano prove separate sul cavallo originale.

## 3. Scegliere cosa modificare

| Problema | Pannello | Prova decisiva |
|---|---|---|
| I piedi slittano a velocità costante | Graph / SpeedData | Confronta il ritmo della clip a parità di velocità nel mondo. |
| Vuoi cambiare il limite di camminata o corsa | MOVT | Verifica **Returned** dopo una nuova lettura. Solo anteprima. |
| L'attacco sposta troppo l'animale | AnimationData | Confronta **Predicted**, **World** e **Gap**. |
| Il colpo arriva troppo presto | Event time | Confronta la sorgente HKX con **Last received** dopo il riavvio. |
| L'IA stima male la portata in movimento | AnimationSetData | Attendi **AI confirmed**. |
| Vuoi cambiare la posa o la durata di una clip | HKX | Verifica la revisione e lo stato **Preview**. |

### Regolare la locomozione

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-speeddata
```

1. Seleziona B e premi **P** per tenerlo come confronto. Poi apri A.
   **Insert** alterna Graph e MOVT. Per esercitarti senza poter salvare,
   ometti `--edit-speeddata`: la curva di riferimento sarà quella dell'archivio.
2. In Graph segui le letture finché riconosci andatura, stato e direzione.
   Scegli un punto del segmento attivo con **←/→**. L'asse orizzontale è
   la velocità richiesta **Y**; trascinando in verticale modifichi **X**,
   l'ingresso della miscela di animazioni. Prova **PgDn** una volta (−0,5),
   oppure **Shift** per la regolazione fine. **Esc** annulla il trascinamento.
3. Alterna con **F8**. Attendi **HIT**, confronta **Sample → Effective**
   e cerca **MATCH**. Osserva più passi a direzione e velocità **World XY**
   simili. **Pending** significa che il segmento non è ancora stato usato.
   Se manca il campionatore, la velocità di riferimento serve solo al confronto.
4. **Undo/Redo** rivedono la modifica. **Home** o **Follow** scarta la bozza.
   Per conservarla premi **Save to SpeedData**, attendi **Saved #N – shared**
   e copia il percorso del registro di ripristino. Le letture corrispondenti
   di entrambi gli attori usano subito il valore salvato.

In MOVT scegli direzione con **←/→**, camminata/corsa con **G** e scala
con **PgUp/PgDn**. Confronta **Actor** e **Returned**. Un movimento guidato
dall'animazione può ignorare questi limiti. Cambiare attore annulla l'anteprima.
[Curva del cavallo](../screenshots/2026-12-24-horse-curve.png) · [Dettagli](locomotion-inspector.md).

### Accorciare l'affondo di un orso

```bash
python3 HavokLiveEditor/research/actors.py --project BearProject --edit-animationdata
```

Su A scegli `AttackLeft1`, imposta **Travel scale** a `0.75`, attiva
**Preview actor** e premi **Replay attack**. Verifica che ci sia una nuova
lettura in **Last travel**. Ripeti senza anteprima, poi su B con
`AttackLeft1[Mirrored]`. Le due clip condividono il blocco di movimento 4:
l'anteprima riguarda una clip su un attore, **Save to AnimationData** interessa entrambe.
La distanza **World** può differire dalla previsione per rotazioni, miscele
e collisioni. Cambiare **Motion duration** ridistribuisce i tempi delle chiavi
di movimento; la clip e gli eventi conservano i propri tempi.
[Traiettoria](../screenshots/2026-12-24-travel-bear.png).

### Spostare HitFrame

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-animationdata
```

1. Seleziona `Attack2` e premi **Replay attack**. Annota il tempo locale in
   **Last received**. **Use live** seleziona una volta la clip campionata.
2. Scegli **Event time → HitFrame**. Controlla l'occorrenza, il file e tutti
   gli utilizzatori. Nell'originale `HitFrame` è un'annotazione di
   `animations/attack2.hkx` a circa `0.567` s; `returnToDefault` proviene da
   `behaviors/horsebehavior.hkx`, 8 ms prima della fine. **Clone** può
   includere anche le annotazioni. Lo stesso nome su più righe non implica
   più colpi.
3. Trascina il marcatore o inserisci un tempo assoluto, per esempio `0.9` s.
   Scegli **una** modalità:

   | Pulsante | Effetto |
   |---|---|
   | **Save synchronized** (predefinito) | Aggiorna la sorgente HKX e le voci compatibili della cache. |
   | **Save HKX only** | Cambia il tempo nella sorgente; la cache può restare diversa. |
   | **Save cache time only** | Cambia la sola occorrenza in cache. Il cavallo continua a ricevere il colpo al tempo HKX. |

4. Esci, riapri con lo stesso comando e ripeti l'attacco su A e B. Dopo
   il salvataggio sincronizzato cerca una ricezione intorno a `0.9` s, con
   lo scarto di campionamento. È il tempo osservato sull'attore, non una
   misura del danno. Se la sorgente è ambigua o condivisa tra progetti,
   l'editor blocca la scrittura HKX. **Undo** riporta la bozza alla cache.
   [Sorgenti e limiti](animation-data.md).

### Provare un attacco scelto dall'IA

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --inspect-sets --combat
python3 HavokLiveEditor/research/actors.py --project HorseProject --edit-sets
```

Termina la prima sessione prima della seconda. In combattimento B è un
cervo bersaglio. L'IA decide quando attaccare. In **Follow race owner**
scegli un attacco da mischia con coppia di mani osservata e `HitFrame`
positivo. Alterna **Preview attacker speed** e **Preview hit translation**.
Attendi una nuova valutazione e **AI confirmed**; **Undo preview** richiede
il ritorno al comportamento originale. **Save shared SetData** salva la
scelta per tutti gli utenti della mappatura al prossimo avvio.
[Interpretare la previsione](animation-sets.md).

### Provare una clip HKX modificata esternamente

```bash
python3 HavokLiveEditor/research/actors.py --project HorseProject --reload-hkx Attack2 --export build/havok-live/prova.hkx
python3 HavokLiveEditor/research/actors.py --project HorseProject --reload-hkx Attack2 --watch build/havok-live/prova.hkx
```

Usa un percorso nuovo fuori da `Data`. Modifica la copia esportata con un
editor HKX SE, mantenendo scheletro, ordine delle tracce e binding. Salvala
sullo stesso percorso. Premi **Replay attack**. **Waiting** indica che
l'attore non ha ancora usato la revisione; **Preview** conferma la lettura.
Una revisione non valida lascia attiva l'ultima accettata. Alterna
**Preview actor**; per spostare la prova seleziona B e premi **Preview on this actor**.
**Save shared HKX** scrive solo l'HKX. **Roll back saved HKX** ripristina
il file. [Compatibilità ed esempi](idle-reload.md).

## 4. Salvare e ripristinare

**Save** negli editor interattivi scrive direttamente in `Data/meshes`:
`speeddatasinglefile.txt`, `animationdatasinglefile.txt`,
`animationsetdatasinglefile.txt` o il percorso HKX indicato. Se manca il
file sciolto, il primo salvataggio parte dall'archivio originale e crea il
file al percorso corretto. Il BSA resta intatto. Il profilo di gioco deve
caricare i file sciolti. Il programma vede i file fisici e l'archivio
originale; non ricostruisce l'ordine virtuale di un mod manager.

Per AnimationData, SetData e HKX effettua un salvataggio per sessione.
Per annullare una scrittura, esci dal gioco e sostituisci `JOURNAL` con il
percorso stampato nel terminale. Esegui **solo** la riga pertinente:

```bash
python3 HavokLiveEditor/research/speed_write.py --rollback "JOURNAL"
python3 HavokLiveEditor/research/animation_write.py --rollback "JOURNAL"
python3 HavokLiveEditor/research/set_inspector.py --rollback "JOURNAL"
```

La seconda riga vale anche per HKX ed eventi (`event.json`). Annulla in
ordine inverso. Se era la prima estrazione viene rimossa la copia sciolta;
altrimenti torna la versione precedente. Se il file è cambiato dopo il
salvataggio, confrontalo con il backup prima di procedere. Riapri e ripeti
la prova iniziale per confermare il ripristino.

## 5. Prove ripetibili

Esegui `python3 HavokLiveEditor/research/actors.py` seguito da **una** delle
opzioni seguenti. Queste prove usano dati temporanei: servono a verificare
lo strumento. Per controllare una tua modifica riapri l'editor corrispondente.

| Opzione | Che cosa verifica |
|---|---|
| `--curve-smoke` | Modifica, salvataggio e riapertura di una curva. |
| `--travel-smoke` | Affondo e movimento speculare dei due orsi. |
| `--event-smoke` | Annotazione e trigger, cache e riavvio. |
| `--set-edit-smoke` | Previsione IA, annullamento, salvataggio e riavvio. |
| `--reload-smoke pose` | Sostituzione della posa e caricamento a freddo. |
| `--graph-smoke bear` | Condizioni e passaggio tra behavior diversi. |
| `--graph-smoke private` | A usa `Attack1` una volta, poi ripiega su `Attack2` per una destinazione non valida. B usa `Attack2` entrambe le volte. |
| `--graph-smoke lifetime` | Scaricamento e ricreazione del grafo di A mentre B continua. |
| `--graph-smoke transition` | Nuovo evento `HLE_Attack2` caricato all'avvio da un HKX di prova. |
| `--graph-smoke replace` | Il gestore ricreato riusa il modello originale con B ancora attivo. |
| `--graph-smoke stage` | Carica e scarta una copia modificata prima di attivarla. A e B completano due `Attack2` ciascuno sui grafi originali. |
| `--graph-smoke swap --screenshot` | Sostituisce il grafo di A a riposo e poi ripristina quello originale. Solo durante la prova centrale `IdleChairSitting` avvia `Attack2` su A. B conserva lo stesso grafo. |
| `--graph-smoke sync` | Ripete la sostituzione con `blendFast`. Verifica letture delle variabili, canali dell’attore, cache, ID degli eventi e tempi di ricezione prima, durante e dopo la modifica. |
| `--graph-smoke course` | Dopo il cambio a riposo B parte 90 fotogrammi dopo A. Confronta canali, ritardo del selettore, SpeedData, blend successivo e spostamento reale prima del ripristino di A. |

Per verificare la sostituzione, apri la [cattura di esempio](../screenshots/2026-12-24-graph-swap.png).
Il progetto resta `HorseProject`, ma nel pannello **Graph** il percorso
termina in `hle01behavior.hkx`. Cerca `IdleChairSitting #132`, passaggio
`0 > 21` e `Attack2` con binding 1. È un evento di prova del cavallo,
non modifica i record IDLE. Ripeti il controllo sui dati registrati con
`python3 HavokLiveEditor/research/actors.py --graph-smoke swap --offline`:
attendi sei attacchi verificati e tre generazioni distinte per A.

Dopo la prova dal vivo, riesegui `--graph-smoke sync --offline`. La prima
richiesta usa di proposito il tipo sbagliato: **INT32 rejected** è l’esito
previsto. La transizione in ingresso deve durare **0,10 → 0,20 → 0,10 s**
su A e sempre **0,10 s** su B. `HitFrame` deve ancora arrivare a 0,566667 s
sull’orologio della clip. La prova verifica i collegamenti col motore a
riposo, senza avviare un’animazione di coppia. Usa `IdleChairSitting` solo
come ingresso di questa prova: in uscita è associato alla gestione della seduta.

Per l’[inventario dei simboli delle creature](graph-debugger.md#engine-links),
esegui `python3 HavokLiveEditor/research/graph_trace.py` e poi
`python3 HavokLiveEditor/research/graph_sync.py`. Prima di associare nomi
tra file diversi controlla **caseCollisions** e **variableTypeVariants**
in `build/havok-live/graph-symbols.json`.

Per confrontare i risultati annota **progetto, clip, attori A/B, stato
iniziale, valore originale, modifica, misura su A, misura su B, misura dopo
il ripristino**. Se manca una lettura, ripeti da uno stato compatibile:
un comando inviato senza effetto osservabile non è una prova riuscita.
