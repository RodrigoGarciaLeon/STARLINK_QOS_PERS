"""Paso 2 — Crear las measurements en RIPE Atlas.

Para cada target definido en config.TARGETS crea UNA medición de ping
con las 8 probes seleccionadas como sources, modo ongoing, inicio en el
próximo 00:00 UTC y duración CAMPAIGN_DAYS días con intervalo PING_INTERVAL_SEC.

Salida: data/measurements.json con la lista de measurement_id creadas y
sus metadatos (target_label, type, start/stop times).

Coste estimado (campaña final):
  3 targets × 8 probes × 4 runs/día × 9 días × 3 cr/run ≈ 2.592 créditos
"""
import datetime as dt
import json
import time

import requests

from CONFIG import (
    ATLAS_API_KEY,
    ATLAS_BASE_URL,
    CAMPAIGN_DAYS,
    PING_INTERVAL_SEC,
    PING_PACKETS,
    PING_SIZE,
    TARGETS,
    PROBES_FILE,
    MEASUREMENTS_FILE,
)


def next_utc_midnight():
    """Unix timestamp del próximo 00:00 UTC."""
    now = dt.datetime.now(dt.timezone.utc)
    tomorrow = now + dt.timedelta(days=1)
    midnight = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(midnight.timestamp())


def build_ping_spec(target_label, target, af, probe_ids, start_time):
    """Construye el JSON spec para POST /measurements/."""
    return {
        "definitions": [
            {
                "type": "ping",
                "af": af,
                "target": target,
                "description": f"PERS Starlink — {target_label}",
                "packets": PING_PACKETS,
                "size": PING_SIZE,
                "interval": PING_INTERVAL_SEC,
            }
        ],
        "probes": [
            {
                "type": "probes",
                "value": ",".join(str(pid) for pid in probe_ids),
                "requested": len(probe_ids),
            }
        ],
        "is_oneoff": False,
        "start_time": start_time,
        "stop_time": start_time + CAMPAIGN_DAYS * 86400,
    }


def create_measurement(spec):
    url = f"{ATLAS_BASE_URL}/measurements/"
    headers = {"Authorization": f"Key {ATLAS_API_KEY}"}
    r = requests.post(url, headers=headers, json=spec, timeout=30)
    r.raise_for_status()
    return r.json()


def main():
    if not ATLAS_API_KEY:
        raise SystemExit("ATLAS_API_KEY no definida. Copia .env.example a .env y rellénala.")

    probes = json.loads(PROBES_FILE.read_text())
    probe_ids = [p["id"] for p in probes]
    if not probe_ids:
        raise SystemExit("data/probes.json está vacío. Ejecuta antes select_probes.py.")

    start_time = next_utc_midnight()
    stop_time = start_time + CAMPAIGN_DAYS * 86400
    print(f"Probes source: {probe_ids}")
    print(f"Inicio       : {dt.datetime.fromtimestamp(start_time, dt.timezone.utc).isoformat()} (UTC)")
    print(f"Fin          : {dt.datetime.fromtimestamp(stop_time, dt.timezone.utc).isoformat()} (UTC)")
    print(f"Targets      : {len(TARGETS)}")
    print()

    created = []
    for tgt in TARGETS:
        spec = build_ping_spec(
            tgt["label"], tgt["target"], tgt["af"], probe_ids, start_time
        )
        print(
            f"→ Creando measurement para {tgt['label']} "
            f"({tgt['target']} IPv{tgt['af']}, {tgt['type']})..."
        )
        try:
            resp = create_measurement(spec)
            meas_id = resp["measurements"][0]
        except requests.HTTPError as e:
            print(f"  ERROR: {e.response.status_code} {e.response.text[:200]}")
            continue
        print(f"  ✓ measurement_id = {meas_id}")
        created.append(
            {
                "target_label": tgt["label"],
                "target": tgt["target"],
                "af": tgt["af"],
                "type": tgt["type"],
                "expected_asn": tgt.get("expected_asn"),
                "measurement_id": meas_id,
                "start_time": start_time,
                "stop_time": stop_time,
            }
        )
        time.sleep(0.5)  # cortesía con la API

    MEASUREMENTS_FILE.write_text(json.dumps(created, indent=2))
    print(f"\nGuardado {len(created)} measurement_id en {MEASUREMENTS_FILE}")


if __name__ == "__main__":
    main()
