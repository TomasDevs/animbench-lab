# Jak změřit další zařízení

Postup pro notebook nebo stolní počítač s Windows, macOS nebo Linuxem. Měření
řídí skript `scripts/measure.mjs`, který na všech systémech funguje stejně.
Telefony mají vlastní postup v docs/measurement-protocol.md.

Podmínky jednoho běhu popisuje docs/measurement-protocol.md, rozsah a pořadí
bloků docs/final-measurement-plan.md (pro Windows odchylka D16).

Příkazy níže se zadávají do PowerShellu (Windows) nebo Terminálu (macOS).

## 1. Instalace

Potřeba je Node 22 nebo novější a git. Na Windows:

1. Node.js LTS z <https://nodejs.org> (instalátor, výchozí volby).
2. Git z <https://git-scm.com/download/win> (instalátor, výchozí volby).
3. Nové okno PowerShellu, pak:

```
npm install -g pnpm
git clone https://github.com/TomasDevs/animbench-lab.git
cd animbench-lab
pnpm install
npx animbench@0.2.1 install-browser
```

Pokud PowerShell hlásí, že spouštění skriptů je zakázané, pomůže jednou
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` a nové okno.

Poslední příkaz stáhne Chromium, se kterým měří animbench. Měří se jím na všech
zařízeních, takže se výsledky neliší verzí prohlížeče. Repozitář už obsahuje
konfigurace pro každé zařízení (například `data/final-windows-asus`); když se
mezitím změnily, stáhnou se příkazem `git pull`.

## 2. Ověření grafické akcelerace

U starších počítačů ovladač grafiky někdy akceleraci v Chromu zablokuje.
Nástroj pak měření odmítne, protože bez kompozitoru na grafické kartě by
výsledky nebyly srovnatelné:

```
npx animbench@0.2.1 check-gpu
```

Pokud hlásí, že akcelerace není aktivní, zařízení se pro měření nehodí.

## 3. Příprava zařízení

Windows (Nastavení):

- Systém → Napájení a baterie → Režim napájení: **Nejlepší výkon**, pro
  napájení ze sítě i z baterie, pokud je nabídka rozdělená
- Systém → Napájení a baterie → Spořič energie (starší Windows: Spořič
  baterie) → automaticky zapnout: **Nikdy**; jinak se při 20 % zapne sám
  uprostřed bloku na baterii
- Systém → Obrazovka → Měřítko: **100 %**, aby se okno prohlížeče 1280 × 720
  celé vešlo na displej; Upřesnit nastavení zobrazení → obnovovací frekvence
  60 Hz (nebo nejvyšší, kterou displej nabízí, viz krok 5)
- Windows Update → Pozastavit aktualizace na týden
- Oznámení → Nerušit

macOS: Režim nízké spotřeby **Nikdy**, režim Nerušit zapnutý.

Vždy:

- jen vestavěný displej, externí monitor odpojený
- ostatní aplikace zavřené, víko otevřené
- během měření se zařízení nepoužívá a okno prohlížeče zůstává viditelné,
  nesmí se minimalizovat ani zakrýt

Uspání a zhasnutí obrazovky během dávky blokuje nástroj sám.

## 4. Kontrolní běh

Před prvním blokem jeden krátký běh, který do dat nic neukládá a vypíše
podmínky, za kterých by se měřilo:

```
pnpm measure --check
```

V hlavičce se kontrolují tři řádky:

- `Power:` napájení (`mains` / `on battery`), `low power mode off` a na Windows
  název schématu napájení s režimem `best-performance`
- `Display:` naměřená frekvence (60,0 Hz nebo jiná, kterou displej má)
- žádné `WARNING`

Na Windows se kontrolní běh zopakuje čtyřikrát: na síti a na baterii, vždy se
Spořičem energie vypnutým a zapnutým. V řádku `Power:` se musí změna projevit
(`low power mode off` / `LOW POWER MODE ON`). Pokud tam místo toho stojí
`not reported`, měření nespouštěj a pošli výstup těchto příkazů z PowerShellu:

```
[Windows.System.Power.PowerManager,Windows.System.Power,ContentType=WindowsRuntime]::EnergySaverStatus
Get-CimInstance -Namespace root\cimv2\power -ClassName Win32_PowerPlan -Filter 'IsActive=True'
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes'
```

Nepovinné, ale užitečné do popisu zařízení v práci: `powercfg /batteryreport`
uloží zprávu o baterii (původní a současná kapacita) do aktuální složky.

## 5. Konfigurace

Každé zařízení má vlastní složku s konfiguracemi, aby se data nemíchala:
`data/final` pro měřicí Mac, `data/final-<zařízení>` pro ostatní. V každé
konfiguraci je `batch.expectedRefreshRateHz`, který musí odpovídat frekvenci
z kontrolního běhu (sonda ji zapisuje do `baseline.refreshRateHz`). Displej
nemusí běžet na 60 Hz: Asus má 57,31 Hz a jeho konfigurace s tím počítají.
U nového zařízení se hodnota v konfiguracích změní před měřením.

## 6. Měření na síti

Nabíječka připojená, Spořič energie vypnutý:

```
pnpm measure --data data/final-windows-asus
```

Skript:

1. ověří, že je připojený jen jeden displej,
2. sestaví aplikaci a spustí `vite preview` (nikdy vývojový server),
3. pustí za sebou všechny bloky, které ještě nemají výsledky, v pořadí plánu,
4. ke každému bloku uloží `runs.ndjson`, `summary.csv` a `batch.log`,
5. na konci vypíše souhrn a upozorní, pokud se podmínky mezi běhy liší.

Všechny bloky na síti trvají asi 16 hodin. Lze je rozdělit do více sezení:
měření se přeruší klávesami Ctrl+C a stejný příkaz později pokračuje dalším
blokem. Blok přerušený uprostřed skript pozná a odmítne pokračovat; jeho
`runs.ndjson` se přejmenuje (například na `runs-interrupted.ndjson`) a blok se
změří znovu od začátku. Jednotlivé bloky:
`pnpm measure --data data/final-windows-asus main-frames lottie`.

Blok, který už výsledky má, skript nepřepíše: nástroj výsledky připisuje, takže
by se smíchaly dvě dávky.

## 7. Měření na baterii

Bloky na baterii se spouštějí jen jmenovitě, každý po nabití
a odpojení nabíječky. Na Windows musí být Režim napájení **při napájení
z baterie** také Nejlepší výkon; Windows jinak na baterii přepne na Nejlepší
energetickou účinnost.

Baterie slabšího notebooku pod zátěží nevydrží celý blok, proto má Asus každý
blok rozdělený na dvě poloviny (D19). Každá polovina měří všech šest technik
a trvá asi 40 minut; mezi polovinami se notebook dobije. Nad 95 až 97 %
se nabíjení nespouští, měří se tedy od nabití, na kterém se zastaví. Když po
polovinách chybí některé technice 10 platných běhů, nedoměřuje se a technika
vstupuje do srovnání s počtem, který má (D21); analýza bere nejvýše prvních
10 platných běhů v časovém pořadí.

### Postup pro jednu polovinu na Windows

1. Nastavení → Systém → Napájení a baterie → Režim napájení: **při napájení
   ze sítě i z baterie Nejlepší výkon**. Spořič energie: automatické zapnutí
   **Nikdy**. Obrazovka, režim spánku a hibernace: vypnutí obrazovky a režim
   spánku **při napájení ze sítě i z baterie Nikdy**. Nástroj sice drží
   displej zapnutý, ale na Asusu obrazovka na baterii přesto zhasla a běhy
   tím znehodnotila (D21).
2. Asus: v MyASUS musí být Battery Health Charging na **Full Capacity Mode**,
   jinak se baterie nenabije nad 60 %.
3. Nabít, dokud se nabíjení nezastaví, zavřít ostatní aplikace, připojený jen vestavěný displej.
4. Odpojit nabíječku a ověřit režim na baterii:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\animbench-power-test.ps1
   ```

   Ve výpisu musí být `OverlayDc : ded574b5-45a0-4f42-8737-46345c09c238`
   (Nejlepší výkon) a u bloků bez spořiče `EnergySaverLevel : 0`. Hodnota
   `961cc777-2547-4f9d-8174-7d86181b8a7a` znamená Nejlepší energetickou
   účinnost: procesor je omezený a blok by se od sítě lišil dvěma věcmi
   najednou. Animbench 0.2.1 režim zapisuje ke každému běhu, ale měření
   nezastaví.
