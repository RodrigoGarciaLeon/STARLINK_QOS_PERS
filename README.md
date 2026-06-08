# Caracterización y modelado de la QoS de Starlink (LEO) — Caso de estudio PERS

**Análisis estadístico de la calidad de servicio de una constelación LEO
(Starlink, AS14593) bajo factores temporales, geográficos y meteorológicos,
mediante dos fuentes de datos complementarias: el dataset longitudinal
WetLinks y una campaña propia de medidas activas sobre RIPE Atlas.**

Trabajo final de la asignatura **Planificación y Explotación de Redes y
Servicios (PERS)**, Máster Universitario en Tecnologías de la
Telecomunicación, Universidad de Granada. Supervisor: **Prof. José Camacho**.

> **Informe final (PDF):** [INFORME FINAL](https://github.com/RodrigoGarciaLeon/STARLINK_QOS_PERS/blob/main/INFORME/PDF/INFORME_FINAL.pdf)
> La versión local versionada está en
> [`INFORME/PDF/INFORME_FINAL.pdf`](INFORME/PDF/INFORME_FINAL.pdf).

---

## 1. Resumen del proyecto

El proyecto audita y modela el comportamiento estocástico de la QoS de
Starlink combinando dos vías de evidencia empírica:

- **WetLinks** (fuente pasiva): dataset público y longitudinal con ~140 000
  medidas de throughput y RTT de dos sedes europeas (Osnabrück y Enschede),
  con datos meteorológicos contiguos. Permite estudiar el efecto de la
  **lluvia**, la **hora**, el **día** (laboral/finde) y la **sede**.
- **RIPE Atlas** (fuente activa): campaña propia de **ping** desde 8 probes
  Starlink reales (AS14593) hacia 3 destinos, 4 veces al día durante 9 días.
  Permite estudiar **latencia, jitter y pérdida** intra-ASN vs. extra-ASN
  por probe y destino.

El análisis estadístico sigue la rúbrica de la asignatura (visualización →
ANOVA univariante con diagnóstico de residuos → selección de términos por
MSS / % de varianza → post-hoc), con cross-checks entre tres motores
independientes (MATLAB `anovan`, MEDA Toolbox `parglm` por permutaciones, y
`statsmodels` en Python). Todas las decisiones de modelado están guiadas por
los datos y documentadas con su fuente.

## 2. Estructura del repositorio

```
STARLINK_QOS_PERS/
├── README.md                      ← este archivo
├── .gitignore
│
├── INFORME/                       Informe final (LaTeX + PDF)
│   ├── INFORME_FINAL.tex
│   ├── REFERENCES.bib
│   ├── IMAGES/                    Imágenes propias del informe
│   ├── PLANTILLA_LATEX/           Plantilla base de la asignatura
│   └── PDF/INFORME_FINAL.pdf      Compilado listo para leer
│
├── CAMPANA_RIPE_ATLAS/           Sub-experimento activo (medidas propias)
│   ├── README.md                  Guía operativa de la campaña
│   ├── BITACORA_EJECUCION.md      Diario de despliegue, errores y decisiones
│   ├── CONFIG.py                  Diseño experimental (targets, probes, cadencia)
│   ├── SELECT_PROBES.py           Selección estratificada de 8 probes
│   ├── FIND_ANCHORS.py            Descubrimiento de anchors RIPE como destinos
│   ├── PILOT_TEST.py              Validación one-off de targets antes de gastar
│   ├── CREATE_MEASUREMENTS.py     Alta de las measurements de ping
│   ├── FETCH_RESULTS.py           Descarga de resultados → CSV "tidy"
│   ├── MONITOR_CHECK.py           QA diario sin red (Capa 2, ver DOCS/)
│   ├── REPLACE_PROBE.py           Sustitución de una probe enmudecida
│   ├── COM_PERS_STARLINK_FETCH.plist   Job launchd de descarga (Capa 1)
│   ├── ENV_EXAMPLE.txt            Plantilla de .env (la API key NO se versiona)
│   ├── REQUIREMENTS.txt
│   ├── CREDIT_BALANCE.png         Evidencia del saldo de créditos concedido
│   └── DATA/                      Probes, measurements y resultados descargados
│
├── ANALISIS_DATOS/              Pipeline estadístico (rúbrica Tema 4)
│   ├── RESULTADOS_ANOVA.md        Resultados narrados con tablas y conclusiones
│   ├── ANOVA_WETLINKS.m           Throughput WetLinks
│   ├── ANOVA_LOSS_WETLINKS.m      Pérdida WetLinks
│   ├── ANOVA_RIPE.m               RTT RIPE Atlas
│   ├── ANOVA_JITTER_RIPE.m        Jitter RIPE Atlas
│   ├── WETLINKS_ANOVA.csv         Tabla tidy lista para el ANOVA (WetLinks)
│   ├── RIPE_ANOVA.csv             Tabla tidy lista para el ANOVA (RIPE)
│   └── FIGS/                      Figuras generadas (entran en el informe)
│
├── DATOS_WETLINKS/              Dataset pasivo (scripts + enlaces, sin datos pesados)
│   ├── README.md
│   ├── DOWNLOAD_LINKS.txt         De dónde descargar los ~700 MB de datos crudos
│   ├── PREPROCESSING/             Scripts de fusión/limpieza originales
│   ├── PLOTTING_SCRIPTS/
│   └── PLOTS/                     Figuras del paper original (referencia)
│
└── DOCS/
    ├── TAREAS_PROGRAMADAS_CLAUDE.md   Sistema de monitorización en 2 capas
    └── EMAILS_RIPE.md                 Correspondencia con RIPE NCC (sponsorship)
```

## 3. La campaña RIPE Atlas en cifras

| Parámetro | Valor |
|---|---|
| ASN objetivo | AS14593 (SPACEX-STARLINK) |
| Probes origen | 8 estratificadas por país: 1012950/AR, 619/AT, 3916/GB, 28911/BG, 60812/BJ, 1013071/BR, 61631/CA, 15483/CL |
| Cobertura IPv6 nativo | 5 de 8 probes |
| Destinos (targets) | 3 — 2 anchors RIPE en EE.UU. (extra-ASN) + 1 router de backbone IPv6 de Starlink (intra-ASN) |
| Cadencia | 4 runs/día (cada 6 h: 00/06/12/18 UTC), 3 paquetes ICMP/run |
| Ventana | 2026-05-30 00:00 → 2026-06-08 00:00 UTC (**9 días**) |
| Measurement IDs | 175407206, 175407208, 175407210 |
| Coste real | ≈ 2 592 créditos (de 1 000 000 concedidos por sponsorship) |

El diseño original (4 destinos, 14 días, IPs de Cloudflare/Google y de
cliente) se modificó **a partir de la validación empírica del pilot**: las
IPs públicas chocan con la cuota global de "25 measurements concurrentes",
las IPs de cliente residencial no son alcanzables por ICMP, y una probe
`Connected` puede enmudecer en silencio. Todo el razonamiento, con sus
causas y resoluciones, está en
[`CAMPANA_RIPE_ATLAS/BITACORA_EJECUCION.md`](CAMPANA_RIPE_ATLAS/BITACORA_EJECUCION.md).

### Créditos RIPE y correspondencia

La cuenta partía de saldo cero. Se solicitó un sponsorship académico a
`atlas-help@ripe.net` (proyecto, supervisor, plan de medidas) y RIPE NCC
concedió 1 000 000 de créditos en menos de un día laborable. El intercambio
de correos completo está en [`DOCS/EMAILS_RIPE.md`](DOCS/EMAILS_RIPE.md) y la
captura del saldo en `CAMPANA_RIPE_ATLAS/CREDIT_BALANCE.png`.

### Monitorización con tareas programadas

Durante los 9 días se desplegó un sistema de monitorización en **dos capas**:
un *job* `launchd` que descarga resultados a las 06:00 (única capa con
acceso a la API), y una **tarea programada de QA** que a las 07:01 interpreta
los datos sin red y avisa de incidencias accionables. El diseño y la
justificación están en
[`DOCS/TAREAS_PROGRAMADAS_CLAUDE.md`](DOCS/TAREAS_PROGRAMADAS_CLAUDE.md).

## 4. Cómo replicar el trabajo

### 4.1 Reproducir la campaña de medidas activas

```bash
cd CAMPANA_RIPE_ATLAS
python3 -m venv venv && source venv/bin/activate
pip install -r REQUIREMENTS.txt
cp ENV_EXAMPLE.txt .env          # pega tu UUID de RIPE Atlas en .env

python SELECT_PROBES.py          # 8 probes Starlink estratificadas → DATA/PROBES.json
python PILOT_TEST.py             # valida los targets antes de gastar créditos
python CREATE_MEASUREMENTS.py    # da de alta las 3 measurements de ping
python FETCH_RESULTS.py          # descarga → DATA/RESULTS/ping_results_<ts>.csv
```

Para la monitorización diaria automática, ver
[`DOCS/TAREAS_PROGRAMADAS_CLAUDE.md`](DOCS/TAREAS_PROGRAMADAS_CLAUDE.md).
Detalle de cada paso en [`CAMPANA_RIPE_ATLAS/README.md`](CAMPANA_RIPE_ATLAS/README.md).

### 4.2 Reproducir el análisis estadístico (MATLAB R2025b)

Requiere la *Statistics and Machine Learning Toolbox* y, opcionalmente, la
[MEDA Toolbox](https://github.com/josecamachop/MEDA-Toolbox) para el
cross-check por permutaciones. Las tablas de entrada ya están versionadas.

```matlab
cd ANALISIS_DATOS
ANOVA_WETLINKS        % throughput WetLinks  → FIGS/WETLINKS/
ANOVA_LOSS_WETLINKS   % pérdida WetLinks     → FIGS/WETLINKS_LOSS/
ANOVA_RIPE            % RTT RIPE Atlas       → FIGS/RIPE/
ANOVA_JITTER_RIPE     % jitter RIPE Atlas    → FIGS/RIPE_JITTER/
```

Cada script localiza sus rutas con `mfilename('fullpath')`, así que funciona
sin editar rutas absolutas. Lee `*_ANOVA.csv` de su propia carpeta y escribe
las figuras en `FIGS/`. Resultados narrados en
[`ANALISIS_DATOS/RESULTADOS_ANOVA.md`](ANALISIS_DATOS/RESULTADOS_ANOVA.md).

### 4.3 Obtener los datos crudos de WetLinks (opcional)

Los ~700 MB de datos crudos **no se versionan** (ver `.gitignore`). La tabla
ya procesada y lista para el ANOVA (`ANALISIS_DATOS/WETLINKS_ANOVA.csv`) es
suficiente para reproducir los resultados. Si quieres rehacer el
preprocesado desde cero, descarga el dataset original con los enlaces de
[`DATOS_WETLINKS/DOWNLOAD_LINKS.txt`](DATOS_WETLINKS/DOWNLOAD_LINKS.txt) y
ejecuta los scripts de `DATOS_WETLINKS/PREPROCESSING/`.

### 4.4 Compilar el informe

```bash
cd INFORME
latexmk -pdf INFORME_FINAL.tex
```

El `.tex` toma las figuras de `../ANALISIS_DATOS/FIGS/` y de `IMAGES/`
(definido en `\graphicspath`), por lo que compila dentro de la estructura
del repositorio sin ajustes.

## 5. Convención de nombres

El repositorio sigue **MAYÚSCULAS con separador `_`** para directorios,
documentos, scripts y datos. Las extensiones se mantienen en minúscula
(`.py`, `.m`, `.tex`, `.csv`, …), que es la convención universal. Al
renombrar el código se actualizaron todas las referencias internas para que
nada se rompa: los `import` de Python (`from CONFIG import …`), las rutas de
lectura/escritura de los scripts MATLAB, el `\graphicspath` y los
`\includegraphics` del informe, y las rutas del *job* `launchd`. El nombre de
los ficheros de figura generados por los scripts (p. ej.
`03_posthoc_Hora_x_Meteo.pdf`) se conserva tal cual los produce MATLAB para
garantizar la correspondencia exacta entre script, figura e informe.

## 6. Qué NO está en el repositorio (y por qué)

- **`.env` con la API key de RIPE Atlas** — secreto; vive solo en local.
  Usa `ENV_EXAMPLE.txt` como plantilla.
- **Entornos virtuales (`venv/`) y cachés (`__pycache__/`)** — se regeneran.
- **Datos crudos de WetLinks (~700 MB)** — se descargan con el enlace
  oficial; la tabla procesada sí está incluida.
- **Artefactos de compilación de LaTeX** (`.aux`, `.log`, …) — se regeneran
  con `latexmk`; el PDF final sí está incluido.

## 7. Fuentes y referencias principales

- **WetLinks**: Laniewski et al., *WetLinks: A Large-Scale Longitudinal
  Starlink Dataset with Contiguous Weather Data*, TMA 2024.
  [arXiv:2402.16448](https://arxiv.org/abs/2402.16448) — repositorio
  `sys-uos/WetLinks` (CC BY-SA 4.0).
- **Metodología multivariante**: Camacho et al., *VASCA*, Bioinformatics
  39(1):btac795, 2023 — MEDA Toolbox.
- **RIPE Atlas**: plataforma de medición de RIPE NCC (https://atlas.ripe.net).
