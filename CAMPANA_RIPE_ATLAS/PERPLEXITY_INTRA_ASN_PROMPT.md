# Prompt para Perplexity — targets intra-AS14593 (Starlink)

## Contexto

Necesito identificar destinos públicamente alcanzables (ICMP, HTTP o similar)
cuyo IP esté **dentro del ASN AS14593 (SPACEX-STARLINK)**, para usarlos como
"intra-ASN target" en una campaña RIPE Atlas.

- Origen: probes RIPE Atlas detrás de antenas Starlink, también en AS14593.
- Destino intra-ASN: lo que estoy buscando.

El objetivo es aislar la latencia de la red interna de Starlink (terminal →
estación terrena → backbone → otro endpoint) sin cruzar a Internet externo,
para contrastarla con destinos extra-ASN (Cloudflare 1.1.1.1, Google 8.8.8.8)
en un diseño factorial.

## Preguntas — devuelve cada respuesta numerada con la fuente que la respalda

1. ¿Hay **RIPE Atlas anchors** registrados actualmente en AS14593? Si sí,
   lista para cada uno: nombre, FQDN, IPv4, geolocalización aproximada.
   Verifica en https://atlas.ripe.net/anchors/.

2. ¿Existen **endpoints públicos documentados por Starlink/SpaceX** cuyas
   resoluciones actuales (DNS) caigan en prefijos anunciados por AS14593?
   Candidatos a verificar:
   - `pop.starlinkisp.net`
   - `customer.starlinkisp.net`
   - `*.starlinkisp.net` (otros subdominios)
   - Servidores de tiempo o DNS internos
   Para cada uno: hostname, IP actual, AS, geolocalización, estabilidad
   (¿es anycast? ¿cambia de IP?).

3. Si no existen targets públicos estables intra-AS14593, ¿cuál es la
   **mejor proxy alternativa** para medir latencia "interna" de Starlink?
   Por ejemplo:
   - El primer salto IP del traceroute (gateway CGNAT)
   - Estaciones terrenas conocidas con IP fija
   - Otra técnica que use la comunidad de medición

4. ¿Hay **literatura reciente** (Mohan et al. 2024 WWW, Michel et al. 2024
   IMC, LENS IMC 2023, HitchHiking, etc.) donde otros investigadores hayan
   resuelto este problema? Cita el paper y reproduce los IPs/hostnames
   concretos que utilizan, si están publicados.

5. Para cada candidato final propuesto, devuelve una ficha con:
   - hostname o IP
   - ASN verificada (con whois o BGP looking glass como `bgp.he.net`)
   - geolocalización
   - estabilidad esperada
   - limitación conocida

## Entregable final

Una lista de 2–4 targets intra-AS14593 listos para sustituir los
placeholders `pop.starlinkisp.net` / `customer.starlinkisp.net` del archivo
`config.py` de la campaña.