5. Spustit polovinu (příkazy níže) a nechat notebook bez zásahu doběhnout.
6. Ověřit, že se výsledky uložily: ve složce bloku jsou `runs.ndjson`,
   `summary.csv` a `batch.log`.

   ```
   Get-ChildItem .\data\final-windows-asus\battery-a
   ```

7. Výsledky zkopírovat mimo repozitář (flashdisk) dřív, než se na notebooku
   spustí jakýkoli příkaz `git`. Nové výsledky ještě nejsou v repozitáři
   a `git checkout`, `git clean` nebo mazání kvůli `git pull` je nevratně
   odstraní.

Spořič energie vypnutý (a automatické zapnutí na Nikdy, viz krok 1):

```
pnpm measure --data data/final-windows-asus battery-a
pnpm measure --data data/final-windows-asus battery-b
```

První měření obou polovin z 10. 12. 2026 se nepoužije, během něj zhasínala
obrazovka (D21). Nástroj výsledky do složky připisuje, takže se před novým
měřením ze složky bloku smažou `runs.ndjson`, `summary.csv` a `batch.log`
(až když jsou zkopírované mimo notebook).

Spořič energie zapnutý ručně (Win + A → Spořič energie):

```
pnpm measure --data data/final-windows-asus battery-lpm-a
pnpm measure --data data/final-windows-asus battery-lpm-b
```

