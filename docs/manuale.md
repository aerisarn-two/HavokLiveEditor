# Havok Live Editor

**Guida alla modifica delle creature · 0.2.0**\
Skyrim Special Edition 1.7.104.0 · Steam · Windows x64

Se un cavallo scivola, il problema può essere il ritmo dell’animazione oppure la velocità con cui avanza. Misura entrambi, cambia un valore alla volta e confronta la stessa andatura. Salva solo quando vuoi estendere la modifica a tutte le creature che usano quel file.

![Strumenti per il cavallo selezionato](../screenshots/creature-guide/picker.png)

| Obiettivo | Strumento |
|---|---|
| Provare un limite diverso per la camminata o la corsa | F10 · MOVT |
| Correggere lo scivolamento a una certa velocità | SpeedData |
| Accorciare un affondo | AnimationData → Travel scale |
| Anticipare o ritardare il colpo | AnimationData → Event time |
| Sincronizzare un effetto sonoro con il movimento | AnimationData → Event time (sezione 5A) |
| Cambiare la stima della portata da parte dell’IA | Attack sets |
| Sostituire l’animazione durante il gioco | Live HKX |

> **Anteprima e salvataggio.** L’anteprima riguarda l’attore o il grafo selezionato. Il salvataggio modifica file condivisi. Caricare una partita precedente non ripristina i file.

## 1 · Installazione e avvio

Controlla **Proprietà → Dettagli** di `SkyrimSE.exe`. Serve la versione **1.7.104.0**. La 1.6.1170 e Skyrim VR non sono compatibili.

