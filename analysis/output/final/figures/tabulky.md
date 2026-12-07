# Tabulky pro text práce

Vygenerováno skriptem analysis/figures.py z výstupu analysis/final.py
(závěrečné měření, MacBook Air M3, vestavěný displej 60 Hz). Medián deseti
platných běhů na kombinaci. Displej = podíl obnovení, ve kterých se obraz
pohnul (záznam kompozitoru, hlavní metrika podle D10); hlavní vlákno = podíl
snímků v hlavním vlákně stránky (doplňková metrika). Závěr: „liší se“ =
Kruskalův–Wallisův test i dvojice po Holmově korekci p < 0,05; „rovnocenná“ =
90% interval Hodgesova–Lehmannova posunu leží v mezích ±0,02. IS = interval
spolehlivosti.


## Hlavní matice při 2000 prvcích

**Scéna grid, 2000 prvků**

| Technika | Displej | Hlavní vlákno | Zahozené snímky | Posun proti raf (displej) [95% IS] | Závěr proti raf |
| --- | ---: | ---: | ---: | ---: | --- |
| CSS klíčové snímky | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| Motion | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| Web Animations API | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| requestAnimationFrame | 1,000 | 1,000 | 0 | – | reference |
| GSAP | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| CSS přechody | 0,997 | 0,781 | 4 | −0,003 [−0,004; −0,001] | liší se, rovnocenná |

**Scéna composite, 2000 prvků**

| Technika | Displej | Hlavní vlákno | Zahozené snímky | Posun proti raf (displej) [95% IS] | Závěr proti raf |
| --- | ---: | ---: | ---: | ---: | --- |
| GSAP | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| CSS klíčové snímky | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| requestAnimationFrame | 1,000 | 1,000 | 0 | – | reference |
| Motion | 1,000 | 1,000 | 0 | 0,000 [−0,001; 0,000] | rovnocenná |
| Web Animations API | 1,000 | 1,000 | 0 | 0,000 [0,000; 0,000] | rovnocenná |
| CSS přechody | 0,977 | 0,656 | 28 | −0,023 [−0,029; −0,014] | liší se |

## Vytížení při 2000 prvcích (VO1)

CPU v jádrech (může přesáhnout 1), ostatní jako podíl času ustáleného okna. Vytížení grafické karty je na macOS celosystémové (D7).

**Scéna grid, 2000 prvků**

| Technika | CPU vykreslovacího procesu (jádra) | Hlavní vlákno vytížené | z toho layout | CPU procesu GPU (jádra) | Grafická karta vytížená |
| --- | ---: | ---: | ---: | ---: | ---: |
| Web Animations API | 0,83 | 51,2 % | 0,0 % | 0,48 | 13 % |
| CSS klíčové snímky | 0,94 | 59,3 % | 0,0 % | 0,47 | 13 % |
| requestAnimationFrame | 0,99 | 57,1 % | 0,0 % | 0,45 | 15 % |
| GSAP | 1,10 | 64,5 % | 0,0 % | 0,48 | 16 % |
| Motion | 1,18 | 71,7 % | 0,0 % | 0,47 | 16 % |
| CSS přechody | 1,58 | 87,4 % | 0,0 % | 0,53 | 15 % |

**Scéna composite, 2000 prvků**

| Technika | CPU vykreslovacího procesu (jádra) | Hlavní vlákno vytížené | z toho layout | CPU procesu GPU (jádra) | Grafická karta vytížená |
| --- | ---: | ---: | ---: | ---: | ---: |
| Web Animations API | 0,88 | 51,9 % | 0,0 % | 0,53 | 14 % |
| CSS klíčové snímky | 0,99 | 61,0 % | 0,0 % | 0,52 | 14 % |
| requestAnimationFrame | 1,17 | 64,6 % | 0,0 % | 0,53 | 14 % |
| GSAP | 1,22 | 70,0 % | 0,0 % | 0,52 | 15 % |
| Motion | 1,31 | 77,9 % | 0,0 % | 0,51 | 14 % |
| CSS přechody | 1,55 | 78,1 % | 0,0 % | 0,57 | 13 % |

## Práh počtu prvků (VO5)

Nejvyšší počet prvků, do kterého drží medián podíl alespoň 0,9 na každé nižší úrovni.

