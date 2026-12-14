# Plán závěrečného měření

Předem stanovený postup závěrečného měření a jeho vyhodnocení. Dokument vzniká
před měřením a po jeho zahájení se nemění; případná odchylka se zapíše do
kapitoly Odchylky s datem a důvodem. Slouží jako doklad, že metoda nebyla
přizpůsobena výsledkům.

Podmínky jednoho běhu popisuje docs/measurement-protocol.md, pilotní data
a jejich zpracování data/pilot/ a analysis/.

Stav: **zafixováno 9. 10. 2026.** Všechny otevřené body jsou uzavřené. Další změny se zapisují pouze do kapitoly Odchylky.

## Otevřené body před zafixováním

| | Bod | Kdo | Podmínka uzavření |
|---|---|---|---|
| O1 | Režie vzorkování CPU při 1000 ms | animbench | **změřeno 9. 10. 2026**, výsledek a jeho důsledky v kapitole Odchylky (D1–D3) |
| O2 | Časy přechodu u View Transitions | animbench-lab | **uzavřeno 9. 10. 2026**: metadata nesou `oneShot.prepareMs` a `oneShot.playMs` |
| O3 | Ustálené okno u View Transitions | animbench-lab | **uzavřeno 9. 10. 2026**: okno vede od připravenosti po dokončení přechodu, běh končí až s přechodem |
| O4 | Ověření ekvivalence | animbench-lab | **uzavřeno 9. 10. 2026**: všech 10 dvojic ekvivalentních; zopakovat, pokud se sestavení změní |
| O5 | Rozhodnutí o oddělení měření CPU od měření snímků | autor | **uzavřeno 9. 10. 2026**: varianta 2, viz D3 |

## Zařízení a prostředí

První fáze probíhá na stroji, na kterém vznikl pilot: MacBook Air M3, 16 GB,
pasivní chlazení, vestavěný displej 60 Hz (viz D12). Každé zařízení se měří na
svém vlastním displeji, bez externího monitoru. Ostatní zařízení následují
stejným plánem, s redukcemi uvedenými v protokolu (iPhone ručně, Android bez
času procesů vykreslování a grafické karty).

- aplikace servírovaná přes `pnpm preview` z čerstvého sestavení na portu 4173,
  spuštěném s `--strictPort`
- viditelné okno prohlížeče 1280 × 720, nezakryté, ostatní aplikace zavřené
- hardwarová akcelerace ověřená přes SystemInfo.getInfo před zahájením
- zařízení připojené k napájení, stav napájení zapsaný ke každému běhu

## Matice

Hlavní matice:

| | |
|---|---|
| Techniky | raf, css-transition, css-keyframes, waapi, gsap, motion |
| Scény | grid, composite |
| Složitost | 100, 500, 2000 prvků |
| Šířka ustáleného okna | 10 s pro 100 prvků, 20 s pro 500 a 2000 prvků |
| Seed | 42 |

Práh počtu prvků (VO5):

| | |
|---|---|
| Techniky | raf, css-transition, css-keyframes, waapi |
| Scéna | grid |
| Složitost | 50, 100, 250, 500, 800, 1200, 1500, 2000 prvků |
| Šířka ustáleného okna | 20 s |

Tři úrovně hlavní matice na určení prahu nestačí. Sweep hledá nejvyšší počet
prvků, při kterém technika drží podíl dosažené a dosažitelné frekvence alespoň
0,9. Menší podmnožina technik drží počet běhů v rozumných mezích: referenční
requestAnimationFrame, technika, která v pilotu propadala, a dvě nativní
techniky. Knihovny GSAP a Motion se v pilotu od reference nelišily.

Zvláštní režim a doplňkové srovnání:

| Technika | Scény | Složitost |
|---|---|---|
| scroll-driven | parallax | 100, 500, 2000 |
| view-transition | grid, composite | 50, 100, 200; `duration=1000`, bez parametru `window` |
| lottie | grid, composite | 100, 500, 2000 |
| react-motion (react.html) | grid | 100, 500, 2000 |

## Průběh

| | |
|---|---|
| Opakování | 10 platných běhů na kombinaci |
| Rozehřívací běh | 1 na kombinaci, zahazuje se |
| Pořadí | náhodné, seed dávky zapsaný v konfiguraci |
| Prodleva mezi běhy | 15 s |
| Vzorkování CPU | jen v samostatné dávce pro VO1, `cpuSampleIntervalMs: 1000`; dávky pro snímky bez vzorkování |
| Časové limity | 30 s do připravenosti, 300 s na běh |
| Výstup | `animbench-lab/data/final/` |

Odhad délky na jednom zařízení, včetně rozehřívacích běhů a prodlev:

| Blok | Běhů | Doba |
|---|---:|---:|
| hlavní matice, snímky (bez vzorkování) | 396 | 4,4 h |
| hlavní matice, vytížení CPU (VO1) | 396 | 4,4 h |
| scroll-driven | 33 | 0,4 h |
| View Transitions | 66 | 0,5 h |
| Lottie | 66 | 0,7 h |
| React Motion | 33 | 0,4 h |
| práh počtu prvků (VO5) | 352 | 4,1 h |
| ověření režie CPU (O1) | 44 | 0,6 h |
| doplňkový blok na baterii (D5) | 66 | 1,0 h |
| **celkem** | **1452** | **16,4 h** |

Hlavní matice se může spustit samostatně jako první blok; zbytek lze měřit
v dalších dávkách se stejnou konfigurací prostředí.

Každý blok se ukládá do vlastní podsložky `data/final/<blok>/` a analyzuje se
samostatně. Bloky sdílejí některé kombinace (sweep a hlavní matice), dávky se
vzorkováním CPU a bez něj se nesmějí slučovat. Analýza běh se smíšeným
vzorkováním odmítne.

## Zahození běhu

Běh se zahazuje a zapisuje i s důvodem, pokud:

- přetekla vyrovnávací paměť sondy (`overflowed`)
- stránka místo výsledku vrátila `__benchError`
- klidové měření vrátilo frekvenci, která se od očekávané liší o více než 10 %
- akcelerace nebyla dostupná
- v ustáleném okně je méně než 100 snímků (všechny bloky kromě View
  Transitions, jejichž krátký přechod tolik snímků mít nemůže)

Zahozený běh se nenahrazuje dodatečně v jiném pořadí. Pokud by kombinace měla
méně než osm platných běhů, uvádí se v práci samostatně.

## Vyhodnocení

Metriky se počítají z razítek v ustáleném okně skriptem analysis/analyze.py.

Primární metriky: podíl dosažené a dosažitelné frekvence (refresh ratio), podíl
snímků nad rozpočtem a první percentil snímkové frekvence. Medián rozestupu se
uvádí jen doplňkově, protože u techniky, která vynechává snímky, přeskakuje mezi
16,7 a 33,3 ms. Pro VO1 se uvádí podíl času, kdy je hlavní vlákno zaneprázdněné,
a čas procesu grafické karty.

