"""Paso 3 — Descargar resultados de las measurements y volcarlos a CSV.

Puede ejecutarse en cualquier momento durante o tras la campaña. Cada
ejecución crea un CSV nuevo en data/results/ping_results_<timestamp>.csv
con una fila por ping run (timestamp, probe_id, target, RTT min/avg/max,
pérdida, target_type).

Esa tabla "tidy" es la entrada directa al pipeline MEDA Toolbox (paso 1
boxplot, paso 2 ANOVA univariante por respuesta, etc.).
"""
import csv
import datetime as dt
import json

import requests

from CONFIG import (
    ATLAS_BASE_URL,
    MEASUREMENTS_FILE,
    RESULTS_DIR,
)


def fetch_results(measurement_id, start=None, stop=None):
    """GET /measurements/{id}/results/ — devuelve lista de resultados.

    Una measurement que aún no ha empezado (o un intervalo sin datos)
    devuelve un cuerpo vacío en lugar de `[]`; en ese caso devolvemos []
    en lugar de propagar un JSONDecodeError.
    """
    url = f"{ATLAS_BASE_URL}/measurements/{measurement_id}/results/"
    params = {}
    if start is not None:
        params["start"] = start
    if stop is not None:
        params["stop"] = stop
    r = requests.get(url, params=params or None, timeout=60)
    r.raise_for_status()
    if not r.text.strip():
        return []
    try:
        return r.json()
    except ValueError:
        print(f"  (aviso: respuesta no-JSON para {measurement_id}; se trata como vacía)")
        return []


def parse_ping_row(row, target_label, target_type, expected_asn):
    """Aplana un resultado ping a un dict con las columnas QoS deseadas."""
    timestamp = row.get("timestamp")
    probe_id = row.get("prb_id")
    pings = row.get("result", []) or []

    rtts = [p.get("rtt") for p in pings if p.get("rtt") is not None]
    n_sent = len(pings)
    n_received = len(rtts)
    loss_pct = (n_sent - n_received) / n_sent * 100 if n_sent else None

    iso = (
        dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).isoformat()
        if timestamp is not None
        else None
    )
    weekday = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).weekday() if timestamp else None

    return {
        "timestamp": timestamp,
        "datetime_utc": iso,
        "hour_utc": dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).hour if timestamp else None,
        "weekday": weekday,  # 0=lun .. 6=dom — útil para F2
        "is_weekend": int(weekday >= 5) if weekday is not None else None,
        "probe_id": probe_id,
        "target_label": target_label,
        "target_type": target_type,
        "expected_asn": expected_asn,
        "rtt_min": min(rtts) if rtts else None,
        "rtt_avg": sum(rtts) / len(rtts) if rtts else None,
        "rtt_max": max(rtts) if rtts else None,
        "jitter": (max(rtts) - min(rtts)) if len(rtts) > 1 else None,
        "n_sent": n_sent,
        "n_received": n_received,
        "loss_pct": loss_pct,
    }


FIELDNAMES = [
    "timestamp",
    "datetime_utc",
    "hour_utc",
    "weekday",
    "is_weekend",
    "probe_id",
    "target_label",
    "target_type",
    "expected_asn",
    "af",
    "rtt_min",
    "rtt_avg",
    "rtt_max",
    "jitter",
    "n_sent",
    "n_received",
    "loss_pct",
]


def main():
    if not MEASUREMENTS_FILE.exists():
        raise SystemExit("data/measurements.json no existe. Ejecuta antes create_measurements.py.")

    measurements = json.loads(MEASUREMENTS_FILE.read_text())
    print(f"{len(measurements)} measurements a descargar.")

    ts_now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    out_csv = RESULTS_DIR / f"ping_results_{ts_now}.csv"

    total = 0
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for m in measurements:
            label = m["target_label"]
            print(f"→ Descargando {label} (id={m['measurement_id']})...")
            try:
                results = fetch_results(m["measurement_id"])
            except requests.HTTPError as e:
                print(f"  ERROR: {e.response.status_code} {e.response.text[:200]}")
                continue
            for row in results:
                parsed = parse_ping_row(
                    row,
                    target_label=label,
                    target_type=m["type"],
                    expected_asn=m.get("expected_asn"),
                )
                parsed["af"] = m.get("af")
                writer.writerow(parsed)
                total += 1
            print(f"  ✓ {len(results)} filas")

    print(f"\nTotal {total} filas → {out_csv}")


if __name__ == "__main__":
    main()