Každý příkaz zvlášť, vždy po nabití. Na macOS je jeden blok `battery`
a `battery-lpm` s Režimem nízké spotřeby „Jen při napájení z baterie“.

Bloky se spořičem (`battery-lpm-a`, `battery-lpm-b`) vyžadují animbench
0.2.2. Verze 0.2.1 stav spořiče na Windows 11 25H2 nečte (D19), takže blok
se zapnutým spořičem odmítne spustit a blok bez spořiče stav nekontroluje;
spořič je proto u bloků `battery-a` a `battery-b` potřeba hlídat ručně.

### Diagnostika spořiče pro animbench 0.2.2

Dočasný skript, který čte stav napájení stejně jako připravovaná verze 0.2.2.
Nic neměří a nic nemění, jen do složky `%TEMP%` uloží pomocnou knihovnu.
Spouští se na baterii, ve složce projektu, mimo měření, dvakrát:

1. Spořič energie vypnutý:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\animbench-power-test.ps1
   ```

2. Spořič energie zapnutý (Win + A → Spořič energie), stejný příkaz:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\animbench-power-test.ps1
   ```

3. Spořič energie znovu vypnout.

Oba výpisy se uloží s označením „vypnutý“ a „zapnutý“. Podle nich se ověří,
že verze 0.2.2 stav spořiče přečte správně; skript se po vydání 0.2.2 smaže.

Nástroj od verze 0.2.2 stav spořiče hlídá: blok bez spořiče se se zapnutým
spořičem nespustí a naopak. Když baterie klesne na 5 %, nástroj blok ukončí;
naměřené běhy zůstanou a zbytek se doměří v dalším sezení. Po měření se
spořič vrátí do původního nastavení.

## 8. Předání výsledků

Celá složka zařízení (`data/final-windows-asus`, včetně `batch.log`) se
zabalí do ZIPu a přenese na měřicí Mac, nebo se odešle do repozitáře
(`git push`). Před analýzou se ověří, že všechny běhy mají stejnou verzi
nástroje, prohlížeč a displej.