| | |
|---|---|
| Srovnání všech technik | Kruskalův–Wallisův test pro každou kombinaci scény a složitosti |
| Srovnání dvojic | Mannův–Whitneyho test, asymptotický s korekcí na shody a spojitost |
| Mnohonásobné srovnávání | Holmova korekce přes 15 dvojic jedné kombinace scény, složitosti a metriky |
| Citlivost | Holmova korekce přes všechny dvojice analýzy najednou |
| Velikost účinku | epsilon na druhou pro celý test, Cliffovo delta pro dvojice |
| Rovnocennost | Hodgesův–Lehmannův posun, rovnocenné při 90% intervalu uvnitř meze |
| Hladina významnosti | 0,05 |

Dvojice se považuje za odlišnou, pokud je významný Kruskalův–Wallisův test
i Holmem upravený test dvojice. Za rovnocennou, pokud splní kritérium
rovnocennosti. Dvojice, která nesplní ani jedno, se popisuje jako
nerozhodnutelná, nikoli jako shodná.

Shapirův–Wilkův test se uvádí, ale volba testů na něm nezávisí.

View Transitions se vyhodnocují zvlášť: doba přípravy přechodu
(`oneShot.prepareMs`), délka přechodu (`oneShot.playMs`), podíl snímků nad
rozpočtem a nejdelší snímek během přechodu. Ustálené okno vede od připravenosti
po dokončení přechodu, takže příprava se do snímkových metrik nezapočítává.

Vytížení CPU (VO1) se vyhodnocuje z dávky se vzorkováním stejnými testy jako
snímky. Snímkové metriky se počítají výhradně z dávek bez vzorkování.

## Mez rovnocennosti

Navržená mez je **0,02 podílu dosažené a dosažitelné frekvence**, tedy přibližně
1,2 snímku za sekundu při 60 Hz, méně než jeden vynechaný snímek za sekundu.

Mez musí ležet nad vlivem měřicí vrstvy, jinak by test rovnocennosti hodnotil
nástroj, nikoli techniku. Režie vzorkování CPU byla zatím změřena jen při
intervalech 500 a 100 ms a jen na technice na hranici výkonu (css-transition při
2000 prvcích), s 95% intervalem rozdílu [−0,026; +0,013] při 500 ms. U technik
na stropu displeje má hlavní vlákno rezervu a režie se nemusí projevit, takže
by mohla působit nerovnoměrně.

Proto se před zafixováním (O1) změří při intervalu 1000 ms:

- techniky raf a css-transition, scéna grid, 2000 prvků
- deset běhů se vzorkováním a deset bez něj, v náhodném pořadí

Rozhodnutí podle výsledku, stanovené předem:

| Výsledek | Mez |
|---|---|
| 95% interval rozdílu u obou technik leží uvnitř ±0,01 | 0,02 |
| interval u některé techniky přesahuje ±0,01 | dvojnásobek nejvzdálenější hranice intervalu, zaokrouhlený nahoru na setiny |

Závěr o rovnocennosti se v práci uvádí spolu s použitou mezí a s výsledkem
ověření režie.

## Odchylky

**D1, 9. 10. 2026: spánek stroje během O1.** Měření běželo bez blokování
spánku a stroj usnul mezi 8:54 a 9:31 (doloženo v `pmset -g log`). Běhy č. 28
až 30 překročily časový limit a byly zahozeny. Běh č. 31 proběhl při probouzení,
displej na dvě sekundy zhasl. Nástroj od té doby blokuje spánek
po celou dobu dávky sám a ke každému běhu zapisuje `environment.keepAwake`
a stav napájení před i po běhu (`environment.power`).

**D2, 9. 10. 2026: pravidlo pro mez nešlo splnit.** Pravidlo „interval rozdílu
uvnitř ±0,01" bylo stanoveno bez ohledu na šum mezi opakováními. Při směrodatné
odchylce kolem 0,013 a deseti bězích na variantu má interval šířku přibližně
±0,012 už bez jakékoli režie, takže u css-transition podmínka splnitelná nebyla.
Výsledek O1:

| Technika | Posun (se vzorkováním − bez) | 95% interval | Mez podle pravidla |
|---|---:|---|---:|
| raf | 0,000 | [−0,002; 0,000] | — |
| css-transition | −0,008 | [−0,026; +0,005] | 0,06 |
| css-transition bez běhu č. 31 | −0,005 | [−0,022; +0,006] | 0,05 |

Bodový odhad režie je malý a odpovídá měření při 500 ms. U techniky na stropu
displeje se neprojevil vůbec, u techniky na hranici výkonu ano. Režie tedy
nepůsobí na všechny techniky stejně, a právě takové nerovnoměrné působení by
zkreslilo srovnání.

**D3, 9. 10. 2026: oddělení měření CPU od měření snímků. Rozhodnuto.**
Snímková frekvence se měří v bězích bez vzorkování CPU, vytížení CPU
v samostatných bězích se stejnou maticí. Měřicí vrstva tak do srovnání technik
nevstupuje vůbec a mez rovnocennosti 0,02 se zdůvodňuje vnímáním (méně než jeden
vynechaný snímek za sekundu při 60 Hz), nikoli režií nástroje. Cena: hlavní
matice se měří dvakrát, přibližně o 4,4 h navíc. Rozhodnutí podpořilo i to, že
vliv vzorkování v O1 nebyl rovnoměrný (u raf nulový, u css-transition −0,008).
Nástroj zapisuje interval vzorkování ke každému běhu a je součástí klíče
skupiny, takže se dávky se vzorkováním a bez něj nikdy nezprůměrují dohromady.

**D4, 10. 10. 2026: doplnění parametrů, které plán neuváděl.** Zjištěno při
přípravě konfigurací.

Šířka okna u zvláštního režimu a doplňkového srovnání:

- Lottie a React Motion: stejně jako hlavní matice, 10 s pro 100 prvků a 20 s
  pro 500 a 2000 prvků. React Motion se porovnává s vanilla Motion z hlavní
  matice, takže musí mít shodné okno.
- Scroll-driven: 20 s pro všechny složitosti, jako v pilotu. Vzdálenost posunu je
  pevná, takže délka určuje rychlost posunu. Odlišná délka podle složitosti by
  měnila rychlost a tím i zátěž.

Uplatnění pravidel zahození: nástroj je uplatňuje přímo při měření
a zapisuje důvod (`expectedRefreshRateHz` s tolerancí 10 %
a `minFramesInWindow: 100`). Pravidlo počtu snímků platí pro všechny bloky
kromě View Transitions, jejichž přechod trvá zhruba sekundu a sto snímků mít
nemůže. Analýza je kontroluje znovu jako pojistku se stejným rozsahem a případné
vyřazení zapíše do `excluded.csv`. (Upřesněno týž den před zahájením měření:
původní znění omezovalo pravidlo na hlavní matici a sweep, kdežto analýza ho
uplatňovala na všechny bloky s časovým oknem.)

Očekávaná obnovovací frekvence se zadává podle zařízení, pro měřicí Mac 60 Hz.
U displejů s adaptivní frekvencí se kontrola nevynucuje: v klidu může displej
frekvenci snížit, takže klidové měření by se od jmenovité hodnoty lišilo
a pravidlo by zahodilo všechny běhy. U takových zařízení se klidová frekvence
pouze zaznamenává ke každému běhu, jak stanoví protokol, a v práci se uvádí
rozsah naměřených hodnot.