1. Installa [SKSE64 2.3.1](https://skse.silverlock.org/), [Visual C++ Redistributable x64](https://aka.ms/vs/17/release/vc_redist.x64.exe) e [Address Library v13](https://www.nexusmods.com/skyrimspecialedition/mods/32444) per la versione indicata.
2. Scarica **HavokLiveEditor-win64.zip** dalle [release](https://github.com/aerisarn-two/HavokLiveEditor/releases). L’archivio del codice sorgente non contiene la DLL.
3. Con **MO2**, installa l’archivio e attiva la mod nel profilo scelto. Con **Vortex**, installa, abilita ed esegui il deploy. Per l’installazione manuale estrai lo ZIP direttamente in `Data`.
4. Verifica che il gioco veda `HavokLiveEditor.dll` e `versionlib-1-7-104-0.bin` in `Data\SKSE\Plugins`.
5. Avvia **SKSE** dal gestore delle mod oppure esegui `skse64_loader.exe`. Carica una partita vicino alla creatura e chiudi i menu. L’editor funziona interamente dentro Skyrim.

### Scegli come iniziare

![Due cavalli con lo stesso progetto e identificativi diversi](../screenshots/creature-guide/actors.png)

- **F10** apre l’elenco degli attori per provare i limiti di movimento.
- Seleziona la creatura con **↑/↓**. **Invio** apre i limiti di movimento. **F6** apre **Creature tools** e rileva il progetto dall’attore. Scegli lo strumento con **←/→** e, per Live HKX, la clip con **PagSu/PagGiù**. Premi **Invio** o fai clic su **Start editing**.
- **F6** cambia strumento. **F10** torna all’elenco completo. **Fine** chiude l’editor. Puoi riaprirlo con **F10** senza uscire da Skyrim. Cambiare strumento o chiudere l’editor annulla anteprime e bozze non salvate.

L’editor elimina periodicamente le vecchie misure, mantenendo la bozza e l’anteprima. Se carichi una partita, l’editor si chiude. Premi **F10** per riaprirlo. Riavvia Skyrim per verificare le modifiche a file che il gioco ha già in memoria.

## 2 · Regolare la camminata di un cavallo

1. Premi **F10** vicino a un cavallo che cammina su terreno piano. Selezionalo con **↑/↓** e **Invio**, oppure fai clic sulla riga. Verifica l’identificativo e il progetto `HorseProject`.
2. Per un confronto, apri un altro cavallo, premi **P** per tenerlo come riferimento e torna al primo. Confronta la stessa direzione e andatura.
3. Scegli **Forward** con **←/→** e **Walk** con **G**. Premi **PagGiù** una volta per impostare il 95%. Premi **F8** e attendi **Preview read**.
4. Osserva **World XY** mentre il cavallo cammina. Premi ancora **F8** per tornare all’originale. **Home** azzera la modifica.

![Il limite di camminata in avanti passa da 125,1 a 93,7; la corsa resta a 450](../screenshots/creature-guide/horse.png)

Nell’esempio il limite è sceso al **74,9%**. **MOVT** indica il valore del tipo di movimento, **Actor** quello risolto per l’attore, **Scale %** la percentuale richiesta e **Returned** l’ultimo valore letto dal controllo del movimento. **Pending read** significa che il gioco non ha ancora richiesto il nuovo valore.

**PagSu/PagGiù** regola cinque punti percentuali; con **Maiusc** il passo è 0,1. Un valore nullo rimane nullo. Se la camminata superasse la corsa, restano i valori originali. Un cavallo fermo può ricevere un limite diverso senza muoversi. **World XY** misura lo spostamento orizzontale effettivo in unità al secondo.

MOVT è solo un’anteprima. Cambiare attore, chiudere il dettaglio con **Backspace** o terminare la sessione la annulla.

## 3 · Adattare l’andatura alla velocità

Seleziona un cavallo che avanza a velocità costante e apri **F6 → SpeedData**. Osserva se lo zoccolo rimane fermo durante l’appoggio.

![Curva del trotto, punto 12, velocità richiesta 277,07](../screenshots/creature-guide/speed.png)

1. **Follow** segue lo stato e la direzione correnti. La direzione `0` indica che il cavallo procede in avanti, anche se attraversa la stanza in diagonale. Per il trotto dell’esempio scegli stato `60`, direzione `0` e punto `12`.
2. Sull’asse orizzontale trovi **Y**, la velocità richiesta. In verticale trovi **X**, il valore che regola la combinazione delle animazioni. Seleziona un punto con **←/→** e regola X con **PagSu/PagGiù** di 0,5, oppure di 0,1 tenendo **Maiusc**.
3. Premi **F8** per il confronto o trascina il punto in verticale per un’anteprima immediata. **Undo** e **Redo** annullano e ripetono le modifiche alla bozza. **Home** la azzera. **Ins** alterna grafo e MOVT.
4. A parità di **Goal**, confronta **Sample** ed **Effective**. Nell’esempio si passa da 282,976 a 278,686. **MATCH** conferma che il grafo ha registrato il valore. Confronta il ritmo della clip a velocità **World XY** simile.

Se la creatura usa un altro tratto della curva, attendi l’andatura corretta. **No speed query** indica che in quell’aggiornamento il gioco non ha interrogato la curva.

**Save to SpeedData** salva un punto alla volta. Gli altri grafi interessati possono usare la modifica già dalla richiesta successiva. Salva prima di passare a un altro punto e verifica di nuovo dopo il riavvio.

## 4 · Accorciare un affondo

Seleziona un cavallo, apri **F6 → AnimationData** e scegli `Attack2`. **Use live** segue la clip attiva, che potrebbe essere un’animazione di riposo.

![Travel scale a 0,75 e anteprima attiva](../screenshots/creature-guide/motion.png)

1. Controlla **Key** e **users**: più clip possono condividere il movimento. La linea chiara indica l’originale, quella colorata la bozza.
2. Imposta **Travel scale** a **0,75** e attiva **Preview actor**. Usa **Replay attack** se disponibile, altrimenti attendi l’attacco. Il gioco può ignorare la richiesta.
3. Verifica attacco e fattore in **Last agent read**. Disattiva l’anteprima e ripeti dalla stessa posizione. **Undo** ripristina il valore.

![Attacco dell’orso: 74,73 unità previste e 73,01 osservate](../screenshots/creature-guide/travel.png)

**Last travel** confronta il percorso previsto con quello reale. L’anello indica la partenza. Nell’esempio lo scarto è 1,72 unità. Curve, collisioni e combinazioni di clip possono modificare la distanza effettiva.

**Save to AnimationData** salva il movimento condiviso. Nell’orso originale `AttackLeft1` e la variante speculare usano entrambe la chiave 4. Dopo il riavvio prova i due lati.

## 5 · Spostare HitFrame e modificare le chiavi

Seleziona un cavallo e scegli **F6 → AnimationData → Attack2 → Event time**. Scorri gli eventi con **< / >** fino a **HitFrame**. Il tempo è espresso in secondi dall’inizio della clip.

![HitFrame da 0,56667 s a 0,90 s con salvataggio sincronizzato](../screenshots/creature-guide/event.png)

L’esempio propone **0,90 s** invece di **0,56667 s**. Prima di salvare, ripeti l’attacco e annota **Last received**. Dopo la conferma riavvia e ripeti il confronto. Il gioco registra la ricezione durante un aggiornamento, quindi il valore può differire leggermente da quello impostato.

| Comando | Effetto |
|---|---|
| **Save synchronized** | Sposta sia l’evento HKX sia il tempo in cache. È la scelta predefinita. |
| **Save HKX only** | Cambia solo l’annotazione nell’animazione o il trigger nel behavior. |
| **Save cache time only** | Cambia solo la voce in cache. La clip continua a inviare l’evento al tempo originale. |

Inserisci un tempo assoluto anche per i trigger relativi alla fine. Rispetta gli eventi adiacenti. Se la sorgente manca, è condivisa o è ambigua, l’editor blocca la modifica dell’HKX.

**Cached playback** cambia il ritmo in cache. **Motion duration** ridistribuisce i tempi delle chiavi di movimento. **Translation X/Y/Z** modifica una coordinata; **Rotation yaw delta** aggiunge una rotazione in gradi. Seleziona la chiave con **< / >**. In questo pannello solo **Travel scale** offre l’anteprima del movimento.

## 5A · Sincronizzare gli effetti sonori con l’animazione

Scegli il momento che vuoi far sentire: lo zoccolo che tocca terra, il sibilo di un fendente o l’inizio di un verso. Allinea al gesto **l’attacco udibile** del suono. Il file audio può iniziare con un silenzio o con un crescendo.

![Primi 0,6 secondi dell’attacco del cavallo: SoundPlay a 0, weaponSwing a 0,333, preHitFrame a 0,400 e HitFrame a 0,567 secondi](../screenshots/creature-guide/sfx-timing.png)

### Individuare il suono in Skyrim

1. Seleziona un cavallo con **F10**, poi scegli **F6 → AnimationData → Attack2 → Event time**. Usa **< / >** per selezionare **SoundPlay**. Premi **Replay attack**.
2. Cerca `SoundPlay.NPCHorseAttack` in **HKX track**. La parte dopo il punto identifica il suono. **Clone** mostra il trigger che il gioco ha creato per quell’annotazione. Le due righe non indicano una doppia riproduzione.
3. Controlla **Last received**. Entrambi i cavalli della prova hanno ricevuto l’evento impostato a **0,000 s** a **0,0167 s**, un aggiornamento dopo. Il valore indica la ricezione dell’evento, non l’inizio udibile del suono.

Sposta **SoundPlay** per sincronizzare il verso. Lascia **HitFrame** a **0,567 s** per mantenere invariato il momento del colpo.

Se la clip contiene più eventi **SoundPlay**, confronta il tempo **Cached** con l’orario e il nome del suono in **HKX track**. **Last received** mostra l’ultimo evento ricevuto con quel nome, anche se hai selezionato un’occorrenza precedente.

### Misurare lo scarto

Registra più volte a velocità **1×** con audio e video sincronizzati. Mantieni costante la distanza della telecamera. Nell’editor audio segna il fotogramma del gesto e il primo attacco distinguibile nella forma d’onda. Dividi lo scarto in fotogrammi per il numero di fotogrammi al secondo della registrazione.

| Cosa senti a velocità 1× | Cosa provare |
|---|---|
| Tre fotogrammi di anticipo a 60 fps | Ritarda l’evento di **3 ÷ 60 = 0,050 s**. Per questo cavallo sposta SoundPlay da **0,000** a **0,050**. |
| Tre fotogrammi di ritardo a 60 fps | Sottrai **0,050 s**. Se l’evento è già a zero, verifica l’inizio del campione nell’editor audio. |
| Solo alcune ripetizioni sono in ritardo | Confronta gli attacchi delle varianti sonore prima di spostare l’evento comune. |

### Salvare e riascoltare

Inserisci il nuovo **tempo assoluto in secondi dall’inizio della clip**, rispettando gli eventi adiacenti. Scegli **Save synchronized** per aggiornare insieme il file HKX condiviso e la cache. **Save cache time only** non sposta il suono. Il cursore di **Event time** non offre un’anteprima dal vivo.

Riavvia Skyrim e ripeti l’azione. Confronta **Last received** e il suono registrato con la prima prova. Se l’evento è puntuale ma il suono tarda, controlla il campione e la catena di riproduzione. HLE sposta eventi esistenti. Per modificare i file audio o assegnare suoni usa l’editor audio o il Creation Kit.

## 6 · Cambiare la previsione dell’IA

Apri **Attack sets** vicino a una creatura impegnata in mischia. **MovingAttack** determina se l’IA stima la distanza usando lo spostamento al momento del colpo o la velocità dell’attaccante.

![L’IA ha confermato il passaggio da 0 a 1 per Attack2](../screenshots/creature-guide/sets.png)

1. Lascia attivo **Follow race owner**. Controlla mani, proprietario, set ed evento. Per il cavallo prova `attackStart_Attack2`. L’IA consulta la prima clip associata.
2. Attendi una **last melee observation** con HitFrame positivo. Il semplice caricamento o la riproduzione dell’attacco non dimostrano che l’IA lo abbia valutato.
3. Scegli **Preview attacker speed** o **Preview hit translation**. Se appare **Pending AI check**, attendi un’altra valutazione dello stesso attore con lo stesso equipaggiamento.
4. **AI confirmed** conferma la nuova lettura. Usa **Undo preview** per confrontare e attendi una nuova valutazione.

**Save shared SetData** si abilita dopo la conferma. Al riavvio la modifica vale per tutti gli utenti dell’associazione. Danni, tempo del colpo e animazione restano separati. Se il combattimento termina prima del controllo, riprova in un altro incontro.

## 7 · Sostituire un HKX a gioco avviato

Seleziona un cavallo e scegli **F6 → Live HKX → Attack2**. Serve il file di un’animazione, non lo scheletro, il grafo di comportamento o l’intero progetto.

Prima di confrontare due attacchi, aspetta che il cavallo sia fermo. La clip uscente può ancora contribuire alla posa dopo il ritorno allo stato di riposo. Se due rami usano lo stesso file, il salvataggio della clip li modifica entrambi.

**Salita e discesa sono animazioni accoppiate.** Ciascuna usa un HKX condiviso con uno scheletro che combina cavaliere e cavallo. La procedura per un solo attore descritta qui non supporta questi file.

![Campionamento della clip del cavallo selezionato](../screenshots/creature-guide/live.png)

A **0,667 s** il baricentro del cavallo modificato è più alto di 7 unità: **110,554** contro **103,554** nel cavallo di confronto. Confronta lo stesso osso allo stesso istante.

1. Premi **Start editing** e verifica l’identificativo in alto. Per spostare l’anteprima su un altro cavallo, selezionalo e scegli **Preview on this actor** oppure premi **F8**.
2. Usa **Replay attack** o **F7** quando disponibile. Il comando riguarda il cavallo evidenziato: per confrontare l’originale seleziona un secondo cavallo e premi **F7** senza spostare l’anteprima. Per le altre clip attendi il movimento. Se l’originale è compresso, Skyrim deve riprodurlo per estrarne i fotogrammi. Ripeti finché il contatore è completo.
3. In Esplora file apri `%LOCALAPPDATA%\HavokLiveEditor\Work`. Individua il nome esatto indicato da **Watcher**. Ogni sessione crea un file distinto.
4. Conserva una copia dell’esportazione come modello. Salva l’animazione modificata in formato **HKX Skyrim SE interleaved non compresso** sul file osservato, oppure sostituiscilo con un file compatibile. Mantieni nome ed estensione. Lascia aperto il gioco. Per l’anteprima non scrivere in `Data`.
5. Torna in Skyrim e riproduci la clip. **Revision** indica che il file ha superato i controlli. **Waiting for matching clip sample** significa che l’attore non l’ha ancora usato. Cerca **Preview** sul bersaglio e alterna con **F8** per il confronto con **Original**. L’altro attore deve continuare a usare l’originale.

Puoi passare dalla prima alla terza persona e viceversa per controllare la posa da un’altra angolazione. L’anteprima resta sul cavallo selezionato.

Dopo aver caricato una partita, riapri **F10 → F6** e seleziona di nuovo attore e clip. Usa il nuovo percorso indicato da **Watcher**. Il numero di binding dipende dal file del personaggio: quando confronti due configurazioni, cerca la clip per nome.

### Modificare la posa in Blender

**Versione di sviluppo.** Dopo l’esportazione dell’originale premi **Export pose FBX**. Apri il `.fbx` accanto all’HKX di lavoro. La gerarchia di oggetti vuoti animati (**Empty**) conserva gli assi locali delle articolazioni.

1. Parti da una scena vuota. Imposta **Unit Scale** a **0,01** e **30 fps**. Importa il file FBX con offset dell’animazione **0**. Imposta l’intervallo della scena dalla prima all’ultima chiave: per Attack2 di HorseProject usa **0–40**.
2. Seleziona l’oggetto il cui nome termina con `Horse_COM`. Prova una piccola modifica alla Z locale su alcune chiavi. Mantieni nomi, gerarchia e scala. Durante il lavoro sull’FBX lascia intatto l’HKX.
3. Esporta sullo stesso FBX includendo solo **Empty**. Scegli **Y Forward**, **Z Up**, **Apply Scalings → FBX Units Scale**. Attiva il bake dell’animazione con **Sampling Rate 1**, **Simplify 0**, **NLA Strips** e **All Actions** disattivati.
4. Premi **Import pose FBX**, poi **F7**. Usa **F8** per confrontare lo stesso fotogramma. Ripeti i passi 2–4 per ogni ritocco. L’importazione scrive la posa nell’HKX di lavoro, mantenendo durata, eventi, tracce float e movimento estratto. **Save shared HKX** salva per tutti gli utenti della clip.

Lo scambio supporta clip normali a 30 fps fino a 120 secondi e scheletri fino a 256 ossa. Se cambia l’HKX di lavoro, esporta nuovamente da una nuova sessione Live HKX.

![Modifica importata da Blender a 0,683 s. Il baricentro del cavallo selezionato è più alto di sette unità.](../screenshots/creature-guide/pose-fbx.png)

## 8 · Verificare e salvare l’animazione

Inizia con una piccola modifica alla posa, lasciando invariati durata, tracce ed eventi.

- Mantieni una sola animazione e un solo binding. Conserva nome dello scheletro, tipo di fusione, numero e ordine delle tracce, corrispondenze con le ossa e canali float. Usa valori finiti e rotazioni normalizzate.
- Conserva tracce, testo, numero e ordine delle annotazioni. Lo spostamento richiede una sorgente univoca compatibile. Il movimento estratto deve avere la durata della clip.
- Servono almeno due fotogrammi e al massimo **32 MiB decodificati**. Per clip compatibili senza tagli né durata imposta, la durata può andare da **¼ a 4 volte** l’originale.
- L’editor esporta le spline caricate dal gioco. Il file sostitutivo deve essere **interleaved**. Cambiare soltanto l’estensione non basta.

**Rejected** mantiene attiva l’ultima revisione valida. Correggi il file e salvalo di nuovo. Se il gioco segnala un’incompatibilità di tempi o trigger, ripristina la durata e i tempi originali. Gli HKX condivisi tra progetti consentono solo l’anteprima.

Dopo aver visto la nuova revisione sul bersaglio, scegli **Save shared HKX**. Viene salvata solo l’animazione. Verifica separatamente movimento in cache, eventi e set d’attacco al riavvio.

**Roll back saved HKX** ripristina il file su disco nella stessa sessione. Disattiva **Preview actor** per togliere anche l’anteprima locale e riavvia.

![Dopo il riavvio entrambi i cavalli leggono il valore modificato dal file condiviso](../screenshots/creature-guide/shared.png)

Dopo il riavvio con la modifica salvata, entrambi i cavalli mostrano **110,554**. **Original** indica la clip caricata da Skyrim, che ora comprende la modifica condivisa.

## 8A · Misurare un’andatura regolare

**Versione di sviluppo.** Apri **F6 → SpeedData** su un cane, lupo o cavallo originale. Scegli una curva in avanti e un punto interno. Per esempio, per il cane scegli stato 30, direzione 0, punto 4. La velocità richiesta (Y) è circa 55,48 unità al secondo.

1. Osserva l’animale mentre procede in linea retta in piano, vicino a quel valore, per almeno tre cicli. Apri **Stride calibration** e premi **Measure recent strides**. Se manca un tratto regolare controlla svolte, cambi di clip e di ritmo.
2. Scorri **Update**. I quattro indicatori mostrano l’altezza delle zampe e, se disponibile, l’ultima articolazione. Il verde indica l’appoggio stimato. L’asterisco segnala una posizione ricavata dall’osso precedente. La maschera IK segue l’ordine degli arti nel driver. Zero arti significa che non è stato osservato un driver attivo.
3. Confronta lo scivolamento misurato con quello previsto per la X suggerita. La stima cambia il ritmo dell’animazione a parità di velocità nel mondo. **Preview measured fit** è disponibile solo se migliorano tutte e tre le stime dell’appoggio e non ci sono modifiche in sospeso. Usa F8 per confrontare o Undo per annullare.
4. Per conservare il punto premi **Save to SpeedData**. Dopo il riavvio ripeti il percorso alla stessa andatura. Confronta velocità nel mondo, ritmo della clip e scivolamento misurato. Il solo miglioramento previsto non basta.

![DogProject dopo il riavvio, con indicatori delle zampe e scivolamento misurato](../screenshots/creature-guide/dog-cold.png)

Nell’esempio X è passata da 71,5 a 71,2. Dopo il riavvio il cane si muoveva ancora a 55,16 unità/s. La stima centrale è scesa da 10,65 a 10,31 unità/s. Il pannello non ha rilevato altri miglioramenti concordi.

## 8B · Seguire un attacco nel grafo

**Solo nella versione di sviluppo.** Seleziona una creatura e apri **F6 → Behavior**. Il grafo determina quale animazione viene eseguita. **States** mostra i rami attivi e il binding della clip, cioè la posizione nell’elenco delle animazioni del character. **Source** indica il file di origine di ogni nodo.

1. Scegli **Event**, seleziona `HitFrame` e premi **Arm trace**. Attendi un attacco o premi **Replay Attack2** sul cavallo originale. La vista si ferma sul primo campione corrispondente; il gioco prosegue.
2. Torna indietro con il cursore. In **Signals** individua l’evento che ha cambiato lo stato. Sul cavallo `attackStart_Attack2` porta allo stato 21, stato annidato 1, clip Attack2 sul binding 1.
3. Premi **Go live**. A riposo prova **Preview Attack2 → Attack1 once**. Controlla lo stato annidato 0 e Attack1 sul binding 0. Con **Replay Attack2** ritroverai la scelta originale.

![La scelta privata porta il primo cavallo ad Attack1 sul binding 0](../screenshots/creature-guide/graph-private.png)

### Confrontare behavior senza riavviare

Nel [laboratorio a due attori](graph-debugger.md#live-creature-revisions)
scegli la clip o lo stato di riposo, l’evento e la clip da misurare.
Il comando di sviluppo carica ogni revisione su A a riposo, ripete l’evento
su A e B e ripristina A. `live.jsonl` mostra le misure in diretta, comprese
le posizioni delle ossa richieste. I comandi F6 per il cavallo restano separati.

Per aggiungere variabili locali BOOL o REAL, [dichiarale una per una](graph-debugger.md#insert-local-variables-in-a-live-revision)
con `--local`, ad esempio `--local labWeight:real`. Il laboratorio verifica
gli indici spostati su entrambi gli attori e al ripristino. Ogni grafo parte
dai propri valori. Per altre modifiche ai simboli occorre una nuova baseline.

Per la taratura numerica di ogni azione preferisci il [ciclo diretto del laboratorio](graph-debugger.md#direct-numerical-tuning).
Misura, correggi un ingresso locale entro i limiti e verifica il risultato
successivo mentre l'azione prosegue. Fissa i valori per il confronto finale.

Su Linux usa `./skyrim-session.sh --slot lab-a …` per un
[ambiente Wine privato](graph-debugger.md#named-linux-labs). Gli archivi
del gioco sono condivisi in sola lettura. Per i comandi dall'esterno
usa il percorso della traccia stampato all'avvio.
Puoi tarare due creature contemporaneamente con `lab-a` e `lab-b`.
La griglia 2×2 riserva a ogni slot una finestra senza bordi. `lab-a` e
`lab-b` preferiscono la riga superiore, `lab-c` e `lab-d` quella inferiore.
Con **F11** nella finestra attiva passi dalla barra compatta ai pannelli HLE
e viceversa. Anteponi `SKYRIM_QUADRANT=1` … `4` per scegliere il quadrante
in ordine di lettura, oppure `SKYRIM_QUADRANT=off` per uscire dalla griglia.
Per giudicare la fluidità in tempo reale usa una partita esclusiva.

Per i duelli IA il banco privato può [eseguire una prova fra gli scambi](graph-debugger.md#run-a-sandbox-exercise-between-swaps)
con un avversario distinto dal controllo. Attendi la fine dello scontro e il
ritorno a riposo del soggetto. Il comando standard ripete un evento sulla coppia.
In una sessione aperta puoi provare un'altra modifica dopo il ripristino.
Concludi sulla baseline ed esporta i sorgenti scelti dopo la verifica della traccia.

### Aggiungere un’azione sul cavallo originale

Apri **New Attack2 action**. Mantieni `HLE_Attack2` o copia un nome e premi **Paste name**. Usa `HLE_` seguito da lettere, cifre o trattini bassi, per un massimo di 56 caratteri complessivi.

| Scelta | Risultato |
|---|---|
| Transition only | Un secondo comando per lo stato Attack2 esistente |
| Nested state + hit event | Lo stato 2 usa la stessa clip ed emette `<nome>_Hit` al momento di HitFrame |
| Referenced state + hit event | Lo stesso ramo in un file separato, `HLEProbe.hkx` |

**Try branch once** prova il ramo sul solo cavallo selezionato. Usa un cavallo originale fermo e senza cavaliere. L’editor usa file temporanei ed eventi di prova, poi ripristina il grafo originale alla fine dell’attacco e della transizione. Se il cavallo rimane impegnato prima della prova la richiesta scade. I nuovi nomi degli eventi entrano in uso con il salvataggio condiviso.

Controlla **Original graph restored** e l’esito della verifica dell’attacco. F6, F10 ed End attendono il ripristino del grafo a riposo. Se carichi una partita durante la prova, riapri F10 e seleziona di nuovo l’attore.

![Il ramo temporaneo sul cavallo FF000808 esegue Attack2 sullo slot 1](../screenshots/creature-guide/branch2.png)

![Lo stesso cavallo di nuovo sul grafo originale, con HitFrame e il marcatore verificati](../screenshots/creature-guide/branch-back2.png)

**Save shared behavior** scrive `meshes\actors\horse\behaviors\HorseBehavior.hkx` e, per l’ultima opzione, crea il file secondario nella stessa cartella. Riavvia Skyrim, riapri Behavior e premi **Replay HLE_Attack2** (o il nome scelto). Cerca l’evento del colpo in **Signals**. Una mod o uno script può richiedere la nuova azione. Le scelte di attacco dell’IA restano quelle di prima. Con **Restore last save** ripristini insieme i due file.

![Dopo il riavvio HLE_Attack2 entra nello stato annidato 2 e avvia Attack2 sul binding 1](../screenshots/creature-guide/graph-hit.png)

## 8C · Cambiare la scelta di un’animazione di riposo

**Versione di sviluppo.** Seleziona un cavallo con **F10 → F6 → IDLE**. A sinistra trovi il record vincente nella partita, a destra il grafo in esecuzione. La bozza non modifica la partita in corso.

1. Scegli **HorseIdlePawing** e controlla **Winner**. Il padre è il ramo per il cavallo senza cavaliere. **Previous** indica quale record dello stesso ramo viene valutato prima. **First** sposta il record in testa.
2. Apri **Selection model**. Lascia il cavallo fermo, fuori dal combattimento e senza cavaliere. Con un tiro fisso di 50 i controlli originali falliscono. Porta entrambe le soglie **GetRandomPercent** a 100. Premi **Test selection**. Prova anche **Ridden**, poi **Revert draft**. Il modello usa lo stesso tiro per ogni confronto; Skyrim può ripetere il tiro o scartare un’animazione appena eseguita.
3. Per conservare una modifica premi **Export HLE-Idles.esp**. Trovi il plugin separato in `Data`. Chiudi Skyrim, abilitalo dopo i suoi master e le altre modifiche agli IDLE, riavvia e ricontrolla **Winner**.
4. Lascia fermo il cavallo. In **Signals** leggi i controlli dal basso verso l’alto. Passa il puntatore sul risultato IDLE per vedere attore, bersaglio e plugin vincente. Cerca `idlePawing` e un cambio di stato. In **Nodes** cerca allo stesso istante `Idle Pawing.hkx` (slot 13 originale). La sola selezione non conferma la riproduzione.

Puoi incollare un evento del grafo o un percorso come `Actors\Horse\Behaviors\HorseBehavior.hkx`. Mantieni tempi e flag originali se non vuoi modificarli. Sono supportati fino a 16 confronti semplici su attore o bersaglio e spostamenti nello stesso albero. I record non supportati sono in sola lettura. L’esportazione richiede master non compatti e un nome file libero.

![A sinistra vince HLE-Idles.esp. A destra il gioco sceglie Pawing al draw 1323 ed entra nello stato 7. Lo slot 13 è a 0,667 secondi.](../screenshots/creature-guide/idle-pawing.png)

**Annullare l’esportazione:** prima di riavviare usa **F6 → Restore last save**. Se hai già caricato la patch, chiudi Skyrim, disabilitala e spostala fuori da `Data` oppure nascondila nel gestore di mod. Riavvia e usa **Restore last save** per chiudere il registro. Skyrim può tenere aperto anche un ESP inattivo.

## 9 · Ripristino e problemi comuni

I salvataggi producono file sciolti in `Data\meshes`, tranne la patch IDLE che va direttamente in `Data`. L’editor legge `Skyrim - Animations.bsa` e i file sciolti visibili nel profilo. Se un altro archivio fornisce la versione vincente, rendila disponibile come file sciolto prima di intervenire. Usa un profilo di prova scrivibile e verifica la cartella **Overwrite** di MO2 o la destinazione del deploy.

| Strumento | File sotto `Data\meshes` |
|---|---|
| SpeedData | `speeddatasinglefile.txt` |
| AnimationData | `animationdatasinglefile.txt` |
| Attack sets | `animationsetdatasinglefile.txt` |
| Live HKX o sorgente di un evento | Il file `.hkx` corrispondente sotto `actors` |

### Annullare un salvataggio condiviso

1. Mantieni lo stesso profilo e ordine di caricamento. Premi **F10**, seleziona un attore e apri **Creature tools** con **F6**.
2. Sotto **Last shared save** scegli **Restore last save… → Restore files**. Il ripristino riguarda l’ultima modifica condivisa, indipendentemente dalla creatura selezionata. Attendi la conferma e riavvia.
3. L’editor ripristina il file precedente o rimuove quello creato dall’archivio. Se un altro strumento ha cambiato i file, controlla il conflitto prima di procedere.

Le copie di sicurezza sono in `%LOCALAPPDATA%\HavokLiveEditor\History`. Conservale anche se rimuovi la DLL: disinstallare il plugin non annulla i salvataggi. AnimationData, Attack sets e Live HKX consentono un salvataggio condiviso per sessione; SpeedData può salvare più punti in successione.

### Se qualcosa non funziona

- **Il pannello non appare:** verifica versione e installazione. Usa `getskseversion` nella console, controlla `Documents\My Games\Skyrim Special Edition\SKSE\skse64.log` e chiudi la console.
- **Manca la creatura:** avvicinati, attendi che si muova e premi **F10** per vedere tutti gli attori.
- **La modifica non compare:** riavvia, controlla il file che ha la precedenza e ripeti la stessa andatura o lo stesso attacco. Una mod o un generatore di cache potrebbe avere sostituito il file.
