# Bitácora de ejecución — Campaña RIPE Atlas Starlink

*Documento de trabajo que recoge la implementación, los problemas
encontrados, sus causas y las decisiones de diseño. Material directo para
la Sección IV "Ejecución del Experimento" del Informe Preliminar.*

---

## 1. Resumen ejecutivo

Implementación del sub-experimento activo descrito en la Entrega 2 (8
probes Starlink × 4 destinos × 4 medidas/día × 14 días) sobre la API REST
v2 de RIPE Atlas. El despliegue ha consistido en una suite de scripts
Python autónomos (`select_probes.py`, `create_measurements.py`,
`fetch_results.py`, `pilot_test.py`, `find_anchors.py`) que generan,
ejecutan y descargan las measurements de forma reproducible.

El diseño original (4 targets: 2 intra-ASN + 2 extra-ASN, los segundos
sobre Cloudflare 1.1.1.1 y Google 8.8.8.8) ha sido **modificado a partir
de la validación empírica del pilot** por cinco hallazgos operativos que
no eran obvios *a priori*. El diseño final consta de **3 targets** (2
anchors RIPE en EE.UU. + 1 router de backbone Starlink IPv6) y **8 probes**
(7 originales + 1 reemplazo europeo: la probe muda 1001356/BE sustituida por
la 3916/GB, validada con ping one-off). La campaña final dura **9 días** y
cuesta aproximadamente **2.592 créditos**.

---

## 2. Cronología del despliegue

| Hito | Detalle |
|------|---------|
| T0 | Diseño en Entrega 2 — 8 probes, 4 targets, 14 días, 6h interval. |
| T1 | Implementación de la suite Python (`config.py`, `select_probes.py`, etc.). |
| T2 | Solicitud de targets intra-ASN AS14593 a Perplexity — bibliografía Wang et al. 2024. |
| T3 | Primer despliegue → `create_measurements.py` acepta el POST pero la cuenta tenía 0 créditos. |
| T4 | Solicitud de *sponsorship* académico a `atlas-help@ripe.net`; concedidos 1 000 000 créditos. |
| T5 | Pilot one-shot v1 — 4 targets, modo `is_oneoff=True`, coste teórico 96 créditos. |
| T6 | Pilot v1 falla parcialmente: 2 errores de cuota global, 1 target con 100 % pérdida. |
| T7 | Re-diseño de TARGETS: anchors RIPE en lugar de Cloudflare/Google; descarte de starlink-gateway. |
| T8 | Pilot v2 — los 2 anchors funcionan, el backbone IPv6 funciona, el plan B IPv4 (Lagos) falla. |
| T9 | Diseño final consolidado a 3 targets y 8 probes (con reemplazo de la probe 1001356). |
| T10 | `replace_probe.py`: la probe muda 1001356/BE se sustituye por la 3916/GB (IPv6 nativo en AS14593, validada con ping one-off). Cobertura IPv6 4/8 → 5/8. |
| T11 | Lanzamiento de la campaña final (`create_measurements.py`): 3 measurements (175407206, 175407208, 175407210), ventana 2026-05-30 00:00 → 2026-06-08 00:00 UTC = **9 días**. |
| T12 | Despliegue del monitoreo diario en dos capas: job `launchd` (descarga 06:00) + tarea programada de QA (`monitor_check.py`, 07:01). Ver Sección 7. |

---

## 3. Errores encontrados, causas y resoluciones

### E1 — Saldo de créditos cero

* **Síntoma.** La API responde HTTP 400 con el detalle *"You do not have
  enough credit to schedule this measurement"* en los 4 POST de
  `create_measurements.py`.
* **Causa.** RIPE Atlas exige que el coste estimado de la *measurement*
  esté disponible en el momento del *schedule*; los créditos no se
  obtienen automáticamente al registrar la cuenta. Las vías para
  conseguirlos son: hostear una probe física (ingreso pasivo), ser
  miembro LIR de RIPE NCC, recibir transferencias de otro usuario, o
  solicitar un *sponsorship* académico.
* **Resolución.** Solicitud formal a `atlas-help@ripe.net` describiendo
  el proyecto, supervisor (Prof. José Camacho, UGR), objetivo
  metodológico y plan de medidas. RIPE NCC concedió 1 000 000 créditos
  (≈ 250 × el coste estimado de la campaña completa) en menos de un día
  laborable, lo que confirma que el programa de sponsorship académico
  está activo y es accesible.
