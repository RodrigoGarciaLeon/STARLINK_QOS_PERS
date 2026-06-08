# Resultados del Análisis de Datos — ANOVA (Caso de estudio PERS)

Análisis univariante (ANOVA) sobre las dos fuentes de datos del proyecto,
siguiendo los pasos 1–4 de la rúbrica del Tema 4 (visualización → ANOVA con
diagnóstico de residuos → selección por MSS/%varianza → posthoc). Se han
omitido deliberadamente los pasos 5–6 (PCA, ASCA/VASCA) por no ser necesarios
para las conclusiones. Toda decisión de modelado se ha guiado por los datos.

## Metodología y reproducibilidad

- **Motor principal:** `anovan` + `multcompare` (Statistics and Machine
  Learning Toolbox, MATLAB R2025b), igual que el ejemplo seleccionado del
  profesor (2025).
- **Cross-check 1:** `parglm` de la **MEDA Toolbox** (J. Camacho) — significancia
  por **pruebas de permutación**, no asume normalidad.
- **Cross-check 2:** `statsmodels` (Python, OLS Type III con codificación
  suma-cero). Coincidencia **exacta** con `anovan` en ambos datasets.
- Sumas de cuadrados **Tipo III** (codificación suma-cero), apropiadas para
  diseños desbalanceados con interacciones.
- Scripts: `anova_wetlinks.m`, `anova_ripe.m`. Datos: `wetlinks_anova.csv`,
  `ripe_anova.csv`. Figuras: `figs/wetlinks/`, `figs/ripe/`.

---

## 1. WetLinks — Throughput de descarga (Mbps)

**Datos:** 98.973 experimentos válidos (de 116.956 brutos; se descartan iperf
fallidos y throughput nulo/imposible), combinando las dos sedes europeas.
Respuesta: `download` (UDP) en Mbps. Factores: Hora (00/06/12/18, 4 niveles
balanceados ~25k c/u), Día (laboral/finde), Meteo (seco `rain`≤0,1 mm / lluvia
>0,1 mm; 87.439 seco / 11.534 lluvia), Sede (Osnabrück 66.378 / Enschede 32.595).

**Diagnóstico de residuos (paso 2):** los residuos en **crudo** ya son
prácticamente normales (skewness −0,007; kurtosis 2,99), dentro de los criterios
[−0,5; 0,5] y [2; 6]. **No se aplica ninguna transformación** (principio de
mínima manipulación del dato). log10 empeoraba drásticamente (skew −3,5).

**ANOVA — términos ordenados por % de varianza explicada (paso 3):**

| Término | % Var (SS) | F | p-valor |
|---|---|---|---|
| **Meteo** (lluvia/seco) | **2,69 %** | 3030 | ≈ 0 |
| **Sede** | **2,03 %** | 2288 | ≈ 0 |
| **Hora** | **1,68 %** | 631 | ≈ 0 |
| Hora × Día | 0,12 % | 43,8 | 2,8e−28 |
| Día | 0,10 % | 108 | 2,3e−25 |
| Meteo × Sede | 0,06 % | 62,1 | 3,3e−15 |
| Hora × Meteo | 0,03 % | 12,1 | 6,6e−08 |
| Hora × Sede | 0,02 % | 6,26 | 3,0e−04 |
| Día × Sede | ~0 % | 0,55 | 0,46 (n.s.) |
| Día × Meteo | ~0 % | 0,07 | 0,79 (n.s.) |
| Error | 87,7 % | | |

**Interpretación.** Con n≈99k casi todo es significativo, por lo que la lectura
correcta es por **tamaño de efecto (%varianza)**, no por p. Los tres efectos
relevantes son **Meteo, Sede y Hora**: la lluvia es el principal modulador del
throughput (la nube/lluvia degrada el enlace Ku/Ka), coherente con el hallazgo
del paper original de WetLinks. La hora del día introduce variación diurna por
carga de red. El factor Día (laboral/finde) y casi todas las interacciones son
estadísticamente significativos pero de magnitud despreciable. El 88 % de
varianza residual indica alta variabilidad intrínseca del enlace LEO no
explicada por estos factores (handovers, congestión instantánea, geometría
orbital).

**Posthoc (paso 4):** `multcompare` sobre los 4 factores principales
significativos (`figs/wetlinks/03_posthoc_*.png`). En seco el throughput mediano
es mayor y con cola baja más larga que en lluvia; Osnabrück > Enschede.

