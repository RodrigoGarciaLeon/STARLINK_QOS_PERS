"""Configuración global de la campaña RIPE Atlas — PERS / Starlink QoS.

Editar los TARGETS antes de ejecutar `create_measurements.py`:
los dos primeros (extra-ASN) son estables, los dos intra-ASN son
placeholders que hay que verificar con Perplexity (ver
`perplexity_intra_asn_prompt.md`).
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- API ---
ATLAS_API_KEY = os.getenv("ATLAS_API_KEY")
ATLAS_BASE_URL = "https://atlas.ripe.net/api/v2"

# --- ASN objetivo ---
STARLINK_ASN = 14593  # SPACEX-STARLINK

# --- Diseño experimental ---
N_SOURCE_PROBES = 8           # tamaño de la muestra estratificada
CAMPAIGN_DAYS = 9            # duración final del experimento (9 días)
PING_INTERVAL_SEC = 21600   # 6 h → 4 medidas/día alineadas con F1 (00/06/12/18 UTC)
PING_PACKETS = 3              # 3 pings ICMP por run
PING_SIZE = 48                # bytes (default)

# --- Targets ---
# label: identificador legible
# target: IPv4 o IPv6 (RIPE Atlas acepta hostnames también pero preferimos IP literal)
# af: address family — 4 (IPv4) o 6 (IPv6)
# type: "intra-asn" (mismo AS que origen) | "extra-asn"
# expected_asn: AS esperada del target (verificada con BGP looking glass)
# notes: caveats operativos
#
# Validación del pilot (175086473 / 175086486):
#   ✓ starlink-backbone-pop (2620:134:b0ff::c2)  4/4 IPv6 probes responden
#   ✗ starlink-gateway     (2620:134:b0fe:251::6) 100% loss → descartado
#   ✗ 1.1.1.1 / 8.8.8.8    cuota global "25 concurrent measurements"
#                          → reemplazar por RIPE anchors (correr find_anchors.py)
TARGETS = [
    # ---- Extra-ASN (F5 = extra) — fuera de Starlink ----
    # Los dos IPs siguientes son PLACEHOLDERS. Ejecuta find_anchors.py y
    # sustituye cada uno por el IPv4 de un anchor RIPE en un AS distinto.
    {
        "label": "anchor-us-cambridge",
        "target": "192.1.110.32",
        "af": 4,
        "type": "extra-asn",
        "expected_asn": 11488,
        "notes": "RIPE Atlas anchor us-jhy-as11488.anchors.atlas.ripe.net — "
                 "Cambridge (US). Baseline costa este EE.UU.",
    },
    {
        "label": "anchor-us-washington",
        "target": "128.164.88.178",
        "af": 4,
        "type": "extra-asn",
        "expected_asn": 11039,
        "notes": "RIPE Atlas anchor us-dca-as11039.anchors.atlas.ripe.net — "
                 "Washington DC (US). Segundo baseline costa este, AS distinta.",
    },

    # ---- Intra-ASN (F5 = intra) ----
    # IPv6 backbone router — validado en pilot, 4/4 IPv6 probes responden.
    {
        "label": "starlink-backbone-pop",
        "target": "2620:134:b0ff::c2",
        "af": 6,
        "type": "intra-asn",
        "expected_asn": 14593,
        "notes": "Router backbone IPv6 (host.starlinkisp.net). Pilot OK: "
                 "CA 38ms / AT 110ms / BR 193ms / CL 213ms.",
    },
    # Lagos (102.215.57.92) descartado: pilot 175402990 dio 0/7 — IP muerta.
    # Si en el futuro se quiere un intra-ASN IPv4 adicional, rescannear con
    # find_anchors.py para AS14593 o buscar otro customer.* activo.
]

# --- Rutas ---
ROOT = Path(__file__).parent
DATA_DIR = ROOT / "DATA"
RESULTS_DIR = DATA_DIR / "RESULTS"
DATA_DIR.mkdir(exist_ok=True)
RESULTS_DIR.mkdir(exist_ok=True)

PROBES_FILE = DATA_DIR / "PROBES.json"
MEASUREMENTS_FILE = DATA_DIR / "MEASUREMENTS.json"