**D5, 10. 10. 2026: doplňkový blok měření na baterii.** Doplněno před
zahájením měření na přání autora: zjistit, zda a jak se výsledky liší při
napájení z baterie. Blok je doplňkový a do hlavní statistiky nevstupuje.

| | |
|---|---|
| Techniky | raf, css-transition, css-keyframes, waapi, gsap, motion |
| Scéna | grid |
| Složitost | 2000 prvků, okno 20 s |
| Opakování | 10 platných běhů a 1 rozehřívací na techniku, náhodné pořadí |
| Rozsah | 66 běhů, přibližně 57 minut |
| Výstup | `data/final/battery/` |

Složitost 2000 byla zvolena proto, že při 100 a 500 prvcích dosahovaly všechny
techniky v pilotu stropu displeje a vliv napájení by se tam neprojevil. Celá
hlavní matice by se do jednoho vybití mezi 100 a 80 % nevešla.

Podmínky: stejný stroj a stejný displej jako v bloku `main-frames`, nabití mezi
80 a 100 % (nástroj dávku pod 80 % sám ukončí), mezi sezeními dobíjení, Režim
nízké spotřeby vypnutý a zapsaný ke každému běhu. Nástroj vynucuje zdroj
napájení: `requirePowerSource: "ac"` pro všechny ostatní bloky,
`"battery"` pro tento.

Srovnání: s toutéž podmnožinou bloku `main-frames` (grid, 2000 prvků).
Pro každou techniku Mannův–Whitneyho test mezi napájením ze sítě a z baterie
s Holmovou korekcí přes šest technik, Hodgesův–Lehmannův posun s 95% intervalem
a test rovnocennosti s mezí 0,02. Hlavní otázkou je, zda se pořadí technik
a propad CSS přechodů na baterii zachovají.

Omezení: bloky v síti a na baterii neběží současně, takže mohou nést i vliv
odlišné doby měření, například teploty místnosti. Uvádí se jako omezení
srovnání.

