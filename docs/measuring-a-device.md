# Jak změřit další zařízení

Postup pro notebook nebo stolní počítač s macOS, Windows nebo Linuxem. Měření
řídí skript `scripts/measure.mjs`, který na všech systémech funguje stejně.
Telefony mají vlastní postup v docs/measurement-protocol.md.

Podmínky jednoho běhu popisuje docs/measurement-protocol.md, rozsah a pořadí
bloků docs/final-measurement-plan.md.

## 1. Instalace

Potřeba je Node 22 nebo novější, pnpm a git.

```
git clone https://github.com/TomasDevs/animbench-lab.git
cd animbench-lab
pnpm install
npx animbench@0.2.0 install-browser
```

Poslední příkaz stáhne Chromium, se kterým měří animbench 0.2.0. Měří se jím
na všech zařízeních, takže se výsledky neliší verzí prohlížeče.

## 2. Ověření grafické akcelerace

U starších počítačů ovladač grafiky někdy akceleraci v Chromu zablokuje.
Nástroj pak měření odmítne, protože bez kompozitoru na grafické kartě by
výsledky nebyly srovnatelné. Ověří se to jedním příkazem:

```
npx animbench@0.2.0 check-gpu
```

Pokud hlásí, že akcelerace není aktivní, zařízení se pro měření nehodí.

## 3. Příprava zařízení

- napájení ze sítě, režim napájení „Nejlepší výkon“ (Windows) nebo vypnutý
  Režim nízké spotřeby (macOS)
- jen vestavěný displej, externí monitor odpojený
- ostatní aplikace zavřené, režim Nerušit zapnutý, aktualizace systému
  pozastavené
- zařízení se během měření nepoužívá a okno prohlížeče zůstává viditelné

Uspání během dávky blokuje nástroj sám.

## 4. Konfigurace

Každé zařízení má vlastní složku s konfiguracemi, aby se data nemíchala:
`data/final` pro měřicí Mac, `data/final-<zařízení>` pro ostatní, například
`data/final-windows-asus`. V každé konfiguraci se zkontroluje
`batch.expectedRefreshRateHz`: musí odpovídat frekvenci vestavěného displeje
(60, 120, 144…). Rozsah bloků pro slabší zařízení určuje plán.

## 5. Měření

```
pnpm measure --data data/final-windows-asus
```

Skript:

1. ověří, že je připojený jen jeden displej (na macOS a Windows),
2. sestaví aplikaci a spustí `vite preview` (nikdy vývojový server),
3. pustí za sebou všechny bloky, které ještě nemají výsledky, v pořadí plánu,
4. ke každému bloku uloží `runs.ndjson`, `summary.csv` a `batch.log` (log zůstává jen lokálně, git ho ignoruje),
5. na konci vypíše souhrn a upozorní, pokud se podmínky mezi běhy liší.

Jeden blok nebo jejich výběr: `pnpm measure --data <složka> main-frames lottie`.
Blok, který už výsledky má, skript nepřepíše: nástroj výsledky připisuje, takže
by se smíchaly dvě dávky. Pro nové měření je potřeba `runs.ndjson` nejdřív
přesunout jinam.

Bloky na baterii se spouštějí jen jmenovitě (`pnpm measure battery`), po
odpojení nabíječky. Blok `battery-lpm` se měří se zapnutým úsporným režimem
(Režim nízké spotřeby na macOS, Spořič energie na Windows).

## 6. Předání výsledků

Složka zařízení se odešle do repozitáře (`git push`) nebo zkopíruje. Před
analýzou se ověří, že všechny běhy mají stejnou verzi nástroje, prohlížeč
a displej.
