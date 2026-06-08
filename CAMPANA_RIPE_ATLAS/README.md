# Campaña RIPE Atlas — Starlink QoS (PERS, MUIT-UGR)

Sub-experimento activo del proyecto PERS. 8 probes Starlink × 4 destinos
(2 intra-ASN, 2 extra-ASN) × 4 medidas/día × 14 días, alineado con el
diseño factorial de Entrega 2.

## Prerrequisitos

1. **Cuenta RIPE Atlas con créditos.** ~6.000 créditos para la campaña
   parcial de ping; más si añades traceroute (no incluido aquí, ver §
   "Extensiones" abajo).
2. **API key** con scope `measurement-create`. Crear en
   <https://atlas.ripe.net/keys/> y pegar el UUID en `.env`.
3. **Python 3.10+** local.

## Instalación

```bash
cd ripe_campaign
python3 -m venv .venv
source .venv/bin/activate
pip install -r REQUIREMENTS.txt
cp ENV_EXAMPLE.txt .env
# editar .env y poner ATLAS_API_KEY=<uuid>
```

## Workflow

### Paso 0 — Sanity check de los targets

Los targets intra-ASN ya están **verificados con Perplexity** (Wang et al.
2024 + RIPEstat): dos routers IPv6 del backbone Starlink (`2620:134:b0ff::c2`
y `2620:134:b0fe:251::6`), ambos dentro de AS14593.

Son routers de infraestructura, no servidores de medida, así que pueden
rate-limitar ICMP. Verifica desde tu máquina antes de gastar créditos:

```bash
ping -c 5 -6 2620:134:b0ff::c2
ping -c 5 -6 2620:134:b0fe:251::6
ping -c 5 1.1.1.1
ping -c 5 8.8.8.8
```

Si los IPv6 no responden desde tu casa (probable si no tienes IPv6 nativo),
no pasa nada — lo importante es que respondan desde las probes RIPE Atlas
de Starlink, que sí tienen IPv6 nativo en AS14593. El test real lo hace el
pilot del Paso 4.

Si quieres añadir el plan B IPv4 (cliente real en Lagos), descomenta el
bloque `starlink-customer-lagos` en `CONFIG.py`.

### Paso 1 — Seleccionar 8 probes Starlink

```bash
python SELECT_PROBES.py
```

Llama a `/api/v2/probes/?asn_v4=14593&status_name=Connected`, muestra la
distribución por país y guarda 8 probes estratificadas (round-robin
geográfico, semilla fija) en `DATA/PROBES.json`.

Inspecciona el output: si el reparto por país no te convence, edita
manualmente `DATA/PROBES.json` antes de continuar.

### Paso 2 — Crear las measurements

```bash
python CREATE_MEASUREMENTS.py
```

POSTea 4 specs de **ping ongoing** (uno por target), cada una con las 8
probes como sources, intervalo 6 h, inicio en el **próximo 00:00 UTC** y
duración 14 días.

Coste estimado: 4 × 8 × 4 × 14 × 3 ≈ **5.376 créditos** (pings con 3
paquetes/run).

Los `measurement_id` se guardan en `DATA/MEASUREMENTS.json`. Apunta el
fichero — sin él no se pueden descargar los resultados.

### Paso 3 — Descargar resultados

Puede lanzarse en cualquier momento (durante o tras la campaña). Cada
ejecución crea un CSV nuevo:

```bash
python FETCH_RESULTS.py
```

Salida: `DATA/RESULTS/ping_results_<timestamp>.csv` con columnas:
`timestamp, datetime_utc, hour_utc, weekday, is_weekend, probe_id,
target_label, target_type, expected_asn, rtt_min, rtt_avg, rtt_max,
jitter, n_sent, n_received, loss_pct`.

Esa tabla "tidy" es la entrada directa al pipeline MEDA Toolbox del Plan
de Análisis (paso 1 boxplot, paso 2 ANOVA univariante, …).

## Tamaño esperado del dataset final

- 4 targets × 8 probes × 4 runs/día × 14 días = **1.792 filas**
- Si la lluvia/condiciones no son uniformes, algunas celdas tendrán más
  réplicas que otras; la decorrelación se comprueba con la ACF antes del
  ANOVA univariante.