| Technika | Práh, displej | Displej při 2000 | Práh, hlavní vlákno | Hlavní vlákno při 2000 |
| --- | ---: | ---: | ---: | ---: |
| requestAnimationFrame | ≥ 2000 | 1,000 | ≥ 2000 | 1,000 |
| CSS přechody | ≥ 2000 | 0,998 | 1500 | 0,791 |
| CSS klíčové snímky | ≥ 2000 | 1,000 | ≥ 2000 | 1,000 |
| Web Animations API | ≥ 2000 | 1,000 | ≥ 2000 | 1,000 |

## Baterie proti síti (D5, D15)

Scéna grid, 2000 prvků; baterie = bloky battery a battery-2, prvních 10 platných běhů na techniku.

| Technika | Metrika | Síť | Baterie | Posun [95% IS] | 90% IS | Závěr |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| requestAnimationFrame | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| requestAnimationFrame | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| CSS přechody | displej | 0,997 | 0,998 | +0,001 [−0,001; +0,003] | [−0,001; +0,002] | rovnocenná |
| CSS přechody | hlavní vlákno | 0,781 | 0,775 | −0,005 [−0,020; +0,012] | [−0,018; +0,007] | rovnocenná |
| CSS klíčové snímky | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| CSS klíčové snímky | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| Web Animations API | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| Web Animations API | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| GSAP | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| GSAP | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| Motion | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | rovnocenná |
| Motion | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | [0,000; 0,000] | liší se, rovnocenná |

## Úsporný režim proti baterii (D15)

Scéna grid, 2000 prvků; Režim nízké spotřeby zapnutý ve všech bězích.

| Technika | Metrika | Baterie | Úsporný režim | Posun [95% IS] | 90% IS | Závěr |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| requestAnimationFrame | displej | 1,000 | 0,919 | −0,081 [−0,084; −0,074] | [−0,084; −0,074] | liší se |
| requestAnimationFrame | hlavní vlákno | 1,000 | 0,919 | −0,081 [−0,084; −0,074] | [−0,084; −0,074] | liší se |
| CSS přechody | displej | 0,998 | 0,800 | −0,197 [−0,215; −0,193] | [−0,214; −0,193] | liší se |
| CSS přechody | hlavní vlákno | 0,775 | 0,398 | −0,379 [−0,388; −0,366] | [−0,386; −0,368] | liší se |
| CSS klíčové snímky | displej | 1,000 | 0,999 | −0,001 [−0,003; 0,000] | [−0,003; 0,000] | rovnocenná |
| CSS klíčové snímky | hlavní vlákno | 1,000 | 0,792 | −0,208 [−0,237; −0,193] | [−0,236; −0,193] | liší se |
| Web Animations API | displej | 1,000 | 0,999 | −0,001 [−0,003; 0,000] | [−0,003; 0,000] | rovnocenná |
| Web Animations API | hlavní vlákno | 1,000 | 0,907 | −0,093 [−0,129; −0,083] | [−0,129; −0,083] | liší se |
| GSAP | displej | 1,000 | 0,892 | −0,108 [−0,110; −0,103] | [−0,110; −0,103] | liší se |
| GSAP | hlavní vlákno | 1,000 | 0,892 | −0,108 [−0,110; −0,103] | [−0,110; −0,103] | liší se |
| Motion | displej | 1,000 | 0,831 | −0,169 [−0,170; −0,164] | [−0,170; −0,164] | liší se |
| Motion | hlavní vlákno | 1,000 | 0,831 | −0,169 [−0,170; −0,164] | [−0,170; −0,164] | liší se |

## Citlivostní analýza VO1 (D8, D17)

| Pravidlo | Hranice klidového vytížení GPU | Vyřazeno běhů | Změněné závěry dvojic |
| --- | ---: | ---: | ---: |
| D8, předem stanovené | Q3 + 1,5 × IQR = 0,00 | 69 | 25 |
| D17, doplňkové (po pohledu na data) | pevná hranice 0,20 | 5 | 1 |

Klidových hodnot 360, z toho 291 přesně 0; nenulové leží mezi 0,01 a 0,05 nebo mezi 0,50 a 0,57.

