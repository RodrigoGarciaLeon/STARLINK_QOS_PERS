# Tareas programadas — monitorización automática de la campaña RIPE Atlas

Este documento describe el sistema de monitorización desplegado durante los
9 días de la campaña de medidas activas (2026-05-30 → 2026-06-08 UTC). El
objetivo era detectar a tiempo incidencias operativas —probes que mueren o
enmudecen, caídas de completitud, detención de *measurements*— sin
intervención manual diaria, dado que una probe que enmudece a mitad de
campaña deja celdas vacías en el diseño factorial (lección E5 de la
bitácora de ejecución).

## Por qué dos capas

El entorno del agente automático (sandbox) **no tiene acceso de red a
`atlas.ripe.net`**: el proxy bloquea las llamadas a la API. Por tanto, la
descarga autenticada de resultados solo puede ejecutarse desde la máquina
del usuario, donde residen la API key (`.env`) y la conectividad. Esto
obliga a separar responsabilidades en dos capas.

### Capa 1 — Adquisición de datos (máquina local, `launchd`)

Un *job* de `launchd` de macOS, definido en
`CAMPANA_RIPE_ATLAS/COM_PERS_STARLINK_FETCH.plist`, ejecuta
`FETCH_RESULTS.py` cada día a las **06:00 hora local**. Cada ejecución
descarga el histórico acumulado de las 3 *measurements* y escribe un CSV
"tidy" nuevo en `CAMPANA_RIPE_ATLAS/DATA/RESULTS/ping_results_<timestamp>.csv`.
Es la única capa con acceso real a la API.

Instalación del job (en la máquina del usuario):

```bash
cp CAMPANA_RIPE_ATLAS/COM_PERS_STARLINK_FETCH.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.pers.starlink.fetch.plist
launchctl list | grep starlink   # verificar que está cargado
```

Si el Mac está dormido o apagado a las 06:00, `launchd` ejecuta el job en
el siguiente arranque (`RunAtLoad = true`). Los registros de cada ejecución
se escriben en `DATA/launchd_fetch.log` y `DATA/launchd_fetch.err.log`
(ambos en `.gitignore`).

### Capa 2 — Verificación e interpretación (tarea programada de Claude, sin red)

Una **tarea programada diaria** (07:01 hora local, una hora después de la
descarga) ejecuta `MONITOR_CHECK.py`, un script de QA que **solo lee
ficheros locales** —el CSV más reciente más `PROBES.json` y
`MEASUREMENTS.json`— y emite un informe de control en Markdown. El agente
interpreta esa salida, escribe un informe fechado, añade una línea de
veredicto a un registro acumulado, y avisa al usuario con el comando exacto
a ejecutar en su máquina si hay que actuar (por ejemplo `REPLACE_PROBE.py N`
seguido de `CREATE_MEASUREMENTS.py`).

Esta separación es deliberada: la tarea programada no necesita red porque su
única función es **diagnosticar e interpretar** los datos que la Capa 1 ya
ha descargado. Mantener la lógica de QA sin dependencias de red la hace
reproducible y robusta frente al bloqueo del proxy.

## Chequeos automáticos de `MONITOR_CHECK.py`

El script, sin dependencias externas más allá de la librería estándar de
Python, calcula y reporta en cada ejecución:

- **Completitud global**: runs observados frente a los esperados por la
  cadencia (4 runs/día × días transcurridos × celdas probe×target
  alcanzables). Umbral de aviso por debajo del 70 %.
- **Matriz de cobertura** por probe × target (RTT válidos / runs, pérdida
  media), respetando que el target IPv6 solo es alcanzable por las 5 probes
  con IPv6 nativo.
- **Probes muertas**: 0 RTT válido en toda la campaña, recomienda reemplazo.
- **Probes enmudecidas**: sin datos en las últimas ~18 h (≈3 runs) mientras
  el resto del parque sigue reportando — detección dinámica del patrón E5.
- **Pérdida alta**: celdas con pérdida media ≥ 20 % (se anotan para el
  análisis, no implican fallo de la campaña).
- **Fin de campaña**: a partir de 2026-06-08 UTC marca el cierre y propone
  arrancar el pipeline de análisis.

La lógica se validó con un conjunto de datos sintético (3 días simulados con
una probe muerta y una enmudecida); el script identificó correctamente ambos
casos y la completitud.

## Reproducir el sistema completo

1. Configurar la campaña y lanzar las *measurements* (ver
   `CAMPANA_RIPE_ATLAS/README.md`).
2. Instalar el *job* `launchd` de la Capa 1 (arriba).
3. Programar la tarea de QA de la Capa 2 para que ejecute
   `python MONITOR_CHECK.py` cada día tras la descarga, y revisar su salida.