* **Aprendizaje metodológico.** El coste en créditos debe presupuestarse
  *antes* del diseño de la campaña; los créditos son un recurso real con
  contabilidad propia y no son fungibles entre cuentas sin solicitud
  expresa.

### E2 — Cuota global *"25 concurrent measurements towards the same target"*

* **Síntoma.** Los POST para `1.1.1.1` (Cloudflare) y `8.8.8.8` (Google)
  devuelven HTTP 400 con el código de error 102 y el mensaje
  *"We do not allow more than 25 concurrent measurements towards the
  same target"*.
* **Causa.** Es una cuota **global** del sistema RIPE Atlas, no de la
  cuenta del usuario. Las direcciones IPv4 muy populares como los
  resolutores anycast de Cloudflare y Google están permanentemente al
  límite porque numerosos usuarios mantienen *measurements* recurrentes
  contra ellas. La cuota protege a estos servicios públicos del
  desbordamiento de tráfico de medida.
* **Resolución.** Cambio de los dos *targets* extra-ASN a **RIPE Atlas
  anchors**: `192.1.110.32` (us-jhy-as11488, Cambridge, AS11488) y
  `128.164.88.178` (us-dca-as11039, Washington DC, AS11039). Los
  *anchors* están específicamente diseñados como destinos de medición y
  tienen cuotas mucho más generosas (no están afectados por el límite de
  25 concurrentes). Para descubrir candidatos se ha desarrollado el
  script `find_anchors.py`, que consulta `/api/v2/anchors/` y devuelve
  una lista estratificada por AS.
* **Aprendizaje metodológico.** Para campañas formales conviene preferir
  RIPE Atlas anchors a direcciones IP arbitrarias aunque sean populares,
  no solo por la cuota sino porque los anchors están operados con SLA
  por la comunidad de medición y ofrecen mejor estabilidad y
  metadatos asociados (ASN, geolocalización, RIR).

### E3 — Target intra-ASN IPv6 `starlink-gateway` no alcanzable

* **Síntoma.** El IPv6 `2620:134:b0fe:251::6` (sugerido por la
  bibliografía como router de gateway/backbone de Starlink) devuelve
  100 % de pérdida desde las 4 probes con conectividad IPv6 en AS14593.
* **Causa.** La dirección pertenece al bloque
  `2620:134:b0fe:x::y` que Wang et al. (2024) identifican como
  *direcciones internas de gateway*, no como routers de backbone. Estas
  direcciones forman parte del esquema de direccionamiento IPv6 con
  correspondencia 1-a-1 al CGNAT `172.16.x.y` y, en consecuencia, no son
  alcanzables desde fuera del PoP donde residen ni responden a ICMP
  externo aun cuando el bloque /48 esté anunciado por BGP.
* **Resolución.** Descarte del *target* y conservación únicamente del
  router de backbone `2620:134:b0ff::c2` (`host.starlinkisp.net`), que sí
  está pensado para tránsito externo y respondió a 4/4 probes con RTT
  estable en dos pilots consecutivos (CA 26-39 ms, AT 102-128 ms,
  BR 189-216 ms, CL 201-217 ms).
* **Aprendizaje metodológico.** La existencia de un IP en un bloque
  anunciado por BGP no implica que sea un *target* válido para medida
  ICMP externa. Cada candidato debe validarse empíricamente con un pilot
  antes de confiarse a una campaña larga. La distinción entre routers de
  backbone (`/b0ff::`) y direcciones de gateway interno (`/b0fe::`)
  derivada de Wang et al. resulta operativamente decisiva.

### E4 — Target intra-ASN IPv4 *customer Lagos* descartado

* **Síntoma.** El IPv4 `102.215.57.92`
  (`customer.lgosnga1.pop.starlinkisp.net`, abonado Starlink real en
  Nigeria) devuelve 0/7 respuestas en el pilot. Además no responde
  tampoco a ping local desde la red eduroam UGR (5/5 *Request timeout*).
