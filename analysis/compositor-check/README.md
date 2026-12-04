# Ověření sondy proti kompozitoru

Porovnává snímky, které zaznamená sonda (requestAnimationFrame v hlavním vlákně),
se snímky, které Chrome skutečně prezentoval. Podklad pro odchylku D10
v docs/final-measurement-plan.md.

```sh
pnpm build && pnpm preview --strictPort      # v kořeni animbench-lab
LEAN=1 node analysis/compositor-check/trace.mjs css-transition,css-keyframes,waapi,raf
cd analysis/compositor-check && python3 analyze.py css-transition-grid-2000-lean raf-grid-2000-lean
```

Playwright se bere z vedlejšího repozitáře animbench. `LEAN=1` zapne jen
kategorie `benchmark`, `disabled-by-default-devtools.timeline.frame`
a `blink.user_timing`; bez něj se zaznamená i práce hlavního vlákna, ale
záznam má stovky MB a u scén s překreslováním přeteče vyrovnávací paměť.
`NO_WILL_CHANGE=1` odebere prvkům scény vlastní vrstvu.

Výstup z 4. 12. 2026 je v summary.txt (MacBook Air M3, displej 60 Hz).