**D6, 10. 10. 2026: vynucení zdroje napájení v zafixovaných blocích.** Plán
požadoval napájení ze sítě jen slovně („zařízení připojené k napájení"). Do
konfigurací všech sedmi původních bloků bylo doplněno `requirePowerSource:
"ac"`, takže nástroj běh na baterii odmítne spustit a vytažení nabíječky
uprostřed běhu vede k zahození běhu s důvodem `power-changed` a k ukončení
dávky. Změna nemění matici, počty běhů ani vyhodnocení; slovní pravidlo pouze
převádí na kontrolu. Provedeno před zahájením měření.

**D7, 10. 10. 2026: doplnění vytížení grafické karty k VO1.** Zadání práce
uvádí vytížení CPU/GPU, plán však grafickou kartu pokrýval jen nepřímo, časem
procesoru stráveným v procesu grafické karty prohlížeče. Prohlížeč vytížení
grafické karty nevystavuje, nástroj ho proto čte z operačního systému: na macOS
přes ioreg za celou grafiku (bez administrátorských práv), na Windows
z výkonnostních čítačů jen za proces grafické karty prohlížeče. Na Linuxu
a Androidu údaj není dostupný a v datech chybí, nezapisuje se jako nula.

Měří se automaticky v blocích se vzorkováním CPU na počítači, tedy jen
v `main-cpu`. Konfigurace, matice, počty běhů ani snímkové metriky se nemění.
V datech je `cpuSamples[].gpuUtilization`, v souhrnném CSV `gpuBusyRatio_mean`
a ke každému běhu `environment.gpuUsageScope` (`system` nebo
`browser-gpu-process`).

Vyhodnocení VO1 se rozšiřuje: vedle podílu času, kdy je hlavní vlákno
zaneprázdněné, a času procesu grafické karty se uvádí i průměrné vytížení
grafické karty v ustáleném okně, stejnými testy jako ostatní metriky VO1.
Srovnává se jen mezi technikami na jednom zařízení. Hodnoty s různým rozsahem
(`gpuUsageScope`) se nesdružují ani nesrovnávají, protože na macOS číslo
zahrnuje i plochu a ostatní aplikace, kdežto na Windows jen prohlížeč.

Omezení: na macOS je metrika hrubší, celosystémová. V ověřovacím testu se
stabilní techniky držely na 10–15 % a jeden běh CSS přechodů vyskočil na 25 %.
Rozdíly v řádu jednotek procent proto nelze vykládat jako vliv techniky bez
podpory testu. Doplněno před zahájením měření.

**D8, 10. 10. 2026: klidové vytížení grafické karty jen jako kontrola.**
Nástroj v bloku `main-cpu` před každým během, mezi `__benchReady` a startem,
přečte tři vzorky vytížení grafické karty po sekundě a uloží jejich medián
(`gpuIdleUtilization`, v CSV `gpuIdleRatio_mean`, rozdíl během a klidu
`gpuExtraRatio_mean`). Prodlouží to blok zhruba o 3 s na běh, asi o 20 minut
celkem. Snímkové bloky se nemění.

Ověřovací test (composite, 2000 prvků, 3 běhy na techniku) ukázal, že klid sám
kolísá mezi 0 a 15 %. Odečet klidu rozptyl nezmenšil, ale zvýšil, u raf
a css-keyframes zhruba dvojnásobně, a dával i záporné hodnoty. Klid se čte hned
po stavbě scény, kdy grafika ještě dokončuje nahrávání, takže nepopisuje klidový
stav stroje.

Rozhodnutí:

- Hlavní metrikou vytížení grafické karty pro VO1 zůstává `gpuBusyRatio`
  (podíl 0–1, průměr vzorků v ustáleném okně), jak stanovuje D7.
  `gpuExtraRatio` se nevyhodnocuje.
- Klidová hodnota slouží ke kontrole zátěže stroje. Citlivostní analýza VO1
  zopakuje testy bez běhů, jejichž klidová hodnota leží nad horní Tukeyho
  hranicí (horní kvartil + 1,5 × mezikvartilové rozpětí klidových hodnot
  všech běhů bloku na jednom zařízení). Pravidlo je stanovené před měřením;
  pokud citlivostní analýza změní závěr některého srovnání, uvádí se to.
- Delší měření klidu po ustálení scény (2 s čekání, 10 vzorků) se nezavádí:
  prodloužilo by blok o více než hodinu bez doložené výhody.

Doplněno před zahájením měření.

**D9, 4. 12. 2026: doplňkový blok animace přes left a top.** Doplněno před
zahájením měření na přání autora: empiricky doložit, proč hlavní matice animuje
jen transform a opacity. Technika `raf-left-top` je referenční smyčka
requestAnimationFrame, která místo transform zapisuje left a top. Prvek dostane
`position: relative`, takže scéna v čase nula vypadá stejně. Ovladač, časování
i dráha jsou shodné s referencí, liší se jen animovaná vlastnost, takže rozdíl
proti raf je cena této vlastnosti. Do hlavní matice nepatří, protože porušuje
pravidlo animovat jen transform a opacity. Kontrola shody ji ověřuje proti
referenci; vzorkovač nově přičítá left a top k posunu z matice transformace.

| | |
|---|---|
| Technika | raf-left-top |
| Scéna | grid; composite potřebuje scale a rotate, pro které vlastnost rozvržení neexistuje |
| Složitost | 100, 500, 2000 prvků, okna jako hlavní matice |
| Opakování | 10 platných a 1 rozehřívací běh na kombinaci, náhodné pořadí |
| Bloky | `left-top` (snímky, bez vzorkování), `left-top-cpu` (VO1, vzorkování 1000 ms) |
| Rozsah | 2 × 33 běhů, přibližně 0,8 h |

Srovnání: s raf ze stejné scény a složitosti v `main-frames`, resp. `main-cpu`.
Pro každou složitost Mannův–Whitneyho test s Holmovou korekcí přes tři
složitosti, Hodgesův–Lehmannův posun a test rovnocennosti s mezí 0,02, stejně
jako u React Motion proti Motion.

Omezení: scéna dává prvkům `will-change: transform`, takže každý má vlastní
vrstvu a posun přes left a top ho nepřekresluje, jen přepočítá rozvržení.
Ověřovací záznam (grid, 2000 prvků) ukázal rozvržení přibližně 1 ms na snímek
a žádné překreslení. Blok tedy měří cenu rozvržení, nikoli překreslení. Varianta
bez vlastní vrstvy by měnila dvě věci najednou a scéna musí zůstat pro všechny
techniky stejná. Orientačně: i bez vlastní vrstvy držel záznam při 2000 prvcích
na měřicím Macu 60 snímků za sekundu. Očekávaný rozdíl je proto spíš ve
vytížení hlavního vlákna než ve snímkové frekvenci.

Ověření ekvivalence (O4) bylo kvůli změně sestavení zopakováno týž den na
`pnpm preview`: všech 11 dvojic ekvivalentních, nejvyšší odchylka po odečtení
zpoždění 1,16 px (gsap, composite) při toleranci 2 px.

**D10, 4. 12. 2026: sonda neměří snímky kompozitoru.** Zjištěno záznamem
výkonu Chromu (trace) na sestavení z `pnpm preview`, grid, 2000 prvků, okno
8 s, kategorie `benchmark` a `disabled-by-default-devtools.timeline.frame`.
Skripty a výstup jsou v `analysis/compositor-check/`.

| Technika | Sonda, snímků/s | Podíl podle sondy | Prezentováno na displej, snímků/s | Z toho bez aktualizace hlavního vlákna |
|---|---:|---:|---:|---:|
| raf | 60,0 | 1,000 | 60,0 | 0 z 480 |
| css-transition | 41,0 | 0,683 | 60,0 | 152 z 480 |
| css-keyframes | 60,0 | 1,000 | 60,0 | 0 z 480 |
| waapi | 60,0 | 1,000 | 60,0 | 0 z 480 |

Sonda počítá volání requestAnimationFrame v hlavním vlákně. Techniky, které
animaci předají kompozitoru (CSS přechody, CSS klíčové snímky, WAAPI, také
scroll-driven a View Transitions), posouvají obraz i ve snímcích, kdy hlavní
vlákno nestihne. U CSS přechodů běžely všechny prezentované snímky s animací
kompozitoru. Propad CSS přechodů při 2000 prvcích z pilotu je tedy propad
hlavního vlákna, které obsluhuje časovač pro každý úsek a přepočet stylů při
startu přechodů. Viditelné trhání to není: displej dostával 60 snímků za
sekundu. Zpozdit se může jen začátek dalšího úseku u jednotlivých prvků.
U technik řízených skriptem (raf, GSAP, Motion) se oba údaje shodují, protože
bez hlavního vlákna se obraz nezmění.

Hlavní metrika plynulosti by tak u poloviny technik měřila něco jiného než to,
co uživatel vidí. Rozhodnutí:

- Plynulost se hodnotí ze snímků prezentovaných kompozitorem. Nástroj během
  snímkových běhů zaznamená trace v uvedených kategoriích a ke každému běhu
  uloží časy prezentovaných snímků v ustáleném okně a jejich stav. Podíl
  dosažené a dosažitelné frekvence, podíl snímků nad rozpočtem a první
  percentil se počítají z nich.
- Údaj sondy zůstává jako doplňková metrika: snímková frekvence hlavního
  vlákna, tedy kolik mu zbývá na další práci stránky.
- Před blokem `main-frames` se ověří režie záznamu stejně jako v O1:
  css-transition a raf, grid, 2000 prvků, 10 běhů se záznamem a 10 bez něj.
  Orientačně: css-transition se záznamem 0,683, v pilotu bez něj 0,669.
- Blok `main-cpu` se nemění a může běžet hned, VO1 se ze sondy nepočítá.
  Snímkové bloky čekají na úpravu nástroje.
- Safari na iPhonu trace nevystavuje, tam zůstává jen sonda. V práci se to
  uvádí jako omezení. Android trace přes protokol DevTools umožňuje.

Než se ze stavů snímků udělá metrika, je třeba vysvětlit stav
`STATE_NO_UPDATE_DESIRED` u CSS klíčových snímků (76 z 480 snímků)
a u WAAPI (14 z 480), přestože displej dostával 60 snímků za sekundu.

*Doplnění D10 týž den, po úpravě nástroje.* Ke stejnému snímku displeje
(`frame_sequence`) zapisuje Chrome dva záznamy PipelineReporter: běžný, který
čeká na hlavní vlákno, a rozdvojený (FORKED), který nese aktualizaci
kompozitoru a prezentuje dřív. Rozdvojené záznamy se proto nevyřazují, ale
skládají podle `frame_sequence`. Stav `STATE_NO_UPDATE_DESIRED` u CSS klíčových
snímků a WAAPI je běžný záznam, jehož rozdvojené dvojče snímek prezentovalo.
Snímek posunul obraz, když je některý z jeho záznamů `PRESENTED_ALL`, nebo
`PRESENTED_PARTIAL` s animací kompozitoru. Ostatní snímky jsou zastaralé
(prezentované zčásti bez animace kompozitoru, displej ukázal starou polohu),
zahozené, nebo bez aktualizace. Bez zpomalení se počet snímků, které posunuly
obraz, shodoval s počtem výměn obrazu (`Graphics.Pipeline.DrawAndSwap`) u všech
čtyř technik.

Snímkové metriky kompozitoru se počítají ze stejných vzorců jako u sondy,
z časů vsync snímků, které posunuly obraz, v ustáleném okně. V datech nesou
předponu `moved` (`movedRefreshRatio`, `movedFramesOverBudgetRatio`,
`movedP1Fps` a další). Metriky sondy si ponechávají dosavadní jména a v práci
se uvádějí jako snímky hlavního vlákna. Zastaralé, zahozené snímky a snímky bez
aktualizace se do metrik nepočítají. V ustáleném okně se pohybují všechny
prvky, takže takový snímek znamená, že obraz stál. Projeví se jako delší
rozestup a jejich počty se ukládají zvlášť (`staleFrames`, `droppedFrames`,
`noUpdateFrames`).

Negativní kontrola: procesor zpomalený čtyřikrát
(`Emulation.setCPUThrottlingRate`), grid, 2000 prvků, okno 8 s, jeden běh na
techniku. Technika řízená skriptem musí na displeji klesnout spolu se sondou,
kompozitorové techniky ne.

| Technika | Sonda, snímků/s | Displej, snímků/s |
|---|---:|---:|
| raf | 26,93 | 26,93 |
| css-transition | 11,24 | 60,00 |
| css-keyframes | 21,92 | 60,01 |
| waapi | 26,11 | 60,00 |

U raf posunulo obraz 216 snímků, 29 bylo zastaralých a 246 zahozených. Displej
vyměnil obraz 215krát, zastaralé snímky tedy k výměně nevedly. Kontrola prošla.

Režie záznamu se ověří blokem `d10-trace-overhead`: raf a css-transition, grid,
2000 prvků, okno 20 s, 10 běhů se záznamem a 10 bez něj v jedné dávce
v náhodném pořadí, rozehřívací běh pro každou variantu. Srovnává se podíl
frekvence podle sondy, Hodgesův–Lehmannův posun s 95% intervalem pro každou
techniku zvlášť. Pravidlo stanovené předem:

- Interval u obou technik leží uvnitř ±0,02: záznam se ve snímkových blocích
  použije bez úprav.
- Jinak: snímkové metriky se berou jen z kompozitoru a metriky sondy se uvádějí
  z bloku `main-cpu`, bez záznamu. Ten nese režii vzorkování CPU (D2, −0,008
  u css-transition), což se uvádí. Režie záznamu se zapíše jako další odchylka.

*Výsledek, 4. 12. 2026.* Blok proběhl na vestavěném displeji (D12) s animbench
0.2.0, dávka `d325f35c`, 40 platných běhů, žádný zahozený. Podíl frekvence podle
sondy, medián se záznamem a bez něj, posun se záznamem minus bez:

| Technika | Se záznamem | Bez záznamu | Posun | 95% interval |
|---|---:|---:|---:|---|
| raf | 1,0000 | 1,0000 | 0,0000 | 0,0000 až 0,0000 |
| css-transition | 0,7679 | 0,7668 | +0,0007 | −0,0069 až +0,0117 |

Oba intervaly leží uvnitř ±0,02, záznam se tedy ve snímkových blocích použije
bez úprav. Kompozitor u css-transition současně ukázal 59,8 snímku/s
(podíl 0,997, v průměru 3,6 zahozeného snímku z 1200).

Záznam je zapnutý (`timing.traceFrames`) ve všech snímkových blocích: main-frames,
sweep-vo5, battery, lottie, react-motion, scroll-driven, view-transition
a left-top. V blocích se vzorkováním CPU (main-cpu, left-top-cpu) zapnutý není.

**D11, 4. 12. 2026: zkrácení prahu počtu prvků (VO5).** Rozhodnuto autorem
před zahájením měření. Sweep vynechává úrovně 50, 100 a 250 prvků a měří 500,
800, 1200, 1500 a 2000. V pilotu držely všechny čtyři techniky sweepu strop
displeje ještě při 500 prvcích, takže nižší úrovně práh určit nemohou. Rozsah
klesá z 352 na 220 běhů, přibližně z 4,1 na 2,6 h. Pravidlo stanovené předem:
pokud některá technika při 500 prvcích klesne pod 0,9, nižší úrovně se doměří
v samostatné dávce se stejnou konfigurací. Platí to pro měřicí Mac. U slabších
zařízení se úrovně volí podle jejich pilotu.

**D12, 4. 12. 2026: měření na vestavěném displeji.** Rozhodnuto autorem před
zahájením závěrečného měření. Všechny bloky běží na vestavěném displeji MacBooku
Air M3 (60 Hz) místo externího displeje, na kterém vznikl pilot. Důvod:
jednotnost napříč zařízeními. Další notebook externí monitor mít nebude, takže
každé zařízení se měří na svém vlastním displeji. Podmínka D5 „stejný displej
jako v bloku `main-frames`“ tím platí beze změny, jen jde o vestavěný displej.

Dopad na srovnatelnost je malý: Playwright vykresluje stránku při pevném okně
1280 × 720 v poměru pixelů 1 i na displeji Retina (protokol, kapitola Rozptyl
u dlouhých běhů), takže prohlížeč kreslí stejný počet pixelů jako v pilotu. Zvětšení
okna na fyzické pixely obstarává systém mimo prohlížeč. Pilot se se závěrečnými
daty přesto srovnává jen orientačně. Skutečný displej zapisuje nástroj ke
každému běhu (`environment.host.display`) a analýza ověří, že je ve všech
blocích stejný.

**D13, 4. 12. 2026: verze měřicího nástroje.** Všechny bloky závěrečného měření,
počínaje `d10-trace-overhead`, se spouštějí vydanou verzí
`npx animbench@0.2.0 batch data/final/<blok>/config.json`, nikoli ze zdrojového
kódu. Verze 0.2.0 připíná Playwright 1.62.1, takže měří vždy stejným
prohlížečem (Chromium 151.0.7922.34). Každý běh nese `toolVersion` a analýza
ověří, že je ve všech blocích stejná. V metodice práce se uvádí „animbench 0.2.0,
Chromium z Playwright 1.62.1“.

**D14, 6. 12. 2026: chyba v dokumentu Lottie, blok změřen znovu.** První měření
bloku `lottie` (5. 12. 2026, dávka v commitu 3982105) je neplatné. Generátor
dokumentu zapisoval vrstvám jen posun z animace, ne výchozí polohu prvku ve
scéně, takže všechny vrstvy ležely na jednom místě u horního okraje, zčásti
mimo obraz. Hlavní vlákno měnilo dokument každý snímek, ale většina změn
neměla viditelný výsledek: Chrome snímek přerušil s důvodem NO_UPDATE a obraz
se měnil jen 14 až 22krát za sekundu, zatímco sonda hlásila 60. Odhalil to
rozpor mezi sondou a záznamem kompozitoru, potvrdil snímek obrazovky.

Oprava: adaptér předá generátoru polohu, velikost a výplň každého prvku ve
stavu před spuštěním a vrstvy jsou seřazené jako prvky v DOM. Obraz v čase
nula se od reference raf liší jen vyhlazením hran (2,5 % pixelů v gridu,
1,6 % v kompozitu, vše na okrajích prvků). Kontrolní záznam po opravě: grid
500 prvků i composite 2000 prvků 60 výměn obrazu za sekundu, žádný přerušený
snímek. Blok `lottie` se měří znovu se stejnou konfigurací. Pilot Lottie
neobsahoval.

Poučení pro metodiku: technika mimo ověření ekvivalence (UNVALIDATED_IDS) nemá
kontrolu, že kreslí stejnou scénu. Snímek obrazovky v čase nula se proto
porovná s referencí u každé takové techniky před jejím měřením. Provedeno týž den:
View Transitions se v gridu i kompozitu při 200 prvcích od raf neliší v žádném
pixelu; scroll-driven nemá na scéně parallax referenci, snímek ukazuje úplnou
scénu se všemi vrstvami.

**D15, 6. 12. 2026: blok na baterii ve dvou sezeních, bez dolní meze 80 %,
a doplňkový blok s Režimem nízké spotřeby.** První sezení bloku `battery`
(dávka 0d42a54c, start 16:31 při 100 %) nástroj ukončil po 63 ze 66 běhů, když
baterie klesla na 79 %. Zátěž 2000 prvků vybíjela baterii zhruba
o 21 procentních bodů za hodinu, takže se celý blok do pásma 80 až 100 %
nevešel. Chybí jeden platný běh raf a dva css-transition; ostatní techniky mají
10 platných běhů.

Dolní mez 80 % z D5 se ruší. Výkon čipu Apple na úrovni nabití nezávisí, dokud
není zapnutý Režim nízké spotřeby, a slabší notebooky s Windows by se do pásma
80 až 100 % s celým blokem nevešly vůbec. Úroveň nabití se dál zaznamenává ke
každému běhu. V konfiguracích zůstává pojistka `minBatteryPercent: 5`, aby se
počítač během dávky nevypnul.

Zbytek bloku `battery` se měří hned, ve vlastní složce `data/final/battery-2/`,
protože nástroj výsledky připisuje a dvě dávky v jednom souboru by se smíchaly.
Konfigurace je shodná s blokem `battery` kromě technik (raf, css-transition)
a počtu opakování (2, plus jeden rozehřívací běh na techniku). Do analýzy
vstupuje u každé techniky prvních 10 platných běhů v časovém pořadí z obou
sezení dohromady; přebytečný druhý běh raf se nepoužije.

Doplňkový blok `battery-lpm` (`data/final/battery-lpm/`): stejná matice jako
`battery` (6 technik, grid, 2000 prvků, 10 platných a 1 rozehřívací běh na
techniku, 66 běhů), na baterii se zapnutým Režimem nízké spotřeby. Otázka:
zda úsporný režim, do kterého uživatel notebooku při nízkém nabití typicky
přejde, mění plynulost a pořadí technik. Na macOS se úsporný režim podle úrovně
nabití sám nezapíná, proto se zapíná ručně a na nabití nezáleží. Na Windows se
Spořič energie ve výchozím nastavení zapíná sám při 20 %; u zařízení s Windows
se proto analogický blok měří se zapnutým spořičem. Nástroj stav Režimu nízké
spotřeby na macOS zapisuje ke každému běhu a analýza ověří, že byl zapnutý ve
všech bězích bloku.

Srovnání `battery-lpm` s `battery` (+ `battery-2`) stejnými testy jako v D5:
Mannův–Whitneyho test s Holmovou korekcí přes šest technik,
Hodgesův–Lehmannův posun s 95% intervalem a test rovnocennosti s mezí 0,02.

Výsledek (6. 12. 2026, předběžný, analýza ho zopakuje). Blok `battery` po
doplnění z `battery-2`: všech šest technik se od napájení ze sítě liší nejvýš
o 0,005 v podílu obnovovací frekvence a všech šest je rovnocenných v mezi 0,02
podle 90% intervalu, jak stanovuje kapitola Vyhodnocení (css-transition: posun
sondy −0,005, 95% interval [−0,020; +0,013]; displej +0,001).
Blok `battery-lpm` (start při 79 %, konec 57 %, Režim nízké spotřeby zapnutý ve
všech 66 bězích): sonda klesla u všech technik (raf 0,92, waapi 0,91, gsap 0,89,
motion 0,83, css-keyframes 0,79, css-transition 0,40). Na displeji si ale
techniky běžící na kompozitoru udržely plnou frekvenci (css-keyframes i waapi
0,998), kdežto techniky řízené hlavním vláknem klesly spolu se sondou (raf 0,92,
gsap 0,89, motion 0,83) a css-transition na 0,80 s 240 zahozenými snímky za běh
(mediány). Úplné výsledky v analysis/output/final/report.md.

Bloky začínající na `battery` spouští `pnpm measure` jen jmenovitě.

**D16, 6. 12. 2026: druhé zařízení, Windows, animbench 0.2.1.** Druhým
notebookem je ASUS VivoBook 14 X411UA (koupen 1/2019): Intel Core i5-8250U
(4 jádra, 8 vláken, 1,6 až 3,4 GHz), integrovaná grafika Intel UHD 620, 24 GB
DDR4 2400 MHz (rozšířeno), vestavěný displej 14" 1920 × 1080, 57,31 Hz
(viz D18), Windows 11 Home 25H2, baterie 42 Wh.
Měří se stejným plánem jako Mac, konfigurace jsou v `data/final-windows-asus/`.

Odchylky od měření na Macu:

- Verze nástroje 0.2.1 místo 0.2.0 (odchylka od D13). Proti 0.2.0 přidává jen
  diagnostiku napájení na Windows: stav Spořiče energie (`lowPowerMode`),
  schéma a režim napájení (`powerPlan`) a volbu `requireLowPowerMode`.
  Playwright 1.62.1 a Chromium 151.0.7922.34 zůstávají, měření se nemění.
  Data z Macu zůstávají z 0.2.0; analýza ověřuje jednotnou verzi v rámci
  jednoho zařízení.
- Všechny konfigurace nesou `requireLowPowerMode`: `false`, u `battery-lpm`
  `true`. Blok se v jiném stavu spořiče nespustí a běh, během kterého se stav
  změnil, se zahodí.
- Blok `battery` bez dolní meze 80 %, s pojistkou 5 % (jako v D15).
- Zařazen i blok `d10-trace-overhead` (44 běhů): režie záznamu kompozitoru
  může být na slabším procesoru větší než na M3 a záznam je zapnutý ve všech
  blocích snímků. Vyhodnocení stejné jako v D10; kdyby rozdíl překročil mez
  0,02, porovnávají se na tomto zařízení techniky jen mezi sebou v rámci
  bloků se záznamem a uvede se to.
- Podmínky Windows: režim napájení Nejlepší výkon na síti i na baterii, takže
  se blok `battery` od sítě liší jen zdrojem napájení; automatické zapnutí
  Spořiče energie Nikdy, aby se při 20 % nezapnul uprostřed bloku; měřítko
  displeje 100 %, aby se okno 1280 × 720 vešlo na displej. Režim a schéma
  napájení nástroj zapisuje ke každému běhu.
- Před prvním blokem kontrolní běh `pnpm measure --check` na síti i na
  baterii, se spořičem vypnutým i zapnutým, který ověří, že nástroj stav
  napájení na tomto zařízení skutečně čte.

Měří autor sám podle docs/measuring-a-device.md.

**D17, 7. 12. 2026: doplňková citlivostní analýza VO1 s pevnou hranicí.**
Pravidlo z D8 (vyřadit běhy, jejichž klidové vytížení grafické karty leží nad
horní Tukeyho hranicí) se na datech z Macu ukázalo jako degenerované. Z 360
klidových hodnot bloku `main-cpu` je 291 přesně 0, horní kvartil i mezikvartilové
rozpětí jsou proto 0 a hranice vychází 0. Pravidlo tak vyřadí všech 69 běhů
s jakoukoli nenulovou klidovou hodnotou, přestože 64 z nich leží mezi 0,01
a 0,05 a jen 5 kolem 0,5 (0,50 až 0,57). Po vyřazení se změní 25 závěrů
o dvojicích, zčásti jen ztrátou síly testu.

Pravidlo z D8 se vyhodnocuje a uvádí tak, jak bylo předem stanoveno, včetně
popisu, proč selhalo. Navíc se uvádí doplňková citlivostní analýza s pevnou
hranicí 0,2, **stanovená až po pohledu na data**. Hranice leží v mezeře
rozdělení: jakákoli hodnota mezi 0,05 a 0,5 vyřadí stejných 5 běhů, volba
konkrétního čísla tedy výsledek neovlivňuje. Výsledek: vyřazeno 5 z 360 běhů,
změní se jediný závěr (composite, 500 prvků, CPU vykreslovacího procesu,
css-transition proti motion: rozdíl přestane být významný). Ostatní závěry VO1
jsou na klidovém vytížení grafické karty nezávislé.

Pro další zařízení platí obě analýzy stejně; hranice 0,2 se nemění.

**D18, 7. 12. 2026: obnovovací frekvence mimo běžné hodnoty.** Vestavěný
displej Asusu běží na 57,31 Hz a jinou frekvenci nenabízí (Windows: Režim
aktivního signálu 1920 × 1080, 57,31 Hz). Sonda dosud přichytávala naměřenou
frekvenci k nejbližší běžné hodnotě s tolerancí 10 %, takže by 57,14 Hz
přichytila k 60 Hz. Každá technika by pak na Asusu vyšla nejvýš 0,955 místo
1,00 a snímkový rozpočet by byl o 4,5 % kratší než skutečný.

Oprava v sondě (`src/probe/baseline.ts`): tolerance přichycení se zužuje na
2 %, což pokryje zaokrouhlení časových značek na 0,1 ms i při 240 Hz.
Frekvence dál od běžné hodnoty se nepřichytí a spočte se z průměru
pravidelných intervalů klidové smyčky (intervaly do 10 % od mediánu), protože
medián zaokrouhlených značek leží jen na 17,4 nebo 17,5 ms. Na vzorcích
z kontrolního běhu Asusu vychází 57,30 Hz. Pole `measuredRefreshHz` zůstává
mediánové jako dosud.

Dopad na Mac: žádný. Ve všech 1496 klidových měřeních bloků v `data/final` se
naměřená frekvence lišila od 60 Hz nejvýš o 0,4 %, nová pravidla tedy dávají
stejný výsledek jako stará. Změna se netýká adaptérů ani předpisu animace,
ověření ekvivalence (O4) se proto neopakuje.

Konfigurace v `data/final-windows-asus/` mají `expectedRefreshRateHz: 57.31`.
Srovnání mezi zařízeními se vede v podílu dosažené a dosažitelné frekvence,
takže odlišná frekvence displeje srovnání nebrání; uvádí se v popisu zařízení.

**D19, 7. 12. 2026: bloky na baterii u Asusu ve dvou polovinách.** Kontrolní
běhy na baterii ukázaly, že baterie Asusu (42 Wh, osm let stará) klesá pod
zátěží zhruba o 2 procentní body za minutu (59 % → 54 % za dva a půl minuty
kontrolních běhů), takže vydrží asi 45 až 50 minut. Blok o 66 bězích trvá
přes hodinu a do jednoho nabití se nevejde.

Bloky `battery` a `battery-lpm` se proto u Asusu předem dělí na poloviny
`battery-a`, `battery-b`, `battery-lpm-a` a `battery-lpm-b`. Každá polovina
měří všech šest technik po 5 platných bězích a jednom rozehřívacím (36 běhů,
asi 35 minut), s vlastním seedem pořadí. Mezi polovinami se notebook dobije na
100 %. Do analýzy vstupuje u každé techniky všech 10 platných běhů z obou
polovin. Na rozdíl od Macu (D15), kde se zbytek doměřoval dodatečně, je
rozdělení stanovené před měřením.

Kontrolní běhy zároveň ukázaly, že Windows na baterii přepíná režim napájení
na Nejlepší energetickou účinnost (`best-power-efficiency`); raf při 500
prvcích v něm dosáhl 49 až 51 fps místo 57,3. Podle D16 se pro bloky na
baterii nastavuje Nejlepší výkon i pro napájení z baterie, aby se blok od
sítě lišil jen zdrojem napájení. Nástroj režim zapisuje ke každému běhu
a analýza ověří, že byl ve všech bězích `best-performance`.

Stav Spořiče energie animbench 0.2.1 na Windows 11 25H2 nečte: WinRT
`EnergySaverStatus` vrací `Off` i při zapnutém spořiči. Bloky
`battery-lpm-a` a `battery-lpm-b` (`requireLowPowerMode: true`) se měří až
s opravenou verzí nástroje; do té doby se stav spořiče u ostatních bloků
hlídá ručně.


**D20, 9. 12. 2026: výsledky Asusu ze sítě, režie záznamu a Motion pro React.**
Bloky napájené ze sítě proběhly 7. a 8. 12. 2026 s animbench 0.2.1: 1320 běhů,
1160 platných; zahozeno 117 rozehřívacích, 34 pro chybu načtení stránky, 5 pro
přetečení sondy a 4 pro odchylku klidové frekvence. Žádná kombinace nemá méně
než 8 platných běhů. Analýza: `analysis/output/final-windows-asus/`.

Režie záznamu (`d10-trace-overhead`) mez nesplnila. Posun se záznamem proti
bez něj: raf +0,005 [−0,012; +0,075] (9 a 6 platných běhů), css-transition
+0,004 [−0,025; +0,037]. Mediány se shodují, interval je široký kvůli rozptylu
při přetížení (podíl 0,19 a 0,37). Podle pravidla z D16 se techniky na Asusu
porovnávají jen mezi sebou v blocích se záznamem a srovnání s Macem je popisné.

Motion pro React dosáhl při 2000 prvcích na displeji 0,584 proti 0,375
u vanilla Motion, v hlavním vlákně 0,298 proti 0,375, tedy hodnot Web Animations
API. Kontrola v prohlížeči: `react.html` při 100 prvcích vytvoří 200 animací
WAAPI (transform a opacity), vanilla adaptér žádnou, protože transformaci
zapisuje sám kvůli pořadí funkcí. Srovnání `react-motion` proti `motion` proto
neměří jen režii frameworku, ale i odlišný způsob předání animace prohlížeči;
v textu práce se to uvádí jako omezení. Na Macu byly obě varianty na stropu
a rozdíl se neprojevil.

První pokus o blok `battery-a` 9. 12. 2026 se nepoužije: běžel na baterii
s režimem napájení Nejlepší energetická účinnost (`OverlayDc` 961cc777…, D19
požaduje Nejlepší výkon) a jeho výsledky ve složce bloku nejsou, nejspíš se
ztratily při práci s gitem na notebooku. Blok se měří znovu
po ověření režimu diagnostickým skriptem (`OverlayDc` ded574b5…). Diagnostika
zároveň ukázala, že stav spořiče na Windows 11 25H2 hlásí jen
`EnergySaverLevel` (0 vypnutý, 1 zapnutý); WinRT i `SystemStatusFlag` hlásí
vypnutý v obou stavech. Animbench 0.2.2 bere spořič za zapnutý, když to hlásí
kterýkoli zdroj, a stav tedy přečte správně.

**D21, 10. 12. 2026: první měření polovin `battery-a` a `battery-b` se
nepoužije, obě poloviny se měří znovu.** Obě poloviny proběhly 10. 12. 2026
s animbench 0.2.1, všech 72 běhů na baterii v režimu Nejlepší výkon
(`best-performance`) bez Spořiče energie: `battery-a` 18:37 až 19:10 (nabití
93 → 41 %), `battery-b` 20:51 až 21:24 (97 → 51 %; nabíjení se nad 95 až 97 %
nespouští, start na 100 % podle D19 proto nejde dodržet).

`battery-a`: 27 platných, 6 rozehřívacích, 1 chyba načtení stránky,
1 přetečení sondy, 1 odchylka klidové frekvence. `battery-b`: 15 platných,
6 rozehřívacích, 1 chyba načtení stránky a 14 odchylek klidové frekvence ve
dvou souvislých sériích po sedmi bězích (21:01 až 21:08 a 21:18 až 21:24),
s klidovou frekvencí 40,5 až 41,5 Hz (jednou 20,2 Hz) místo 57,3 Hz.

Během `battery-b` zhasla obrazovka notebooku, přestože nástroj drží displej
zapnutý (`SetThreadExecutionState`, zapsáno u všech běhů). První série začíná
deset minut po spuštění bloku a druhá deset minut po konci první, což odpovídá
časovému limitu pro vypnutí obrazovky; na síti se jev neobjevil (4 odchylky
klidové frekvence z 1320 běhů). Zhasnutí uprostřed běhu pravidlo klidové frekvence nezachytí:
v `battery-a` mají dva platné běhy css-transition (pořadí 15 a 18, kolem
odchylky v běhu 16) propady na 1 až 5 snímků za sekundu, jaké žádný z deseti
běhů css-transition na síti nemá. Které platné běhy zhasnutí zasáhlo, nejde
spolehlivě určit, proto se obě poloviny vyřazují celé. Jejich data se do
repozitáře nedostala a nezachovala se; počty a časy výše pocházejí z výpisů
nástroje a z kontroly před vyřazením.

Obě poloviny se měří znovu pod stejnými názvy, ve vyprázdněných složkách,
se stejnou maticí a podmínkami, navíc s vypnutím obrazovky a režimem spánku
na baterii nastaveným na Nikdy. Každá polovina má nový seed pořadí
(2026121001, 2026121002) a 6 opakování a 1 rozehřívací běh na techniku
(42 běhů, asi 40 minut), aby se při dalším zahazování nemuselo doměřovat. Do
analýzy vstupuje u každé techniky prvních 10 platných běhů v časovém pořadí
z obou polovin (pravidlo z D15); přebytečné běhy se nepoužijí. Kdyby některé
technice 10 platných běhů chybělo, nedoměřuje se: technika vstupuje do srovnání
s počtem, který má, a počet se uvede u výsledku (doplněno 13. 12. 2026 před
měřením `battery-b`).

Nové měření `battery-a` (13. 12. 2026, 22:37 až 23:19, nabití 97 → 27 %,
všech 42 běhů v režimu Nejlepší výkon, na baterii, bez spořiče, obrazovka
nezhasla): 31 platných, 5 rozehřívacích, 4 přetečení sondy a 2 odchylky
klidové frekvence. Platné běhy na techniku: raf 5, css-transition 5,
css-keyframes 5, waapi 6, gsap 4, motion 6. Přetečení sondy připadla na
začátek dávky (pořadí 5 až 13), kdy byly i platné běhy nevyrovnané: css-keyframes
a waapi dosahovaly 12 až 14 snímků za sekundu v hlavním vlákně proti 16 až 18
v druhé polovině dávky a gsap v běhu 19 začínal na 3 snímcích za sekundu.
Příčina není známá; podle pravidla se běhy nevyřazují a nevyrovnanost se uvádí
u výsledku.

Nové měření `battery-b` (14. 12. 2026, 9:21 až 10:01, nabití 100 → 44 %,
všech 42 běhů v režimu Nejlepší výkon, na baterii, bez spořiče): 36 platných,
6 rozehřívacích, žádný zahozený, 6 platných běhů na každou techniku, snímkování
vyrovnané po celou dávku. Po obou polovinách má každá technika 10 platných
běhů v časovém pořadí (z `battery-a` všechny její platné běhy, zbytek
z `battery-b`).

Bloky `battery-lpm-a` a `battery-lpm-b` dosud neproběhly. Mají proto předem
6 opakování místo 5, měří se se stejným nastavením obrazovky a v analýze se
z nich stejně bere prvních 10 platných běhů na techniku v časovém pořadí.

**D22, 14. 12. 2026: Spořič energie na Asusu, `battery-lpm-a`.** Polovina
proběhla 14. 12. 2026, 11:35 až 12:20, s animbench 0.2.2 (nabití 100 → 76 %,
všech 42 běhů na baterii, v režimu `best-performance` a se zapnutým spořičem
na začátku i na konci běhu; nástroj ho čte přes `EnergySaverLevel` 1 a hlásí
`effectivePowerMode` better-battery). Platné jsou jen 2 běhy (oba waapi),
5 rozehřívacích, 29 přetečení sondy a 6 odchylek klidové frekvence (všechny
css-transition).

Příčinou je klidové měření před animací. Se zapnutým spořičem kleslo
u části běhů na 1 až 6 snímků za sekundu (u css-transition 1,0 až 6,4 Hz)
místo 57,3 Hz. Sonda podle klidové frekvence velikost vyrovnávací paměti na
časy snímků, a když běh potom dodával 10 až 20 snímků za sekundu, paměť
přetekla a běh se zahodil bez dat. Bez spořiče ani na Macu v Režimu nízké
spotřeby se klidová frekvence takto nepropadla. Proč spořič klidovou
frekvenci propadá, není ověřené.

Ve dvou platných bězích waapi klesl podíl na displeji z 0,563 (baterie bez
spořiče) na 0,311 a 0,317 a v hlavním vlákně z 0,305 na 0,185 a 0,195. Kvůli
dvěma běhům jde jen o popisný údaj. Měření se spořičem na Windows se s tímto
protokolem provést nedá; v práci se uvádí jako zjištění a omezení.
Úprava sondy by změnila protokol uprostřed měření, proto se neprovádí.
Uniformita analýzy připouští v rámci zařízení verze nástroje lišící se jen
posledním číslem (0.2.1 a 0.2.2 mění jen čtení stavu napájení).

`battery-lpm-b` (14. 12. 2026, 13:26 až 14:12, nabití 100 → 77 %, stejné
podmínky) selhání zopakovala: 2 platné běhy (oba raf), 2 rozehřívací,
32 přetečení sondy a 6 odchylek klidové frekvence (opět všechny
css-transition, 1,1 až 2,2 Hz). Raf se spořičem dosáhl 0,185 na displeji
proti 0,372 na baterii bez spořiče. Za obě poloviny jsou platné 4 běhy z 84
(waapi 2, raf 2); ostatní čtyři techniky nemají se spořičem žádný platný běh.
Výsledky se uvádějí jen popisně. Dočasný diagnostický skript
`scripts/animbench-power-test.ps1` se po měření maže; stav napájení ukazuje
hlavička kontrolního běhu `pnpm measure --check`.