* **Causa.** Tres factores concurrentes: (i) los CPE Starlink filtran
  por defecto ICMP entrante hacia los clientes; (ii) la asignación de
  IP a abonado es DHCP y puede cambiar; (iii) el abonado concreto puede
  haberse dado de baja o estar fuera de servicio. La consecuencia es que
  *cualquier* IP de cliente Starlink es un *target* intrínsecamente
  inestable, incluso si pertenece al ASN correcto.
* **Resolución.** Descarte del *target*. Se descarta también la
  estrategia general de usar IPs de cliente como proxy intra-ASN. El
  diseño final pasa a tener F5 desbalanceado **2 extra-ASN : 1
  intra-ASN**, lo que ASCA/VASCA tolera sin pérdida de validez.
* **Aprendizaje metodológico.** Las direcciones IP de clientes
  residenciales **no son targets viables** para campañas formales por
  razones combinadas de filtrado ICMP, rotación DHCP y disponibilidad
  del abonado. El único target intra-ASN sostenible identificado en este
  proyecto es el router de backbone IPv6.

### E5 — Probe `1001356` (BE) silenciosamente colgada

* **Síntoma.** La probe `1001356` (Bélgica), seleccionada en el
  estratificado inicial, no devuelve resultados en ninguna de las 3
  *measurements* del pilot v2, mientras las 7 restantes responden con
  normalidad. RIPE Atlas la sigue marcando como `Connected` en el filtro
  de la API.
* **Causa.** El estado `Connected` indica únicamente que la probe ha
  hecho *check-in* recientemente con la infraestructura de RIPE Atlas,
  no que sea capaz de ejecutar medidas activas. Posibles causas
  específicas: degradación del enlace, NAT/firewall del CPE bloqueando
  el outbound, o probe en estado degradado a la espera de
  reaprovisionamiento. La probe está operativa para el *control plane*
  pero no para el *data plane*.
* **Resolución.** Reemplazo manual de la probe `1001356` por otra del
  pool europeo (DE 13 probes, FR 9, GB 7, IT 5, NL 1) mediante el
  helper `replace_probe.py`. Se mantiene la diversidad geográfica
  europea y el total de 8 probes.
* **Aprendizaje metodológico.** El filtro `status_name=Connected` de la
  API es **condición necesaria pero no suficiente**. La validación
  empírica de cada probe mediante un pilot one-shot debe formar parte
  obligatoria del protocolo de despliegue de cualquier campaña RIPE
  Atlas.

---

## 4. Diseño experimental final consolidado

### Probes (origen)

8 probes RIPE Atlas estratificadas por país desde el pool de 122 conectadas
en AS14593:

* AR (1012950), AT (619), BG (28911), BJ (60812), BR (1013071), CA (61631),
  CL (15483) y GB (3916, "Llain-yr-Esgob" — reemplazo europeo de la probe
  muda 1001356/BE, seleccionado y validado por `replace_probe.py`).

De ellas, **5 disponen de IPv6 nativo en AS14593** (AT, BR, CA, CL, GB); las
otras 3 solo IPv4. La cobertura de cada *target* depende por tanto de la
familia de direcciones que usa. El reemplazo 3916/GB, al tener IPv6 nativo,
aumenta la cobertura del *target* intra-ASN IPv6 respecto al diseño previo
(4/8 → 5/8).

### Targets (destino)

| Target | IP / Hostname | Familia | Tipo F5 | ASN | Validación |
|---|---|---|---|---|---|
| anchor-us-cambridge | 192.1.110.32 | IPv4 | extra-ASN | AS11488 | Pilot v2 — 7/8 OK |
| anchor-us-washington | 128.164.88.178 | IPv4 | extra-ASN | AS11039 | Pilot v2 — 7/8 OK |
| starlink-backbone-pop | 2620:134:b0ff::c2 | IPv6 | intra-ASN | AS14593 | Pilot v1 + v2 — 4/4 OK, RTT estable |

### Parámetros temporales

* **Duración**: 9 días (2026-05-30 00:00 → 2026-06-08 00:00 UTC).
* **Intervalo de ping**: 21 600 s (6 h), alineado con los 4 niveles del
  factor F1 (00, 06, 12, 18 UTC).
* **Inicio**: próximo 00:00 UTC.
* **Modo**: `is_oneoff = False` (ongoing).
* **Por ping run**: 3 paquetes ICMP, tamaño 48 B.

