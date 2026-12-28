# Razlaga biološkega detektorja zaporedij

Cilj naše druge seminarske naloge je implementirati biološko navdihnjeno vezje, ki zazna, ali je kemični signal A (ATc) prišel pred signalom B (Ara). Ko prejme oba signala, se pri zaporedju AB izhod `detected` vklopi, pri BA pa ostane izklopljen. Ponavljanje istega signala in vmesna tišina sta dovoljena.

## Razlaga kode

### dna_detector.ant

Model predstavlja abstraktno vezje z rekombinazami in registri DNK, opisano v članku [Roqueta in sod. (2016)](https://doi.org/10.1126/science.aad8559). Spremenljivki `A` in `B` predstavljata trenutni normalizirani koncentraciji signalov. Vrednosti `A1` in `B1` določata koncentraciji med prvim pulzom, `A2` in `B2` pa med drugim.

| Zaporedje |  A1 |  B1 |  A2 |  B2 |
| --------- | --: | --: | --: | --: |
| AB        |   1 |   0 |   0 |   1 |
| BA        |   0 |   1 |   1 |   0 |
| AA        |   1 |   0 |   1 |   0 |
| BB        |   0 |   1 |   0 |   1 |

Spremenljivke `start1`, `start2` in `width` nam povedo začetek posameznega pulza in njegovo trajanje. Spodaj je prikazan časovni potek zaporedja AB.

| Čas (s)    |   A |   B |
| ---------- | --: | --: |
| 0–1000     |   0 |   0 |
| 1000–2800  |   1 |   0 |
| 2800–7000  |   0 |   0 |
| 7000–8800  |   0 |   1 |
| Po 8800 s  |   0 |   0 |

Spremenljivke `S1`, `S2`, `S3`, `S4` in `S5` predstavljajo deleže registrov DNK v posameznih konfiguracijah. Na začetku so vsi registri v stanju S1.

| Stanje | Shranjena informacija  |
| ------ | ---------------------- |
| `S1`   | Noben signal ni prišel |
| `S2`   | A je prišel prvi       |
| `S3`   | B je prišel prvi       |
| `S4`   | A je prišel pred B     |
| `S5`   | B je prišel pred A     |

Velja, da je `S1` + `S2` + `S3` + `S4` + `S5` = 1.

Parameter `k` določa hitrost prehajanja med konfiguracijami. Pri enotskem vhodu smo za poenostavljeni model izbrali `k = 0.004` (v enotah s⁻¹). Graf prehodov smo povzeli po sliki 3 iz članka.

Definiramo tudi reporterske spremenljivke `green`, `red` in `blue` iz članka. To so fluorescentni proteini, ki povedo katere DNK konfiguracije so bile dosežene.

| Stanje | Green | Red | Blue | Detected |
| ------ | ----: | --: | ---: | -------: |
| S1     |     0 |   1 |    1 |        0 |
| S2     |     0 |   0 |    1 |        0 |
| S3     |     0 |   1 |    0 |        0 |
| S4     |     1 |   0 |    1 |        1 |
| S5     |     1 |   1 |    0 |        0 |

Izhod `detected` povežemo s S4, ker želimo zaznati zaporedje AB.

Konfiguracija DNK deluje kot spomin. Ko se koncentraciji obeh vhodov vrneta na nič, se vse štiri reakcije ustavijo in deleži ostanejo nespremenjeni.

Model vsebuje štiri dogodke.

```
at (time >= start1): A = A1, B = B1;
at (time >= start1 + width): A = 0, B = 0;

at (time >= start2): A = A2, B = B2;
at (time >= start2 + width): A = 0, B = 0;
```

Dogodek spremeni vrednost spremenljivke, ko je izpolnjen določen pogoj.
Dogodki predstavljajo dodajanje kemičnih signalov v okolje in njihovo odstranjevanje.

Štiri reakcije opisujejo prehode med stanji registra DNK.

```
firstA: S1 -> S2; k*A*S1;
firstB: S1 -> S3; k*B*S1;
thenB:  S2 -> S4; k*B*S2;
thenA:  S3 -> S5; k*A*S3;
```

| Del        | Pomen                                   |
| ---------- | --------------------------------------- |
| `firstA`   | Ime reakcije                            |
| `S1 -> S2` | Prehajanje konfiguracije DNK iz S1 v S2 |
| `k*A*S1`   | Hitrost reakcije                         |

Hitrost reakcije je enaka nič, če A ni prisoten ali če so vsi registri DNK že zapustili S1.

```text
S1 -- A --> S2 -- B --> S4  (AB)
S1 -- B --> S3 -- A --> S5  (BA)
```

V biološkem sistemu vhodni kemični signali sprožijo nastajanje rekombinaz, ki preuredijo DNK. V modelu je hitrost preurejanja neposredno odvisna od koncentracije vhoda.

Antimony iz definicije naših reakcij avtomatsko konstruira diferencialne enačbe.

$$
\begin{aligned}
\frac{dS_1}{dt} &= -kAS_1 - kBS_1 \\
\frac{dS_2}{dt} &= kAS_1 - kBS_2 \\
\frac{dS_3}{dt} &= kBS_1 - kAS_3 \\
\frac{dS_4}{dt} &= kBS_2 \\
\frac{dS_5}{dt} &= kAS_3
\end{aligned}
$$

Te štiri ireverzibilne reakcije opisujejo celoten mehanizem spomina našega detektorja.

### manual_detector.ant

Ročno zasnovano vezje uporablja tri D flip-flope (DFF) za spomin, represilator za uro in regulatorne gene za prehajanje med stanji.

Vhoda sta še vedno kemična signala A in B. Regulatorni geni določajo naslednje stanje, D flip-flopi hranijo trenutno stanje, represilator pa določa, kdaj se spomin posodobi. Dekoder in reporterji (fluorescentni proteini) omogočajo odčitavanje shranjenega stanja.

Pet stanj zdaj zakodiramo s tremi biti, shranjenimi v treh D flip-flopih.

| Stanje | `qA` | `qB` | `qDone` | Pomen            |
| ------ | ---: | ---: | ------: | ---------------- |
| S1     |    0 |    0 |       0 | Začetno stanje   |
| S2     |    1 |    0 |       0 | A je prišel prvi |
| S3     |    0 |    1 |       0 | B je prišel prvi |
| S4     |    1 |    0 |       1 | AB               |
| S5     |    0 |    1 |       1 | BA               |

Za opis regulatornih učinkov proteinov uporabimo dve Hillovi funkciji.

```
function activate(x, k)
  x^4 / (k^4 + x^4)
end

function repress(x, k)
  k^4 / (k^4 + x^4)
end
```

Spremenljivka `x` predstavlja koncentracijo regulatornega proteina, `k` pa koncentracijo, pri kateri je odziv polovičen. Hillov koeficient 4 določa strmino odziva.

Primer pri `k = 1`

| Koncentracija `x` | Aktivacija | Represija |
| ------------------: | ---------: | --------: |
|                   0 |          0 |         1 |
|                 0,5 |      0,059 |     0,941 |
|                   1 |        0,5 |       0,5 |
|                   2 |      0,941 |     0,059 |
|                   3 |      0,988 |     0,012 |

Hillovi funkciji sta komplementarni. Pri enakih argumentih je njuna vsota 1. To uporabimo pri implementaciji bioloških logičnih vrat.

**Represilator** je biološki oscilator, ki določa, kdaj se posodobi spomin. Sestavljajo ga trije regulatorni geni, povezani v krog. Protein vsakega gena zavira nastajanje naslednjega proteina. Uporabili smo poenostavljeni proteinski model iz *Biological Circuit Design* (enačba 10.3).

```
model ring(clk, ringSpeed)
  speed := 0.0009850431*ringSpeed;

  clk = 1.169538;
  y = 1;
  z = 7.519204;

  clk' = speed*(10*repress(z,1) - clk);
  y'   = speed*(10*repress(clk,1) - y);
  z'   = speed*(10*repress(y,1) - z);
end
```

Za signal ure uporabimo koncentracijo prvega proteina `clk`.

Apostrofi nad enačbami povedo Antimony, da gre za odvod po času.
Konstanto v izrazu za `speed` smo numerično umerili tako, da pri `ringSpeed = 1` dobimo periodo približno 6.000 sekund. Ta ustreza razmiku med začetkoma zaporednih pulzov. Začetne vrednosti `clk`, `y` in `z` smo izbrali na padajočem delu oscilacije, da prvi pulz prispe med nizko fazo ure.

Podmodel `clockSource` omogoča izbiro med represilatorjem (`useRing = 1`) in sinusno uro (`useRing = 0`) po [Moškonu in sod. (2022)](https://doi.org/10.1016/j.biosystems.2022.104778). Pri meritvah smo uporabili represilator.

Z `ring(raw, ringSpeed)` ustvarimo instanco podmodela `ring` z imenom `oscillator`.
Z `12.4672*raw` pretvorimo normalizirani izhod represilatorja na koncentracijsko lestvico ure. V simulaciji ročnega vezja pri nominalni hitrosti se `clk` giblje med približno 4,9 in 95,6 nM. Sinusna ura ima razpon od 0 do 50 nM.

**Biološki D flip-flop** hrani en bit informacije. Ima podatkovni vhod `D`, vhod ure `clk` in komplementarna izhoda `Q` in `Qc`.
Pri nizki uri (pod 12,4672 nM) prvi del vezja (*master*) bere podatkovni vhod. Ko ura preseže 14,6698 nM, drugi del (*slave*) začne prevzemati stanje prvega. Izhod se spreminja postopoma. Med obema pragovoma sta prenosa izključena. Medsebojna represija v vsakem paru pomaga ohranjati stanje. Model temelji na članku [Magdevske in sod. (2017)](https://doi.org/10.1016/j.jocs.2016.11.010).

| Spremenljivka | Pomen                                      |
| -------- | -------------------------------------------- |
| `dataIn` | Informacija na vhodu                         |
| `clk`    | Koncentracija signala ure                            |
| `a`      | Koncentracija proteina v prvem delu                |
| `ac`     | Koncentracija komplementarnega proteina v prvem delu |
| `q`      | Koncentracija proteina v drugem delu                 |
| `qc`     | Koncentracija komplementarnega proteina v drugem delu  |
| `band` | Širina intervala za numerično glajenje |

Parametri modela D flip-flopa

```
alpha1 = 0.8508;
alpha2 = 1.5299;
alpha3 = 0.3431;
alpha4 = 1.5299;

delta1 = 0.0036;
delta2 = 0.0036;

Kd1 = 99.0481;
Kd2 = 12.4672;
Kd3 = 34.9188;
Kd4 = 99.0481;
Kd5 = 14.6698;
Kd6 = 11.7473;
Kd7 = 99.8943;
```

Parametri `alpha` določajo hitrosti nastajanja proteinov, `delta` konstante hitrosti razgradnje, `Kd` pa koncentracijske pragove. Z `band = 0.1` smo v zadnjih 0,1 nM pod mejo `Kd7` postopno zmanjšali produkcijo izhodnih proteinov, da omejimo numerična nihanja.

V glavnem modelu `manual_detector` ustvarimo tri D flip-flope, ki si delijo signal ure.

Regulatorni geni `dA`, `dB` in `dDone` določajo podatkovne vhode treh D flip-flopov. Gen `dDone` je odvisen tudi od genov `matchAB` in `matchBA`. Koncentracije prvih treh regulatornih genov skaliramo.

```
dataScale = 40;
qHalf = 100/3;

dataA := dataScale*dA;
dataB := dataScale*dB;
dataDone := dataScale*dDone;
```

V ročnem modelu so koncentracije regulatornih proteinov na normalizirani lestvici od 0 do 3. Za zapis logične 1 mora vhodna koncentracija pri nizki uri preseči `Kd1` (99,0481 nM). Zato koncentracije pomnožimo s 40.

| Regulatorna koncentracija | Vhodna koncentracija DFF |
| ------------------------: | -----------------------: |
|                         0 |                     0 nM |
|                         1 |                    40 nM |
|                         2 |                    80 nM |
|                         3 |                   120 nM |

Vsi regulatorni geni sledijo enaki splošni diferencialni enačbi.

$$
\frac{dx}{dt} = \frac{\mathrm{drive} \cdot F - x}{\mathrm{gateTime}}
$$

Regulatorna funkcija `F` ima vrednosti med 0 in 1. Parameter `drive` določa največjo ravnovesno koncentracijo, `gateTime` pa časovno konstanto odziva. Geni se med seboj razlikujejo po funkciji `F`.

```
dA' = (drive*(1-repress(qA,qHalf)*
      (1-activate(A,0.5)*activate(qcB,qHalf)))
      - dA)/gateTime;
```

Diferencialna enačba ustreza naslednjemu Boolovemu izrazu.

$$
d_A = Q_A \lor (A \land Q_{cB})
$$

Prvi D flip-flop naj shrani 1, če je A že shranjen kot prvi vhod **ali** če je A prisoten in B še ni bil shranjen kot prvi vhod.

Vrata **AND** izvedemo z množenjem dveh aktivacijskih funkcij. Za vrata **OR** uporabimo naslednje razmerje.

$$
x \lor y = 1 - (1-x)(1-y)
$$

Ker je represijska funkcija komplement aktivacijske, lahko izraz zapišemo takole.

```
1-repress(qA,qHalf)*
  (1-activate(A,0.5)*activate(qcB,qHalf))
```

Primer
(idealizirane boolove vrednosti)

| qA  | A   | qcB | dA  |
| --- | --- | --- | --- |
| 0   | 0   | 1   | 0   |
| 0   | 1   | 1   | 1   |
| 1   | 0   | 1   | 1   |
| 0   | 1   | 0   | 0   |

Regulatorni gen `matchAB` se aktivira, ko je A že shranjen kot prvi vhod in je prisoten B. Gen `matchBA` se aktivira pri obratnem vrstnem redu. Ko pulz mine, koncentracija ustreznega proteina upade. Zato uporabimo še en pomnilniški bit, ki v D flip-flopu `complete` shrani informacijo, da smo prejeli oba signala.

Regulatorni gen `dDone` se aktivira, če je že shranjen zaključek zaporedja ali če je aktiven `matchAB` ali `matchBA`.

```text
qA in B  → matchAB ─┐
qB in A  → matchBA ─┼→ dDone → complete → qDone
qDone ──────────────┘
```

Primer zaporedja AB z idealiziranimi Boolovimi vrednostmi

| Korak                              |   A |   B |  qA |  qB | qDone | Stanje |
| ---------------------------------- | --: | --: | --: | --: | ----: | ----- |
| Na začetku                         |   0 |   0 |   0 |   0 |     0 | S1    |
| A vstopi in je shranjen            |   1 |   0 |   1 |   0 |     0 | S2    |
| Nič                                |   0 |   0 |   1 |   0 |     0 | S2    |
| B vstopi in zaključek je shranjen  |   0 |   1 |   1 |   0 |     1 | S4    |
| Nič                                |   0 |   0 |   1 |   0 |     1 | S4    |

Končni zapis `101` predstavlja stanje S4.

Dekoder iz shranjenih bitov določi ustrezno stanje.

```
S1' = (activate(qcA,qHalf)*activate(qcB,qHalf)*
       activate(qcDone,qHalf) - S1)/decodeTime;

S2' = (activate(qA,qHalf)*activate(qcB,qHalf)*
       activate(qcDone,qHalf) - S2)/decodeTime;

S3' = (activate(qcA,qHalf)*activate(qB,qHalf)*
       activate(qcDone,qHalf) - S3)/decodeTime;

S4' = (activate(qA,qHalf)*activate(qcB,qHalf)*
       activate(qDone,qHalf) - S4)/decodeTime;

S5' = (activate(qcA,qHalf)*activate(qB,qHalf)*
       activate(qDone,qHalf) - S5)/decodeTime;
```

Vsaka enačba združi tri aktivacijske funkcije z logičnim IN. Na začetku nastavimo S1 na 1, druge koncentracije pa na 0. Koncentracije dekoderjev se s časovno konstanto `decodeTime = 150` s prilagajajo shranjenim bitom. Med prehodom se lahko prekrivajo in njihova vsota se lahko spreminja. Pri modelu z DNK je vsota deležev vedno 1.

Reporterske proteine opisujejo diferencialne enačbe, ki ustrezajo spodnjim Boolovim izrazom.

| Reporter | Boolov izraz     |
| -------- | ---------------- |
| Green    | S4 ali S5        |
| Red      | S1 ali S3 ali S5 |
| Blue     | S1 ali S2 ali S4 |
| detected | S4               |

Časovna konstanta `reportTime` je 200 sekund. Določa, kako hitro se koncentracije reporterskih proteinov prilagajajo spremembam stanja.

### evolved_detector.ant

V tej datoteki je najboljši kandidat iz izbranega zagona genetskega algoritma (GA). Algoritem spreminja regulatorne izraze, prisotnost dveh vmesnih genov in skupne parametre. Represilator, D flip-flopi, dekoderji in reporterji ohranijo svojo arhitekturo. Model smo dobili z naslednjimi nastavitvami.

```bash
python -m src.genetic_algorithm --mode seeded --seed 21002 --fitness original
```

Najboljši kandidat je svojo končno oceno prvič dosegel v generaciji 12.

**Spremembe parametrov**

| Parameter      | Ročni | Razvit |
| -------------- | -----: | -----: |
| `drive`        |    3,0 | 3,5672 |
| `gateTime`     |    100 |    100 |
| `K_input`      |    0,5 |    0,5 |
| `K_activation` |    1,0 | 0,8746 |
| `K_repression` |    1,0 | 0,9405 |

Z večjo vrednostjo `drive` se poveča največja ravnovesna koncentracija regulatornih proteinov in s tem največja možna vhodna koncentracija D flip-flopov.

$$
\begin{aligned}
D_{\mathrm{max,lastni}} &= 40 \cdot 3 = 120\ \mathrm{nM} \\
D_{\mathrm{max,razvit}} &= 40 \cdot 3.5672 \approx 142.69\ \mathrm{nM}
\end{aligned}
$$

S tem se poveča razlika med največjo vhodno koncentracijo in pragom D flip-flopa (99,0481 nM).

Za aktivacijo z izhodi D flip-flopov uporabimo naslednji prag.

```
qHalf*K_activation
```

Z zmanjšanjem `K_activation` se prag za aktivacijo z izhodi D flip-flopov zniža s 33,33 nM na 29,15 nM. Pri enaki koncentraciji je aktivacija zato močnejša.

Vrednost `K_repression` se je tudi znižala. Parameter je v modelu deklariran, vendar se v enačbah tega genoma ne uporablja. Genom vsebuje samo aktivacijske liste. Pri zapisu vrat OR funkcija `repress` izračuna komplement aktivacije z istim pragom.

**Spremembe regulatornih izrazov**

Spremenil se je regulatorni izraz za `dB`.
Ročno zasnovani izraz

$$
d_B = Q_B \lor (B \land Q_{cA})
$$

Razviti izraz

$$
d_B = Q_B \lor ((B \lor B) \land Q_{cA})
$$

```text
Ročni dB    OR(qB, AND(B, qcA))
Razviti dB  OR(qB, AND(OR(B, B), qcA))
```

V Boolovi logiki je B ali B enako B. Pri zveznih aktivacijskih vrednostih pa za vrata OR velja naslednja enačba.

$$
OR(x,x) = 1 - (1-x)^2
$$

Po razširitvi dobimo naslednji izraz.

$$
OR(x,x) = 2x - x^2
$$

Pri vrednostih med 0 in 1 je aktivacija močnejša kot pri enem samem vhodu B.

| Aktivacija B | Ročni | Razviti B OR B |
| -----------: | -----: | -------------: |
|            0 |      0 |              0 |
|         0,25 |   0,25 |         0,4375 |
|          0,5 |    0,5 |           0,75 |
|         0,75 |   0,75 |         0,9375 |
|            1 |      1 |              1 |

**Regulatorna gena X1 in X2**

Vmesna gena `X1` in `X2` ustrezata genoma `matchAB` in `matchBA`. Algoritem ju lahko spremeni ali odstrani. V izbranem modelu sta ohranila svoji vlogi.

---

Razviti model je prestal vse nominalne preizkuse. Pri spreminjanju kinetičnih parametrov je bil uspešnejši od ročno zasnovanega modela.

| Variacija kinetičnih parametrov |     Ročni |    Razviti |
| ------------------------------- | ---------: | ---------: |
| ±5%                             |       100% |       100% |
| ±10%                            |      88,5% |       100% |
| ±20%                            |        67% |        95% |
| ±30%                            |        60% |      84,5% |
| **Skupaj**                  | **78,88%** | **94,88%** |

### manual_detector.json in evolved_detector.json

Datoteki vsebujeta **genoma**, ki predstavljata kandidatni vezji v obliki, primerni za GA.

Vsaka datoteka ima tri razdelke.

- `gene_mask` določa, ali sta vmesna gena X1 in X2 prisotna. V ročnem genomu je maska `[1, 1]`, ker uporabljamo oba gena. Z njuno odstranitvijo lahko GA preizkusi enostavnejša vezja. Geni `dA`, `dB` in `dDone` so obvezni, ker določajo vhode D flip-flopov.
- `genes` vsebuje izrazna drevesa. Vsako drevo določa produkcijsko funkcijo `F` posameznega gena.
- `parameters` vsebuje pet zveznih parametrov, ki jih lahko GA optimizira.

Primer zapisa za `dA`

```
"dA": [
  "OR",
  ["ACTIVATE", "qA"],
  ["AND", ["ACTIVATE", "A"], ["ACTIVATE", "qcB"]]
]
```

Drevesni prikaz izraza

```text
OR
├── ACTIVATE qA
└── AND
    ├── ACTIVATE A
    └── ACTIVATE qcB
```

### genome.py

Skripta naloži, preveri, identificira in pripravi genome za shranjevanje.

Drevesa imajo največjo globino 3 in največ 15 vozlišč na gen. X1 lahko uporablja zunanja vhoda in izhode pomnilnika, X2 pa tudi X1, če je ta omogočen. Trije izhodni geni lahko uporabljajo oba omogočena vmesna gena. Meje parametrov so 2,4–3,75 za `drive`, 80–125 s za `gateTime`, 0,4–0,625 za `K_input` ter 0,8–1,25 za `K_activation` in `K_repression`.

**Kazen za kompleksnost**

Izračunamo jo kot povprečje treh deležev. Število vmesnih genov delimo z 2, število pojavitev regulatorjev s 40 in skupno število vozlišč s 75. Ponovljene regulatorje štejemo večkrat.

### translate.py

Skripta preveri Boolovo logiko genoma in iz izraznih dreves sestavi model Antimony. V predlogi ročnega vezja zamenja regulatorni del. Vsak omogočeni gen ima svojo začetno koncentracijo in diferencialno enačbo.

### simulation.py

Skripta izvede simulacijo in ovrednoti rezultat. Uporabljata jo kriterijska funkcija in preverjanje modelov.

Pri modelu z DNK nastavimo začetni delež želenega stanja na 1. Pri vezjih z D flip-flopi začnemo v S1 in z zaporedji `--`, `A-`, `B-`, `AB` in `BA` pripravimo stanja S1 do S5. Tako se skupaj z izhodi razvijejo tudi notranje koncentracije in faza ure. Neuspešna priprava pomeni neuspešen preizkus.

Pri odčitku mora biti pričakovano stanje edino s koncentracijo nad 0,5. Izhod `detected` mora preseči 0,5 samo v stanju S4. Pri vezjih z D flip-flopi preverimo še tri pomnilniške bite. Koncentracija nad 50 nM pomeni logično 1. Pri zaporedjih preverimo vsak korak, pri preizkusih robustnosti pa končni rezultat.

### fitness.py

Skripta izračuna oceno, po kateri GA razvršča kandidate.

Glavna razlika med izvirno in V1 kriterijsko funkcijo je v načinu ocenjevanja delno delujočih vezij.

#### Izvirna kriterijska funkcija

Kandidate ocenjuje predvsem glede na število pravilno izvedenih prehodov med stanji.

Če sta pravilna dva od treh pomnilniških bitov, vendar celoten prehod ni pravilen, kandidat za ta prehod ne prejme točk.

#### Kriterijska funkcija V1

Upošteva tudi delno pravilnost vezja. Pri ocenjevanju upošteva naslednje tri meritve.

- število pravilno izvedenih prehodov,
- število pravilnih posameznih pomnilniških bitov,
- število uspešno pripravljenih začetnih stanj.

#### Zakaj smo uvedli V1?

Pri naključni inicializaciji populacije je veliko kandidatov doseglo enako nizko oceno primernosti. Genetski algoritem je zato težko razlikoval med bolj in manj obetavnimi kandidati.

Z uvedbo delnega točkovanja smo želeli omogočiti postopno izboljševanje vezij med evolucijo.

Ko kandidat pravilno izvede vseh 15 prehodov, obe funkciji uporabljata enaka kriterija ocenjevanja, in sicer robustnost in kompleksnost vezja.

**Rezultati eksperimentov niso pokazali izboljšanja pri uporabi funkcije V1.** Nobena različica ni odkrila popolnoma delujočega detektorja izključno z naključno inicializacijo populacije.

---

Kandidate razvrščamo **leksikografsko**, kar pomeni, da kriterije primerjamo po določenem vrstnem redu. Naslednji kriterij uporabimo samo, če sta kandidata po predhodnem kriteriju enakovredna.

#### Razvrščanje z izvirno kriterijsko funkcijo

Glede na število pravilnih prehodov ločimo tri primere.

|Pravilni prehodi|Kriteriji po pomembnosti|
|---|---|
|0–11|Pravilnost prehodov|
|12–14|Pravilnost prehodov, robustnost|
|15|Robustnost, kompleksnost|

Pravilnost prehodov ima najvišjo prioriteto. Kandidat s 15 pravilnimi prehodi bo vedno bolje ocenjen od kandidata s 14 pravilnimi prehodi, ne glede na robustnost.

Robustnost začnemo preverjati šele pri 12 pravilnih prehodih, s čimer zmanjšamo računsko zahtevnost algoritma.

Pri ocenjevanju kandidatov v GA uporabimo seme 21037. Za vsako kombinacijo zaporedja AB ali BA in odstopanja do ±10 % ali ±20 % izvedemo po pet preizkusov. Za končno preverjanje uporabimo drugo seme (31037) in 800 preizkusov. Vsak parameter neodvisno pomnožimo z naključno vrednostjo iz enakomerne porazdelitve na intervalu od 1 − odstopanje do 1 + odstopanje. Vrednost ostane med posamezno simulacijo stalna. Napake numeričnega reševalnika štejemo kot neuspešne preizkuse.

Kompleksnost upoštevamo šele pri popolnoma delujočih vezjih, ki dosegajo enako oceno robustnosti. Tako poenostavljanje vezja ne ovira doseganja njegove osnovne funkcionalnosti.

#### Razvrščanje s kriterijsko funkcijo V1

|Pravilni prehodi|Kriteriji po pomembnosti|
|---|---|
|0–11|Delna pravilnost|
|12–14|Pravilnost prehodov, delna pravilnost, robustnost|
|15|Robustnost, kompleksnost|

Delno pravilnost izračunamo kot uteženo vsoto treh normaliziranih meritev. Če je `p` število pravilnih prehodov, `b` število pravilnih bitov in `s` število uspešno pripravljenih stanj, je ocena `(4p + b + 6s) / 135`.

|Meritev|Utež|
|---|--:|
|Pravilno izvedeni prehodi|44,44 %|
|Pravilni pomnilniški biti|33,33 %|
|Uspešno pripravljena začetna stanja|22,22 %|

Pri manj kot 12 pravilnih prehodih lahko zato kandidat z manjšim številom pravilnih prehodov doseže višjo oceno, če ima boljšo skupno delno pravilnost.

#### Končni cilj optimizacije

Pri obeh različicah algoritma je cilj najprej doseči popolno funkcionalnost detektorja, nato povečati njegovo robustnost in nazadnje zmanjšati kompleksnost vezja.

### operators.py

Skripta vsebuje funkcije za inicializacijo populacije ter izvajanje genetskih operatorjev mutacije in križanja. (Opisano tudi podrobno s komentarji v kodi)

**Inicializacija populacije**

Začetna populacija je sestavljena iz 100 kandidatov. Pri inicializaciji z ročno zasnovanim vezjem populacijo sestavlja 70 naključno generiranih genomov z največjo globino drevesa 3, 15 naključno generiranih genomov z največjo globino 1, genom ročno zasnovanega vezja in 14 njegovih mutiranih različic. Pri popolnoma naključni inicializaciji je vseh 100 genomov naključno generiranih.

Pri generiranju naključnih genomov naključno določimo prisotnost vmesnih regulatornih genov, strukturo izraznih dreves in vrednosti parametrov. Parametre vzorčimo enakomerno v logaritemskem prostoru znotraj določenih mej.

**Mutacija**

Pri mutaciji naključno izberemo enega izmed razpoložljivih tipov mutacije.

- Sprememba vrednosti parametra z Gaussovo motnjo v logaritemskem prostoru.
- Zamenjava regulatornega signala.
- Zamenjava aktivacije z represijo ali obratno.
- Zamenjava logičnega operatorja AND z OR ali obratno.
- Zamenjava poddrevesa z naključno generiranim poddrevesom.
- Razširitev lista z dodatnim logičnim operatorjem in regulatornim signalom.
- Poenostavitev poddrevesa z ohranitvijo enega izmed njegovih otrok.
- Dodajanje vmesnega regulatornega gena.
- Odstranjevanje vmesnega regulatornega gena in zamenjava regulatornih povezav, ki so od njega odvisne.

Razpoložljivi tipi mutacij so odvisni od strukture genoma in omejitev iskalnega prostora.

**Križanje**

Pri križanju dveh staršev ustvarimo dva potomca. Prisotnost posameznih vmesnih genov in vrednosti posameznih parametrov med potomcema izmenjamo z verjetnostjo 50 %. Pri izmenjavi prisotnosti gena prenesemo tudi njegovo izrazno drevo.

Nato naključno izberemo skupni regulatorni gen obeh potomcev in izmenjamo naključno izbrani poddrevesi njegovih izraznih dreves.

Po križanju preverimo veljavnost obeh potomcev. Če kateri izmed njiju ne ustreza omejitvam iskalnega prostora, križanje ponovimo. Po 12 neuspešnih poskusih vrnemo kopiji prvotnih staršev.

Pri eksperimentih, namenjenih izključno optimizaciji parametrov ali topologije, ustrezno omejimo genetske operatorje, da se spreminjajo samo izbrane lastnosti vezja.

### selection.py

Skripta na podlagi ocen primernosti kandidatov iz trenutne populacije sestavi naslednjo generacijo. Pri tem uporablja elitizem, turnirsko selekcijo, križanje in mutacijo.

**Elitizem**

V naslednjo generacijo neposredno prenesemo kopiji dveh najbolje ocenjenih kandidatov. Pred razvrščanjem naključno premešamo vrstni red kandidatov, da imajo kandidati z enako oceno primernosti enake možnosti za izbor. Elitna kandidata ohranimo v prvotni obliki.

**Turnirska selekcija**

Za izbor vsakega starša iz trenutne populacije naključno izberemo tri kandidate. Izbiramo z vračanjem, zato se lahko isti kandidat v posameznem turnirju pojavi večkrat. Zmaga kandidat z najvišjo oceno primernosti. Če si več kandidatov deli najvišjo oceno, zmaga tisti, ki smo ga izžrebali prvega.

Za vsak par staršev izvedemo dva neodvisna turnirja, zato lahko isti kandidat nastopa v vlogi obeh staršev.

**Križanje in mutacija**

Vsak par staršev z verjetnostjo 80 % križamo in tako dobimo dva potomca. V preostalih 20 % primerov za potomca uporabimo kopiji staršev. Nato vsakega potomca neodvisno mutiramo z verjetnostjo 20 %, ne glede na to, ali smo izvedli križanje.

Postopek ponavljamo, dokler nova populacija ne doseže velikosti prvotne. Pri populaciji s 100 kandidati poleg dveh elitnih kandidatov tako dobimo še 98 potomcev iz 49 parov staršev.

### genetic_algorithm.py

Skripta vodi celoten potek genetskega algoritma, od inicializacije populacije do izbire najboljšega vezja in shranjevanja rezultatov. Ob zagonu določimo način eksperimenta, seme generatorja naključnih števil, različico kriterijske funkcije, število preizkusov robustnosti, pogoje za ustavitev in število vzporednih procesov.

**Ocenjevanje populacije**

V vsaki generaciji za posamezen genom določimo identifikator, ki upošteva strukturo regulatornih izrazov in vrednosti parametrov. Če smo genom v istem zagonu že ocenili, uporabimo shranjeno oceno. Tako se izognemo ponavljanju simulacij tudi takrat, ko se isti genom pojavi večkrat v eni generaciji.

Nove genome ocenimo vzporedno s funkcijo `score()` iz skripte `fitness.py`. Ocene nato razvrstimo v enakem vrstnem redu, kot si sledijo kandidati v populaciji.

**Izbira najboljšega kandidata in ustavitev algoritma**

V vsaki generaciji izberemo najvišje uvrščenega kandidata. Če si prvo mesto deli več kandidatov, izberemo prvega po vrstnem redu v populaciji. Najboljši genom celotnega zagona posodobimo le ob izboljšanju njegove uvrstitve glede na kriterijsko funkcijo.

Če se najboljša ocena v 15 zaporednih generacijah ne izboljša ali če ocenimo že 100 populacij, se algoritem pri privzetih nastavitvah ustavi. Začetno populacijo štejemo kot generacijo 0. Dokler noben pogoj za ustavitev ni izpolnjen, s funkcijo `next_population()` iz skripte `selection.py` sestavimo naslednjo generacijo.

**Shranjevanje rezultatov**

Za vsako generacijo shranimo genom najboljšega kandidata ter podatke o njegovi pravilnosti, robustnosti in kompleksnosti. Spremljamo tudi povprečno število pravilnih prehodov, število popolnoma pravilnih kandidatov in število različnih topologij v populaciji.

Po zaključku algoritma shranimo najboljši genom celotnega zagona v `best.json` in iz njega ustvarimo model `best.ant`. V `run.json` zapišemo nastavitve eksperimenta, oceno najboljšega kandidata, generacijo, v kateri je prvič dosegel to oceno, skupno število simulacij, število napak numeričnega reševalnika in čas izvajanja. Potek optimizacije prikažemo na grafu `progress.png`.

### validation.py

Skripta preveri pravilnost delovanja in robustnost treh modelov detektorja zaporedij. Primerjamo model z zapisom stanja v DNK, ročno zasnovano vezje z D flip-flopi in vezje, pridobljeno z genetskim algoritmom.

**Preverjanje logike vezja**

Pri obeh modelih z D flip-flopi na podlagi genoma preverimo vseh 24 možnih prehodov med osemimi kombinacijami treh pomnilniških bitov. Za vsako začetno kombinacijo določimo tudi množico dosegljivih stanj. Preverimo, ali vseh 15 prehodov iz petih veljavnih stanj ustreza referenčni tabeli in ali je iz začetnega stanja `000` mogoče doseči natanko teh pet stanj.

**Preverjanje pravilnosti delovanja in ohranjanja spomina**

Iz vsakega od petih veljavnih začetnih stanj preizkusimo vsa zaporedja dolžine od ena do tri, sestavljena iz vhodov A, B in tišine. Tako za vsak model izvedemo 195 preizkusov. Ob koncu vsakega časovnega intervala preverimo dekodirano stanje, izhod detektorja in pri modelih z D flip-flopi tudi vrednosti pomnilniških bitov. Zaporedje ocenimo kot pravilno, če so pravilni vsi vmesni in končni rezultati.

Za vsako začetno stanje izvedemo še en preizkus ohranjanja spomina. V desetih zaporednih intervalih brez vhodnih signalov vsakih 20 sekund preverimo, ali se je stanje ohranilo.

**Preverjanje robustnosti**

Za zaporedji AB in BA iz začetnega stanja S1 preverimo vpliv amplitude, trajanja in časovnega zamika vhodnih pulzov. Spreminjamo po eno lastnost naenkrat in rezultat ocenimo ob koncu simulacije.

Pri modelih z D flip-flopi preizkusimo še devet hitrosti osciliranja represilatorja. Za vsako hitrost izmerimo periodo oscilacij in ji prilagodimo čas prihoda pulzov ter njihovo trajanje, ki znaša 30 % periode.

Vpliv sprememb kinetičnih parametrov preverimo pri odstopanjih do ±5 %, ±10 %, ±20 % in ±30 % od nominalnih vrednosti. Za vsako stopnjo odstopanja izvedemo po 100 simulacij za AB in 100 za BA, skupaj 800 na model. Pri modelu z DNK spreminjamo eno konstanto hitrosti reakcij, pri obeh modelih z D flip-flopi pa 42 parametrov. Za oba slednja uporabimo enake relativne spremembe parametrov, ki jih generiramo z drugim semenom kot pri ocenjevanju kandidatov v genetskem algoritmu.

**Shranjevanje rezultatov**

Za vsak model shranimo rezultate posameznih preizkusov in odčitke pri preverjanju zaporedij ter ohranjanja spomina. V datoteki `summary.csv` zberemo število uspešnih preizkusov, lažno pozitivnih in lažno negativnih zaznav, neveljavnih kombinacij bitov ter napak pri pripravi začetnega stanja in numeričnem reševanju. V mapi z rezultati naloge je ta povzetek shranjen kot `validation.csv`.

#### Rezultati preverjanja treh modelov

Pri nominalnih vrednostih parametrov so **vsi trije modeli pravilno obdelali vseh 195 zaporedij** in ohranili vseh pet začetnih stanj skozi deset zaporednih intervalov tišine. Oba modela z D flip-flopi sta prestala tudi preverjanje logike vezja. Iz začetne kombinacije `000` je bilo dosegljivih natanko pet veljavnih stanj.

**Vpliv lastnosti vhodnih pulzov**

V tabeli je prikazano število uspešnih preizkusov glede na skupno število preizkusov za posamezno lastnost.

|Lastnost pulzov|Model z DNK|Ročno zasnovano vezje|Vezje, pridobljeno z GA|
|---|--:|--:|--:|
|Amplituda|54/62|30/62|39/62|
|Trajanje|12/18|10/18|10/18|
|Časovni zamik|122/122|32/122|36/122|

Model z DNK je pravilno zaznal vrstni red vhodov pri vseh preizkušenih časovnih zamikih. Pri obeh vezjih z D flip-flopi je bil uspeh močno odvisen od tega, v kateri fazi ure so prispeli pulzi. Vezje, pridobljeno z genetskim algoritmom, je bilo uspešnejše od ročno zasnovanega vezja pri spreminjanju amplitude in časovnega zamika. Pri spreminjanju trajanja pulzov sta bili vezji enako uspešni.

**Vpliv hitrosti osciliranja**

Oba modela z D flip-flopi sta pravilno obdelala zaporedji AB in BA pri vseh preizkušenih hitrostih od 0,25-kratne do 1,5-kratne nominalne hitrosti. Pri 2-, 3- in 4-kratni hitrosti sta oba modela zgrešila zaznavo AB in pri zaporedju BA dosegla napačno končno stanje. Prve napake so se pojavile pri periodi približno 3.000 sekund. Vmesnih hitrosti med 1,5- in 2-kratno nominalno hitrostjo nismo preizkusili.

**Robustnost pri spreminjanju kinetičnih parametrov**

|Največje odstopanje|Model z DNK|Ročno zasnovano vezje|Vezje, pridobljeno z GA|
|---|--:|--:|--:|
|±5 %|200/200|200/200|200/200|
|±10 %|200/200|177/200|200/200|
|±20 %|200/200|134/200|190/200|
|±30 %|200/200|120/200|169/200|
|**Skupaj**|**800/800 (100 %)**|**631/800 (78,88 %)**|**759/800 (94,88 %)**|

Pri vezju, pridobljenem z genetskim algoritmom, se je delež uspešnih preizkusov glede na ročno zasnovano vezje povečal za **16 odstotnih točk**. Največjo razliko smo opazili pri odstopanjih do ±20 %, kjer je bilo uspešnih 56 preizkusov več.

Pri primerjavi z modelom DNK moramo upoštevati, da smo pri njem spreminjali le eno konstanto hitrosti reakcij, pri obeh vezjih z D flip-flopi pa 42 parametrov.

### outputs.py

Skripta shrani rezultate v datoteke CSV ter izriše grafa poteka optimizacije in kinetične robustnosti. Grafa shrani v obliki PNG.

## Primerjava zagonov genetskega algoritma

Za vsak način optimizacije smo izvedli pet zagonov s semeni od 21002 do 21006. Pri povsem naključni inicializaciji smo poskuse ponovili še s kriterijsko funkcijo V1. Skupaj smo izvedli 25 zagonov. V načinih `seeded`, `parameter-only` in `topology-only` smo med 100 kandidatov začetne populacije vključili ročno zasnovano vezje in 14 njegovih mutiranih različic. Pri načinu `unseeded` smo vseh 100 genomov ustvarili naključno.

Za vsak način smo primerjali pet zmagovalnih kandidatov, po enega iz vsakega zagona. Za uspešno nominalno preverjanje je moral kandidat prestati preverjanje Boolove logike, vseh 195 preizkusov zaporedij in vseh pet preizkusov ohranjanja spomina. Delež uspešnih preizkusov robustnosti za delujoča vezja smo izračunali iz 800 preizkusov na vezje.

| Način optimizacije | Uspešno nominalno preverjanje | Povprečno število pravilnih prehodov od 15 | Povprečna uspešnost pri spremembah kinetičnih parametrov |
|---|---:|---:|---:|
| Samo parametri (`parameter-only`) | 5/5 | 15 | 95,40 % |
| Topologija in parametri (`seeded`) | 5/5 | 15 | 91,93 % |
| Samo topologija (`topology-only`) | 5/5 | 15 | 81,45 % |
| Naključna inicializacija (`unseeded`, izvirna funkcija) | 0/5 | 7,0 | – |
| Naključna inicializacija (`unseeded`, V1) | 0/5 | 6,6 | – |

Pri povsem naključni inicializaciji noben od desetih zagonov ni dal vezja z vsemi 15 pravilnimi prehodi. Najboljši kandidat po številu pravilnih prehodov je z izvirno kriterijsko funkcijo dosegel 9 od 15, z V1 pa 8 od 15. V teh petih ponovitvah delno točkovanje V1 ni izboljšalo povprečnega števila pravilnih prehodov.

Najvišjo povprečno robustnost smo dosegli pri optimizaciji parametrov. V vseh petih zagonih je zmagovalni kandidat že v začetni populaciji dosegel 15/15 pravilnih prehodov in 20/20 uspešnih preizkusov robustnosti. Ker je bila pri tem načinu topologija fiksna, je bila enaka tudi kazen za kompleksnost. Kasnejše generacije zato niso mogle izboljšati ocene. Rezultat kaže, da smo že z vzorčenjem parametrov našli robustne različice ročnega vezja.

### Zakaj smo podrobneje predstavili vezje iz zagona 21002?

Za podrobno analizo smo izbrali vezje iz 12. generacije zagona `seeded` s semenom 21002. Med petimi zagoni, v katerih smo hkrati optimizirali topologijo in parametre ter v začetno populacijo vključili ročno vezje, so trije dali zmagovalce s spremenjenimi izraznimi drevesi. Izbrano vezje je bilo med temi tremi najuspešnejše pri neodvisnem preverjanju robustnosti (759/800). Še višji rezultat sta dosegli dve vezji, ki sta ohranili izrazna drevesa ročnega vezja. Zmagovalec zagona `seeded` s semenom 21005 je dosegel 766/800, zmagovalec zagona `parameter-only` s semenom 21004 pa 770/800.

Pri izbranem vezju je zanimiva sprememba drevesa za `dB`. Algoritem je en sam vhod B nadomestil z izrazom `B OR B`. Vezje ohrani iste povezave med regulatorji in geni ter enako Boolovo logiko, spremeni pa se odziv na vmesne vrednosti aktivacije. Če je aktivacija zaradi B enaka 0,5, je po tej spremembi prispevek vrat OR enak 0,75. Na tem primeru lahko pokažemo, kako sprememba izraznega drevesa vpliva na zvezni odziv vezja.

V generaciji 0 izbranega zagona je ročno zasnovano vezje doseglo 17/20 uspešnih preizkusov robustnosti. V generaciji 8 je najboljši kandidat dosegel 20/20, v generaciji 12 pa je ob enaki pravilnosti in robustnosti kazen za kompleksnost padla z 0,569 na 0,552. Po 15 generacijah brez izboljšanja smo iskanje končali v generaciji 27.

Izbrano vezje je pri ločenem preverjanju doseglo 759/800 uspešnih preizkusov, ročno vezje pa 631/800. Razlika znaša 16 odstotnih točk. V obeh vezjih je 13 različnih povezav med regulatorji in ciljnimi geni. Zaradi ponovitve signala B v izrazu za `dB` se je število pojavitev regulatorjev povečalo s 13 na 14, število vozlišč v drevesih pa z 21 na 23. Ker se je hkrati spremenilo več lastnosti vezja, iz tega poskusa ne moremo določiti, kolikšen del izboljšanja je posledica izraza `B OR B`.

### Primerjava 20 in 100 preizkusov robustnosti

Pri načinu `parameter-only` je že v vsaki začetni populaciji od tri do šest kandidatov doseglo 15/15 pravilnih prehodov in 20/20 uspešnih preizkusov robustnosti. Ker so imeli vsi enako topologijo, je bila enaka tudi kazen za kompleksnost. Ob izenačenju je algoritem izbral prvega kandidata po vrstnem redu v populaciji. Želeli smo preveriti, ali bi z večjim številom preizkusov lažje razlikovali med temi kandidati in izbrali vezje, ki bi se bolje odrezalo pri neodvisnem preverjanju.

Na istih petih začetnih populacijah smo zato ponovili izbor s 100 preizkusi robustnosti. Ohranili smo prvih 20 preizkusov in dodali še 80 pri enakih stopnjah odstopanja (±10 % in ±20 %). Skupno število kandidatov, ki so si delili prvo mesto, se je zmanjšalo s 24 na 8. Pri treh od petih semen se je spremenil izbrani kandidat. Pri semenu 21006 je na primer vseh pet vodilnih kandidatov doseglo 20/20, po razširitvi nabora pa je le eden dosegel 100/100.

Pri naknadnem preverjanju se je povprečna uspešnost povečala s 95,40 % na 95,85 %. Od 18 dodatnih uspešnih preizkusov jih je 14 prispeval zagon s semenom 21006. Primerjava zajema samo začetne populacije, zato iz nje ne moremo sklepati, kako bi se spremenil potek celotne optimizacije.

## Podatki in grafi za poročilo

- [Primerjava 25 zagonov](../results/tables/experiments.csv) · [Graf primerjave](../results/plots/experiments.png) · [Naključna inicializacija in V1](../results/plots/unseeded.png)
- [Potek zagona 21002](../results/tables/evolution.csv) · [Graf optimizacije](../results/plots/evolution.png)
- [Primerjava 20 in 100 preizkusov](../results/tables/panel_check.csv)
- [Preverjanje treh modelov](../results/tables/validation.csv) · [Kinetična robustnost](../results/plots/kinetics.png) · [Izmerjene periode](../results/tables/clock_periods.csv) · [Hitrost ure pri ročnem vezju](../results/plots/clock.png)
