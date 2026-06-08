# Correspondencia con RIPE NCC — sponsorship de créditos RIPE Atlas

La campaña de medidas activas se ejecutó sobre la plataforma **RIPE Atlas**,
que cobra cada *measurement* en créditos. La cuenta partía de saldo cero
(los créditos no se conceden automáticamente al registrarse), por lo que se
solicitó un **sponsorship académico** a RIPE NCC desde el correo de
estudiante `rodrigarcia@correo.ugr.es`. La solicitud describía el proyecto,
el supervisor (Prof. José Camacho, NESG / Universidad de Granada), el objetivo
metodológico y el plan de medidas, y pedía formalmente **15 000 créditos**.
RIPE NCC (Lia Hestina) respondió transfiriendo **1 000 000 de créditos** —muy
por encima de lo solicitado— en menos de un día laborable, e invitó a
compartir los resultados con la comunidad (lista de correo de RIPE Atlas y
RIPE Labs).

El coste real de la campaña final fue de aproximadamente **2 592 créditos**
(3 *measurements* × 8 probes × 4 runs/día × 9 días × 3 paquetes ICMP).

A continuación se reproduce el intercambio de correos completo con RIPE NCC,
como evidencia de la trazabilidad del recurso utilizado.

---

## 1. Correo enviado — solicitud de sponsorship

> **Para:** RIPE Atlas team (atlas-help@ripe.net)
> **De:** rodrigarcia@correo.ugr.es (correo de estudiante UGR)

```
Dear RIPE Atlas team,

I'm writing to request sponsored credits for an academic measurement
campaign in the context of my final project at the Subject "Planificación y
Explotación de Redes y Servicios" at Universidad de Granada (Máster
Universitario en Ingeniería de Telecomunicación), supervised by Prof. José
Camacho (group: Network Engineering and Security, NESG / UGR).
https://www.ugr.es/

Project title: "Modelado del Rendimiento y QoS en Infraestructuras de Red
Satelital LEO" — characterising the Quality of Service of Starlink (AS14593)
using a hybrid design that combines the WetLinks longitudinal dataset with an
active campaign over RIPE Atlas probes attached to Starlink terminals.

Why RIPE Atlas specifically: it is the only platform that gives me
geographically distributed measurement vantage points inside AS14593 without
owning Starlink terminals myself. The 122 probes currently connected through
AS14593 enable a multi-region factorial design (intra/extra-ASN destinations,
time of day, day of week) that no other public infrastructure provides.

Measurement plan (already implemented as Python scripts using the v2 REST API):

* 8 stratified probes in AS14593, ongoing ping with 6h interval, IPv4 + IPv6
* 4 targets: Cloudflare 1.1.1.1, Google 8.8.8.8, plus two AS14593 backbone
  routers (2620:134:b0ff::c2, 2620:134:b0fe:251::6) for intra-ASN reference
* 10-day duration, 96 pre-campaign credits for a one-off pilot validation

Estimated cost:

* Pilot one-off: ~100 credits
* 10-day campaign: ~3.840 credits (4 targets × 8 probes × 4 runs/day × 10 days × 3 cr)
* Safety margin for re-runs and small extensions: ~10.000 credits

Total request: 15.000 credits.

The methodology will be documented in the project memory and the resulting
dataset + analysis scripts will be made publicly available so the community
can reproduce and extend the study.

Account: rodrigarcia@correo.ugr.es (student email)

Thank you very much for considering this request. Happy to provide any
additional information you need.

Best regards,
Rodrigo
```

---

## 2. Correo recibido — concesión de créditos

> **De:** Lia Hestina (RIPE NCC)
> **Para:** rodrigarcia@correo.ugr.es

```
Dear Rodrigo,

Thanks for reaching out.

I just transferred 1M credits to your account, if you need more I highly
recommend you to share this with the RIPE Atlas mailing list where people are
keen to support research just like yours and will be happy to send you some
credits.

Please feel free to share your findings with us and with RIPE Labs
https://labs.ripe.net/

Let us know if you have any questions.

Kind regards,
Lia Hestina
```

---

**Evidencia visual del saldo:** ver `CAMPANA_RIPE_ATLAS/CREDIT_BALANCE.png`
(captura del panel de créditos de la cuenta tras la concesión).

> **Nota de privacidad.** Antes de hacer público el repositorio, revisa que
> estos correos no contengan datos personales que no quieras exponer
> (firmas, teléfonos, identificadores de cuenta). La API key **no** aparece
> en ningún correo ni en el repositorio: vive solo en el `.env` local, que
> está en `.gitignore`.
