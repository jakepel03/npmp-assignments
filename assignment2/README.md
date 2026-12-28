# Biološki detektor zaporedij in optimizacija z genetskim algoritmom

NPMP 2026/27

Detektor si zapomni, kateri vhod je prejel prvi. Ko prejme oba vhoda, se pri zaporedju AB izhod `detected` vklopi, pri BA pa ostane izklopljen. Ponavljanje istega vhoda in vmesna tišina sta dovoljena. V zapisu zaporedja znak `-` označuje en interval tišine.

Spodaj je opisano, kako preverimo tri modele, ponovimo 25 zagonov genetskega algoritma (GA) in primerjamo izbiro najboljšega kandidata pri 20 in 100 preizkusih robustnosti.

## Vsebina repozitorija

```text
assignment2/
  models/
    dna_detector.ant          model s pomnilnikom v DNK
    manual_detector.ant       ročno zasnovano vezje s tremi D flip-flopi
    manual_detector.json      genom ročno zasnovanega vezja
    evolved_detector.ant      vezje iz 12. generacije zagona seeded s semenom 21002
    evolved_detector.json     genom tega vezja
  src/
    validation.py             preverjanje modelov
    genetic_algorithm.py      zagon optimizacije
    simulation.py             simulacija in vrednotenje posameznega preizkusa
    genome.py, translate.py   zapis genoma in pretvorba v model Antimony
    fitness.py                kriterijska funkcija
    operators.py, selection.py  inicializacija, križanje, mutacija in selekcija
    outputs.py                zapis tabel in izris grafov
  results/
    tables/                   shranjeni rezultati poskusov
    plots/                    grafi za primerjavo modelov in zagonov GA
  docs/
    razlaga.md                podrobna razlaga kode in rezultatov
  requirements.txt            knjižnice za Python
```

Vse ukaze izvedemo v mapi `assignment2/`, kjer sta `models/` in `src/`. Nove rezultate skripti privzeto shranita v `runs/`. Za ponovitev posameznega poskusa v drugi mapi uporabimo `--out`. Pri ponovnem zagonu v isti mapi se obstoječe datoteke z enakimi imeni prepišejo.

## 1. Namestitev

Uporabimo Python 3.12 ali 3.13. Zagon smo preverili na Windows s Pythonom 3.12 in na Ubuntuju (WSL, x86-64) s Pythonom 3.13. Na Linuxu potrebujeta knjižnici Antimony in libRoadRunner za namestitev iz pripravljenih paketov glibc 2.28 ali novejšo različico.

Na Linuxu v terminalu Bash ustvarimo in aktiviramo navidezno okolje.

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Na Windows v PowerShellu uporabimo naslednja ukaza.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

V aktiviranem okolju namestimo knjižnice in zaženemo hitro preverjanje.

```bash
python -m pip install -r requirements.txt
python -m src.validation --quick
```

V datoteki `runs/quick/summary.csv` pričakujemo za vsak model 195 uspešnih preizkusov zaporedij in 5 uspešnih preizkusov ohranjanja spomina. Pri obeh vezjih z D flip-flopi se v terminalu izpiše še `Boolean verification: True`.

## 2. Preverjanje treh modelov

Za celotno preverjanje zaženemo naslednji ukaz.

```bash
python -m src.validation
```

Skripta iz vsakega od petih začetnih stanj preizkusi vsa zaporedja dolžine od 1 do 3. Pri vezjih z D flip-flopi začetno stanje najprej pripravi z dvema vhodnima intervaloma. Za vsako začetno stanje preveri tudi ohranjanje spomina med desetimi intervali tišine.

Pri preizkusih robustnosti uporabimo zaporedji AB in BA iz začetnega stanja S1. Privzeti vhodni interval traja 6.000 s, pulz pa se začne 1.000 s po začetku intervala. Spreminjamo po eno lastnost pulzov naenkrat.

| Lastnost | Privzeta vrednost | Preizkušene vrednosti |
|---|---:|---|
| Amplituda | 1 | od 0 do 1,5 s korakom 0,05 |
| Trajanje | 1.800 s | 60, 120, 300, 600, 900, 1.200, 1.800, 2.400 in 3.000 s |
| Časovni zamik | 0 s | od 0 do 6.000 s s korakom 100 s |

Pri obeh vezjih z D flip-flopi preizkusimo še hitrosti represilatorja 0,25×, 0,5×, 0,75×, 1×, 1,25×, 1,5×, 2×, 3× in 4×. Za vsako hitrost izmerimo periodo na ročno zasnovanem vezju. Pri obeh vezjih nato uporabimo to periodo kot dolžino vhodnega intervala. Pulz se začne po šestini periode in traja 30 % periode.