## Animace přes left a top proti raf (D9)

Scéna grid; posun = left/top minus raf.

| Metrika | Prvků | raf | left/top | Posun [95% IS] |
| --- | --- | ---: | ---: | ---: |
| displej | 100 | 1,000 | 1,000 | 0,000 [0,000; 0,000] |
| displej | 500 | 1,000 | 1,000 | 0,000 [0,000; 0,000] |
| displej | 2000 | 1,000 | 1,000 | 0,000 [0,000; 0,000] |
| hlavní vlákno | 100 | 1,000 | 1,000 | 0,000 [0,000; 0,000] |
| hlavní vlákno | 500 | 1,000 | 1,000 | 0,000 [0,000; 0,000] |
| hlavní vlákno | 2000 | 1,000 | 1,000 | 0,000 [0,000; 0,000] |
| hlavní vlákno vytížené | 100 | 0,123 | 0,128 | +0,006 [+0,004; +0,008] |
| hlavní vlákno vytížené | 500 | 0,185 | 0,190 | +0,006 [+0,003; +0,009] |
| hlavní vlákno vytížené | 2000 | 0,571 | 0,609 | +0,038 [+0,033; +0,044] |
| layout | 100 | 0,000 | 0,013 | +0,013 [+0,013; +0,013] |
| layout | 500 | 0,000 | 0,013 | +0,013 [+0,013; +0,014] |
| layout | 2000 | 0,000 | 0,063 | +0,063 [+0,062; +0,064] |
| CPU vykreslovacího procesu (jádra) | 100 | 0,220 | 0,218 | −0,001 [−0,004; +0,002] |
| CPU vykreslovacího procesu (jádra) | 500 | 0,307 | 0,309 | +0,002 [−0,008; +0,005] |
| CPU vykreslovacího procesu (jádra) | 2000 | 0,987 | 1,043 | +0,057 [+0,046; +0,068] |

## Samostatný režim

**Lottie**

| Scéna | Prvků | Běhů | Displej | Hlavní vlákno | Zahozené snímky |
| --- | --- | ---: | ---: | ---: | ---: |
| grid | 100 | 10 | 1,000 | 1,000 | 0 |
| grid | 500 | 10 | 1,000 | 1,000 | 0 |
| grid | 2000 | 10 | 0,994 | 0,994 | 6 |
| composite | 100 | 10 | 1,000 | 1,000 | 0 |
| composite | 500 | 10 | 1,000 | 1,000 | 0 |
| composite | 2000 | 10 | 0,993 | 0,993 | 6 |

**View Transitions API** (jednorázový přechod, `duration=1000`)

| Scéna | Prvků | Běhů | Příprava (ms) | Přehrání (ms) | Displej | Hlavní vlákno |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| grid | 50 | 10 | 28 | 1019 | 1,000 | 1,000 |
| grid | 100 | 10 | 51 | 1060 | 1,000 | 0,852 |
| grid | 200 | 10 | 117 | 1145 | 0,592 | 0,325 |
| composite | 50 | 10 | 28 | 1033 | 1,000 | 1,000 |
| composite | 100 | 10 | 51 | 1067 | 1,000 | 0,839 |
| composite | 200 | 10 | 117 | 1134 | 0,530 | 0,310 |

**Scroll-driven, scéna parallax**

| Prvků | Běhů | Displej | Hlavní vlákno | Zahozené snímky |
| --- | ---: | ---: | ---: | ---: |
| 100 | 10 | 1,000 | 1,000 | 0 |
| 500 | 10 | 1,000 | 1,000 | 0 |
| 2000 | 10 | 1,000 | 1,000 | 0 |

**React Motion proti Motion (vanilla), scéna grid**

| Prvků | Metrika | React Motion | Motion | Posun [95% IS] | Závěr |
| --- | --- | ---: | ---: | ---: | --- |
| 100 | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | rovnocenná |
| 100 | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | rovnocenná |
| 500 | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | rovnocenná |
| 500 | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | rovnocenná |
| 2000 | displej | 1,000 | 1,000 | 0,000 [0,000; 0,000] | rovnocenná |
| 2000 | hlavní vlákno | 1,000 | 1,000 | 0,000 [0,000; 0,000] | rovnocenná |