### Coste

3 *measurements* × 8 probes × 4 runs/día × 9 días × 3 cr/run ≈
**2 592 créditos**, con margen de 1 000 000 disponible (factor ≈386×).

### Mapeo factor → columna en el dataset

| Factor del diseño (Entrega 2) | Columna del CSV resultante |
|---|---|
| F1 — Hora del día | `hour_utc` (agregable a 00/06/12/18) |
| F2 — Día de la semana | `is_weekend` |
| F4 — Localización/probe | `probe_id` |
| F5 — Tipo de destino | `target_type` (intra-asn / extra-asn) |

F3 (meteo) no aplica a este sub-experimento; se incorpora en la fase de
análisis combinado con el dataset WetLinks, que sí instrumenta meteo
co-localizada.

---

## 5. Lecciones metodológicas transferibles

Cinco aprendizajes operativos que conviene fijar como protocolo para
campañas futuras sobre RIPE Atlas:

1. **Pilot one-shot obligatorio antes de toda campaña larga.** Con
   ~96 créditos se validan los 4 *targets* y las 8 probes en menos de 5
   minutos, lo que evita gastar miles de créditos en una campaña con
   *targets* inválidos o probes mudas. Este pilot debe ejecutarse cada
   vez que cambie cualquier elemento del diseño (probe, target, AF).
2. **Cuotas de RIPE Atlas son operativamente relevantes.** El límite de
   25 *measurements* concurrentes por *target* y el límite de 100
   *measurements* simultáneas por cuenta no aparecen en el diseño
   metodológico pero condicionan la implementación. Anchors RIPE están
   exentos del primer límite.
3. **Validación bibliográfica ≠ validación empírica.** Un IP citado en
   un paper como router de backbone puede no responder a ICMP externo
   (caso E3) o puede haber cambiado de función. La biblio acota el
   espacio de búsqueda; el pilot confirma cada candidato.
4. **IPs residenciales no son targets viables.** Tres causas
   independientes (filtro ICMP, rotación DHCP, baja del abonado) las
   hacen inestables. Targets fijos: anchors RIPE y routers de
   infraestructura claramente identificados.
5. **`status=Connected` no garantiza que la probe mida.** Debe
   verificarse cada probe seleccionada con el pilot. La estratificación
   geográfica es necesaria pero no suficiente.

---

## 6. Estado de la campaña

* Pilot v1 (4 targets): completado, 2 errores de diseño identificados
  (E2, E3).
* Pilot v2 (4 targets revisados): completado, 1 error operativo (E4) y 1
  error de probe (E5) identificados.
* Diseño consolidado: 3 targets, 8 probes (probe muda `1001356`/BE sustituida
  por `3916`/GB mediante `replace_probe.py`, validada con ping one-off).
* **Campaña final LANZADA** (T11): `create_measurements.py` creó 3
  measurements en modo ongoing:
  - `175407206` — anchor-us-cambridge (192.1.110.32, IPv4, extra-ASN).
  - `175407208` — anchor-us-washington (128.164.88.178, IPv4, extra-ASN).
  - `175407210` — starlink-backbone-pop (2620:134:b0ff::c2, IPv6, intra-ASN).
  - Ventana: **2026-05-30 00:00 → 2026-06-08 00:00 UTC (9 días)**, intervalo
    6 h (4 runs/día), 3 paquetes ICMP de 48 B por run.
* **Acciones pendientes durante la campaña**:
  - `python fetch_results.py` periódicamente (genera un CSV nuevo cada vez)
    para monitorizar e ir consolidando el dataset durante los 9 días.
  - Tras el cierre (≥ 2026-06-08), descarga final y arranque del pipeline de
    análisis (boxplot → ANOVA univariante con diagnóstico → posthoc por MSS →
    VASCA multivariante).

---

## 7. Monitoreo diario de la campaña

Durante los 9 días de medición se ha desplegado un sistema de monitoreo
automático en **dos capas**, diseñado para detectar a tiempo incidencias
operativas (probes que mueren o enmudecen, caídas de completitud,
detención de measurements) sin intervención manual diaria.

### 7.1 Motivación