---

## 2. Campaña RIPE Atlas — Latencia RTT (ms)

**Datos:** 663 medidas ping válidas (campaña propia, 8 sondas tras AS14593
SPACEX-STARLINK, ventana 2026-05-30 → 06-08). Respuesta: `rtt_avg` (ms).
Factores de diseño: Hora (00/06/12/18), Día (laboral/finde), Destino
(intra-ASN / extra-ASN). Bloque: Probe (sonda, 8 niveles — captura la geografía).
Diseño desbalanceado: intra-ASN solo existe en 5 de las 8 sondas (target IPv6
backbone), por lo que el modelo incluye interacciones 2-vía **solo** entre
Hora/Día/Destino, evitando la singularidad Probe×Destino.

**Diagnóstico de residuos (paso 2):** se aplica **log10** (mejor de las
opciones: skewness 1,55 vs 2,86 en crudo). Los residuos quedan moderadamente
sesgados pese a la transformación, debido a la fuerte heterogeneidad geográfica
entre sondas (RTT de ~33 ms a ~345 ms) y a picos puntuales de latencia. Por
ello la conclusión clave se respalda con el test por **permutación** de `parglm`,
que no asume normalidad.

**ANOVA — términos ordenados por % de varianza (paso 3):**

| Término | % Var (SS) | F | p-valor |
|---|---|---|---|
| **Probe** (bloque, geografía) | **93,1 %** | 1518 | ≈ 0 |
| **Destino** (intra/extra-ASN) | **0,16 %** | 18,3 | **2,1e−05** |
| Hora | 0,02 % | 0,64 | 0,59 (n.s.) |
| Hora × Destino | 0,01 % | 0,36 | 0,78 (n.s.) |
| Hora × Día | ~0 % | 0,13 | 0,94 (n.s.) |
| Día × Destino | ~0 % | 0,04 | 0,85 (n.s.) |
| Día | ~0 % | 0,01 | 0,93 (n.s.) |
| Error | 5,6 % | | |

**Interpretación.** El RTT está dominado por la **ubicación de la sonda** (93 %),
como era de esperar al ser el bloque que recoge la distancia geográfica al
destino. El factor de diseño **Destino es significativo** (p=2,1e−05): los
destinos **intra-ASN** (backbone Starlink) presentan una **media marginal de RTT
ajustada por la sonda** (estimada por `multcompare` sobre log10 y
retro-transformada) ligeramente **mayor** que los **extra-ASN** — 138,0 ms
[134,9–141,2] frente a 130,5 ms [128,9–132,1] —, atribuible al encaminamiento
hacia el PoP interno. Nota: en mediana cruda el orden se invierte (intra 113 <
extra 141 ms) porque intra-ASN solo lo alcanzan las 5 sondas más cercanas; de ahí
que la comparación válida sea la ajustada por el bloque sonda.
**Ni la hora ni el día afectan al RTT** (p>0,5): a diferencia del throughput, la
latencia de Starlink es estable frente a la franja horaria, hallazgo consistente
con el paper de WetLinks (la hora afecta al throughput pero no al RTT).

**Posthoc (paso 4):** `figs/ripe/03_posthoc_Probe.png` (ordena las sondas por
RTT) y `03_posthoc_Destino.png` (confirma intra > extra, sin solape de intervalos).

---

## 3. Campaña RIPE Atlas — Jitter (ms)

**Datos:** 663 medidas (`jitter` = variación del RTT entre pings consecutivos
de cada run). Mismo diseño y modelo que el RTT (Hora, Día, Destino + bloque
Probe; interacciones 2-vía solo Hora/Día/Destino). Script: `anova_jitter_ripe.m`,
figuras en `figs/ripe_jitter/`.

**Diagnóstico (paso 2):** crudo skew 13,9 (cola muy pesada, máx ~540 ms); log10
skew 0,14 / kurt 4,70; **rango** skew −0,05 / kurt 2,04 → se selecciona la
**transformación de rango**.

**ANOVA — ordenado por % varianza (paso 3):**