Za vsako stopnjo odstopanja kinetičnih parametrov (±5 %, ±10 %, ±20 % in ±30 %) izvedemo po 100 preizkusov AB in 100 preizkusov BA. Za naključne spremembe uporabimo seme `31037`. Pri modelu z DNK spreminjamo eno konstanto hitrosti, pri vezjih z D flip-flopi pa 42 parametrov. V skupni rezultat 800 preizkusov štejemo le štiri stopnje z odstopanji.

V mapi `runs/validation/` dobimo naslednje datoteke.

| Datoteka | Vsebina |
|---|---|
| `summary.csv` | Število uspešnih preizkusov in napak po modelih in vrstah preizkusov |
| `*_trials.csv` | Izid vsakega preizkusa in razlog za morebitno napako |
| `*_samples.csv` | Posamezni odčitki pri preverjanju zaporedij in ohranjanja spomina |
| `*_boolean.csv`, `*_reachable.json` | Prehodi in dosegljiva stanja za obe vezji z D flip-flopi |
| `periods.csv` | Izmerjene periode ure v sekundah |
| `kinetics.png` | Delež uspešnih preizkusov pri spreminjanju kinetičnih parametrov |

## 3. Zagon genetskega algoritma

Poskus, iz katerega smo izbrali model `evolved_detector.ant`, ponovimo z naslednjim ukazom.

```bash
python -m src.genetic_algorithm --mode seeded --seed 21002 --fitness original --panel-size 20 --workers 6
```

Če želimo najprej preveriti zagon na dveh generacijah, uporabimo `--limit 2 --out runs/demo`. Začetna populacija je generacija 0. Z možnostjo `--workers` določimo število vzporednih procesov. Privzeta vrednost je 4, pri shranjenih poskusih smo uporabili 6.

| Nastavitev | Vrednost |
|---|---:|
| Velikost populacije | 100 |
| Število elitnih kandidatov | 2 |
| Velikost turnirja | 3 |
| Verjetnost križanja para | 0,8 |
| Verjetnost mutacije posameznega potomca | 0,2 |
| Največje število ocenjenih populacij (`--limit`) | 100 |
| Število zaporednih generacij brez izboljšanja za ustavitev (`--patience`) | 15 |

Vsakega kandidata preverimo na 15 prehodih. Pri vsaj 12 pravilnih prehodih izvedemo še 20 preizkusov robustnosti. Za vsako kombinacijo zaporedja (AB ali BA) in odstopanja (±10 % ali ±20 %) izvedemo pet preizkusov. Vsi kandidati dobijo enake relativne spremembe parametrov, določene s semenom `21037`.

Skripta rezultate shrani v `runs/seeded_21002_original_20/`. V datoteki `run.json` najdemo nastavitve zagona in oceno najboljšega kandidata, v `generations.csv` pa rezultate po generacijah. Za vsako generacijo dobimo še datoteko `leader_<generacija>.json` z genomom najboljšega kandidata. Graf poteka optimizacije je v `progress.png`.

Za preverjanje najboljšega vezja iz tega zagona uporabimo naslednji ukaz. Datoteki `best.ant` in `best.json` morata biti v isti mapi.

```bash
python -m src.validation --candidate runs/seeded_21002_original_20/best.ant --out runs/seeded_21002_original_20/validation
```

## 4. Ponovitev vseh poskusov

Za vsako od petih kombinacij načina in kriterijske funkcije uporabimo semena od `21002` do `21006`. Seme `--seed` določa naključne izbire GA. Pri načinu `unseeded` vseh 100 genomov ustvarimo naključno. Pri drugih treh načinih v začetno populacijo vključimo tudi ročno zasnovano vezje in 14 njegovih mutiranih različic.

| Način (`--mode`) | Kriterijska funkcija (`--fitness`) | Kaj spreminjamo |
|---|---|---|
| `seeded` | `original` | Topologijo in parametre |
| `parameter-only` | `original` | Samo parametre |
| `topology-only` | `original` | Samo topologijo |
| `unseeded` | `original` | Topologijo in parametre |
| `unseeded` | `v1` | Topologijo in parametre, pri ocenjevanju upoštevamo tudi delno pravilnost |

V terminalu Bash lahko vseh 25 zagonov in preverjanje njihovih najboljših vezij izvedemo z naslednjo zanko. Na Windows lahko uporabimo Bash v WSL in v njem izvedemo namestitev za Linux iz 1. razdelka. Vsak zagon traja več minut.