La lección E5 (una probe `Connected` puede dejar de medir silenciosamente)
implica que la campaña no es "lanzar y olvidar": una probe que enmudece a
mitad de los 9 días deja celdas vacías en el diseño factorial. El monitoreo
diario permite detectarlo y, si procede, reemplazar la probe y relanzar
antes de perder días de datos.

### 7.2 Restricción de red y arquitectura resultante

El entorno de ejecución del agente automático (sandbox) **no tiene acceso a
`atlas.ripe.net`**: el proxy bloquea las llamadas a la API de RIPE Atlas.
Por tanto, la descarga autenticada de resultados y el relanzamiento de
measurements solo pueden ejecutarse desde la máquina del usuario, donde
residen la API key (`.env`) y la conectividad. Esto obliga a separar el
sistema en dos capas con responsabilidades distintas:

* **Capa 1 — Adquisición de datos (máquina local, `launchd`).** Un *job*
  `launchd` de macOS (`com.pers.starlink.fetch.plist`) ejecuta
  `fetch_results.py` cada día a las 06:00 hora local. Cada ejecución
  descarga el histórico acumulado de las 3 measurements y escribe un CSV
  "tidy" nuevo en `data/results/ping_results_<ts>.csv`. Es la única capa con
  acceso real a la API.

* **Capa 2 — Verificación e interpretación (tarea programada, sin red).**
  Una tarea diaria (07:01 hora local, 1 h después de la descarga) ejecuta
  `monitor_check.py`, que **solo lee ficheros locales** (el CSV más
  reciente + `probes.json` + `measurements.json`) y emite un informe de QA.
  El agente interpreta esa salida, escribe un informe fechado en
  `monitoring/<fecha>.md`, añade una línea de veredicto a
  `monitoring/monitor_log.md`, y avisa al usuario con el comando exacto a
  ejecutar en su máquina si hay que actuar (p. ej. `replace_probe.py N`
  seguido de `create_measurements.py`).

### 7.3 Chequeos automáticos (`monitor_check.py`)

El script de QA, sin dependencias externas más allá de la librería estándar,
calcula y reporta:

* **Completitud global**: runs observados frente a los esperados por la
  cadencia (4 runs/día × días transcurridos × celdas probe×target
  alcanzables). Umbral de aviso < 70 %.
* **Matriz de cobertura** por probe × target (RTT válidos / runs, pérdida
  media), respetando que el target IPv6 solo es alcanzable por las 5 probes
  con IPv6 nativo.
* **Probes muertas**: 0 RTT válido en toda la campaña → recomienda reemplazo.
* **Probes enmudecidas**: sin datos en las últimas ~18 h (≈3 runs) mientras
  el resto del parque sigue reportando — detección dinámica del patrón E5.
* **Pérdida alta**: celdas con pérdida media ≥ 20 % (se anotan para el
  análisis, no implican fallo de la campaña).
* **Fin de campaña**: a partir de 2026-06-08 UTC marca el cierre y propone
  arrancar el pipeline de análisis.

La lógica se validó con un conjunto de datos sintético (3 días simulados con
una probe muerta y una enmudecida); el script identificó correctamente ambos
casos y la completitud.

### 7.4 Aprendizaje metodológico

El monitoreo continuo es parte del protocolo de una campaña formal, no un
extra opcional: convierte la lección reactiva E5 en una salvaguarda
proactiva. La separación adquisición/verificación, motivada aquí por una
restricción de red, es además una buena práctica general — desacopla la
parte con credenciales y acceso a la API de la parte de análisis, que puede
correr en cualquier entorno aislado.

---

## 8. Mapeo de este documento al Informe Preliminar

Esta bitácora cubre el contenido exigido por la rúbrica de la **Sección
IV "Ejecución del Experimento"** del Informe Preliminar:

* *Discusión detallada de la experimentación implementada* →
  Sección 4 (Diseño consolidado) + Sección 1 (Resumen).
* *Orden y detalles de ejecución* → Sección 2 (Cronología) +
  Sección 6 (Estado) + Sección 7 (Monitoreo).
* *Limitaciones* → Sección 3 (Errores y resoluciones) +
  Sección 5 (Lecciones metodológicas).

Las cinco lecciones de la Sección 5 se prestan especialmente bien a una
*Discusión de limitaciones* honesta, que valoriza el rigor metodológico
del trabajo y demuestra control sobre el proceso de medida.