## Extensiones (no incluidas por defecto)

- **Traceroute**: descomentar y replicar `build_ping_spec` con
  `type="traceroute"`, `protocol="ICMP"`, `interval=86400` (1/día) para
  no disparar el coste. Cada result ≈ 60 créditos.
- **Más probes**: subir `N_SOURCE_PROBES` en `CONFIG.py`. El coste
  escala linealmente.
- **Más duración**: subir `CAMPAIGN_DAYS`.

## Estructura de archivos

```
CAMPANA_RIPE_ATLAS/
├── README.md                       ← este archivo
├── BITACORA_EJECUCION.md           diario de despliegue, errores y decisiones
├── REQUIREMENTS.txt
├── ENV_EXAMPLE.txt                 ← copiar a .env y rellenar
├── CONFIG.py                       ← TARGETS + parámetros
├── SELECT_PROBES.py                paso 1 — selección de probes
├── FIND_ANCHORS.py                 descubrimiento de anchors RIPE
├── PILOT_TEST.py                   validación one-off de targets
├── CREATE_MEASUREMENTS.py          paso 2 — alta de measurements
├── FETCH_RESULTS.py                paso 3 — descarga de resultados
├── MONITOR_CHECK.py                QA diario sin red
├── REPLACE_PROBE.py                sustitución de probe enmudecida
├── COM_PERS_STARLINK_FETCH.plist   job launchd de descarga
├── PERPLEXITY_INTRA_ASN_PROMPT.md  prompt para verificar targets intra-ASN
├── CREDIT_BALANCE.png              evidencia del saldo concedido
└── DATA/
    ├── PROBES.json                 (generado por SELECT_PROBES.py)
    ├── MEASUREMENTS.json           (generado por CREATE_MEASUREMENTS.py)
    └── RESULTS/
        └── ping_results_<ts>.csv   (generado por FETCH_RESULTS.py)
```

## Mapeo del dataset al diseño experimental (Entrega 2)

| Factor      | Columna del CSV                     |
|-------------|-------------------------------------|
| F1 — Hora   | `hour_utc` (agrupar en 00/06/12/18) |
| F2 — Día    | `is_weekend`                        |
| F4 — Probe  | `probe_id`                          |
| F5 — Destino| `target_type` (intra/extra)         |

(F3 meteo no aplica a este sub-experimento; se enriquece con WetLinks
en el análisis multivariante combinado.)

## Comprobaciones recomendadas antes de lanzar

- [ ] `.env` tiene `ATLAS_API_KEY` válida y con scope `measurement-create`.
- [ ] `DATA/PROBES.json` tiene 8 entradas; idealmente con `asn_v6` = 14593
      en al menos 4–5 de ellas (el script avisa del recuento).
- [ ] Sanity ping local a los 4 targets (paso 0); al menos 2 de los 4 deben
      responder desde tu máquina para tener confianza.
- [ ] Créditos suficientes en la cuenta (al menos 6.000 para la versión parcial).
- [ ] La hora actual UTC permite que el `start_time` (próximo 00:00 UTC)
      llegue con margen ≥ 1 h sobre el momento de la creación, requisito
      blando de la API.

## Plan recomendado: pilot antes del full

Antes de lanzar 14 días de campaña, gasta 100 créditos en un pilot:

1. Editar temporalmente `CONFIG.py`: `CAMPAIGN_DAYS = 1`, `PING_INTERVAL_SEC = 3600`
   (1 ping/hora durante 1 día = 24 runs × 8 probes × 4 targets × 3 cr ≈ 2.300 cr,
   o aún menos si subes el intervalo a 6h).
2. `python CREATE_MEASUREMENTS.py` y esperar 1–2 horas.
3. `python FETCH_RESULTS.py` y abrir el CSV. Verifica que tienes filas con
   `rtt_avg` no nulo para los 4 targets desde al menos varias probes.
4. Si todo va bien: cancela las measurements en
   <https://atlas.ripe.net/measurements/> (para no seguir gastando), restaura
   `CAMPAIGN_DAYS = 14` y `PING_INTERVAL_SEC = 21600`, y vuelve a lanzar
   `CREATE_MEASUREMENTS.py` para la campaña real.