| Término | % Var (SS) | F | p-valor |
|---|---|---|---|
| **Probe** (bloque, geografía) | **9,61 %** | 10,1 | 5,9e−12 |
| Hora | 0,80 % | 1,96 | 0,12 (n.s.) |
| Hora × Destino | 0,61 % | 1,50 | 0,21 (n.s.) |
| Hora × Día | 0,59 % | 1,45 | 0,23 (n.s.) |
| Día | 0,20 % | 1,46 | 0,23 (n.s.) |
| Destino | 0,07 % | 0,54 | 0,46 (n.s.) |
| Día × Destino | ~0 % | 0,03 | 0,87 (n.s.) |
| Error | 87,8 % | | |

**Interpretación.** Solo la **sonda** es significativa (confirmado por `parglm`,
p=0,001), pero explica solo el 9,6 % (vs 93 % en RTT) y con intervalos posthoc
muy solapados. Ni destino, ni hora, ni día afectan al jitter. El 88 % residual
indica que el jitter de Starlink lo domina la variabilidad intrínseca del enlace
LEO (handovers ~15 s, reconfiguración de haces), no la estructura de factores.

---

## 4. Pérdida de paquetes y alcanzabilidad

**WetLinks** (`ping_packet_loss`, 98.971 obs.): mediana 0 %, media ~0,3 %, 70 %
de ceros. Transformación **rango** (crudo skew 24,7). Script:
`anova_loss_wetlinks.m`, figuras en `figs/wetlinks_loss/`.

| Término | % Var (SS) | F | p-valor |
|---|---|---|---|
| Hora | 0,16 % | 52,1 | 1,3e−33 |
| Sede | 0,05 % | 52,0 | 5,6e−13 |
| Hora × Sede | 0,02 % | 6,46 | 2,3e−04 |
| Meteo × Sede | 0,01 % | 10,1 | 1,5e−03 |
| Meteo | ~0 % | 4,83 | 0,028 |
| Día | ~0 % | 0,55 | 0,46 (n.s.) |
| Error | 99,3 % | | |

Con n≈99k varios términos son significativos (y `parglm` los confirma) pero su
tamaño de efecto es **despreciable** (99,3 % residual). La lluvia sube la pérdida
media a 0,34 % (vs 0,30 % seco): efecto real pero marginal.

**RIPE Atlas** (`loss_pct`, 663 obs.): **degenerada** — 662 de 663 runs con 0 %
de pérdida (un único run con 33 %). Alcanzabilidad práctica ~100 %; **no procede
ANOVA** (varianza casi nula). Se documenta cualitativamente.

**Conclusión pérdida:** la alcanzabilidad de Starlink es excelente y la pérdida
no es un factor diferenciador de QoS en el rango estudiado.

---

## Conclusiones para el informe

1. **Throughput (WetLinks):** modulado principalmente por **meteorología
   (lluvia), sede y hora**; la lluvia es el factor ambiental dominante.
2. **Latencia (RIPE):** dominada por la **geografía**; el **tipo de destino
   (intra/extra-ASN)** tiene un efecto pequeño pero significativo; **hora y día
   son irrelevantes** para el RTT.
3. **Jitter (RIPE):** gobernado únicamente —y débilmente (9,6 %)— por la
   geografía de la sonda; sin efecto de destino, hora ni día. Dominado por la
   variabilidad intrínseca del enlace LEO.
4. **Pérdida/alcanzabilidad:** muy baja en WetLinks (~0,3 %, efecto de factores
   despreciable) y esencialmente nula en RIPE (~100 % alcanzabilidad). No
   discrimina la QoS.
5. **Implicación SLA:** un SLA de Starlink debería comprometer la latencia con
   relativa confianza (estable en el tiempo, dependiente solo de geografía/ruta;
   reforzado por la excelente alcanzabilidad y un jitter sin dependencia
   temporal), pero el throughput requiere cláusulas sensibles a la meteorología y
   franja horaria.

## Fuentes

- Dataset WetLinks: Laniewski et al., "WetLinks: a Large-Scale Longitudinal
  Starlink Dataset with Contiguous Weather Data", TMA 2024. Repo:
  `github.com/sys-uos/WetLinks` (CC BY-SA 4.0).
- MEDA Toolbox (`parglm`/`asca`): J. Camacho, `github.com/josecamachop/MEDA-Toolbox`.
- Campaña propia RIPE Atlas sobre AS14593 (`ripe_campaign/`, ventana
  2026-05-30/06-08); monitorización en `ripe_campaign/monitoring/`.
- Metodología: Tema 4 PERS (MUIT-UGR) y ejemplo seleccionado
  2025-AntonioAguileraGonzalez.