```bash
for seed in {21002..21006}; do
  for mode in seeded parameter-only topology-only unseeded; do
    for fitness in original v1; do
      if [[ "$fitness" == v1 && "$mode" != unseeded ]]; then continue; fi
      folder="runs/${mode}_${seed}_${fitness}_20"
      python -m src.genetic_algorithm --mode "$mode" --seed "$seed" --fitness "$fitness" --panel-size 20 --workers 6 || exit 1
      python -m src.validation --candidate "$folder/best.ant" --out "$folder/validation" || exit 1
    done
  done
done
```

### Primerjava 20 in 100 preizkusov robustnosti

Pri načinu `parameter-only` smo za vseh pet semen primerjali izbiro najboljšega kandidata iz iste začetne populacije. Z možnostjo `--limit 1` ocenimo samo generacijo 0. V večjem naboru prvih 20 preizkusov ostane enakih, dodamo pa štiri skupine po 20 s semeni od `21038` do `21041`.

Naslednja zanka za vsako seme oceni začetno populacijo z obema velikostma nabora in preveri izbrani vezji. Če smo že izvedli vse zagone iz prejšnjega razdelka, lahko v zanki uporabimo samo `for size in 100; do`. V vseh petih shranjenih zagonih z 20 preizkusi je zmagal kandidat iz generacije 0.

```bash
for seed in {21002..21006}; do
  for size in 20 100; do
    folder="runs/panel_${seed}_${size}"
    python -m src.genetic_algorithm --mode parameter-only --seed "$seed" --panel-size "$size" --limit 1 --workers 6 --out "$folder" || exit 1
    python -m src.validation --candidate "$folder/best.ant" --out "$folder/validation" || exit 1
  done
done
```

V `generations.csv` primerjamo stolpca `best_index` (indeks izbranega kandidata od 0 naprej) in `tied_for_first` (število kandidatov z najvišjo oceno). V `validation/summary.csv` za model `best` seštejemo uspešne preizkuse v vrsticah `kinetic 0.05`, `kinetic 0.1`, `kinetic 0.2` in `kinetic 0.3`.

## 5. Pričakovani rezultati

Rezultate iz `runs/validation/summary.csv` primerjamo s shranjeno tabelo [validation.csv](results/tables/validation.csv). Stolpec `passed` prikazuje število uspešnih preizkusov.

| Preizkus | DNK | Ročno vezje | Vezje iz GA |
|---|---:|---:|---:|
| Zaporedja | 195/195 | 195/195 | 195/195 |
| Ohranjanje spomina | 5/5 | 5/5 | 5/5 |
| Amplituda | 54/62 | 30/62 | 39/62 |
| Trajanje pulzov | 12/18 | 10/18 | 10/18 |
| Časovni zamik | 122/122 | 32/122 | 36/122 |
| Hitrost ure | – | 12/18 | 12/18 |
| Kinetični parametri | 800/800 | 631/800 | 759/800 |

Obe vezji z D flip-flopi pravilno obdelata AB in BA pri vseh preizkušenih hitrostih do 1,5×. Pri 2×, 3× in 4× sta neuspešni pri obeh zaporedjih. Izmerjene periode so v [clock_periods.csv](results/tables/clock_periods.csv).

Pri zagonu `seeded` s semenom `21002` pričakujemo 28 ocenjenih populacij. Najboljši kandidat je v generaciji 12 dosegel 15/15 pravilnih prehodov in 20/20 uspešnih preizkusov robustnosti. Potek zagona je v [evolution.csv](results/tables/evolution.csv) in na [grafu optimizacije](results/plots/evolution.png).

V [experiments.csv](results/tables/experiments.csv) je po ena vrstica za vsak od 25 zagonov. Pri povsem naključni inicializaciji noben od desetih zagonov ni dosegel vseh 15 pravilnih prehodov. Prazno polje `screen_20` pomeni, da kandidat med optimizacijo ni dosegel praga 12 prehodov. Stolpec `kinetic_800` vsebuje rezultat naknadnega preverjanja najboljšega kandidata.

V [panel_check.csv](results/tables/panel_check.csv) primerjamo izbiro pri 20 in 100 preizkusih. Skupno število kandidatov na prvem mestu v petih začetnih populacijah se je zmanjšalo s 24 na 8. Povprečni delež uspešnih preizkusov pri naknadnem preverjanju se je povečal s 95,40 % na 95,85 %.

Čas izvajanja je odvisen od računalnika. Pri posameznih simulacijah lahko numerični reševalnik izpiše napako `CVODE Error`. Skripti tak preizkus štejeta kot neuspešen in nadaljujeta z naslednjim. Število teh napak najdemo v `solver_errors_total` v datoteki `run.json` oziroma v stolpcu `solver_errors` v `summary.csv`.
