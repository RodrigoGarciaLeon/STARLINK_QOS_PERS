"""Pilot one-shot — valida el flujo completo gastando ~96 créditos.

Crea 4 measurements en modo ONE-OFF (no recurrentes) — una por target de
config.TARGETS — desde las 8 probes seleccionadas. Espera hasta 5 min a
que lleguen los resultados y los imprime en una tabla.

Sirve para confirmar antes de la campaña de 10 días que:
  - la API key funciona,
  - los probes resuelven en RIPE Atlas,
  - los 4 targets responden a ICMP,
  - los IPv6 intra-ASN no están filtrados desde las probes Starlink.

Uso:
    python pilot_test.py

Coste: 8 probes × 4 targets × 3 créditos ≈ 96 créditos.
"""
import json
import time

import requests

from CONFIG import (
    ATLAS_API_KEY,
    ATLAS_BASE_URL,
    PING_PACKETS,
    PING_SIZE,
    PROBES_FILE,
    TARGETS,
)

POLL_INTERVAL_SEC = 10
POLL_MAX_ATTEMPTS = 30  # 5 minutos máximo


def create_oneoff(target_label, target, af, probe_ids):
    spec = {
        "definitions": [
            {
                "type": "ping",
                "af": af,
                "target": target,
                "description": f"PERS Starlink — PILOT one-off — {target_label}",
                "packets": PING_PACKETS,
                "size": PING_SIZE,
            }
        ],
        "probes": [
            {
                "type": "probes",
                "value": ",".join(str(pid) for pid in probe_ids),
                "requested": len(probe_ids),
            }
        ],
        "is_oneoff": True,
    }
    r = requests.post(
        f"{ATLAS_BASE_URL}/measurements/",
        headers={"Authorization": f"Key {ATLAS_API_KEY}"},
        json=spec,
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["measurements"][0]


def fetch(meas_id):
    r = requests.get(
        f"{ATLAS_BASE_URL}/measurements/{meas_id}/results/", timeout=30
    )
    r.raise_for_status()
    return r.json()


def summarize_row(row):
    """Devuelve (rtt_min, rtt_avg, rtt_max, loss_pct) o None si no hay respuesta."""
    pings = row.get("result", []) or []
    rtts = [p.get("rtt") for p in pings if p.get("rtt") is not None]
    n_sent = len(pings)
    n_received = len(rtts)
    loss_pct = (n_sent - n_received) / n_sent * 100 if n_sent else 100.0
    if not rtts:
        return None, None, None, loss_pct
    return min(rtts), sum(rtts) / len(rtts), max(rtts), loss_pct


def main():
    if not ATLAS_API_KEY:
        raise SystemExit("ATLAS_API_KEY no definida en .env")

    probes = json.loads(PROBES_FILE.read_text())
    probe_ids = [p["id"] for p in probes]
    probe_country = {p["id"]: p.get("country_code", "??") for p in probes}
    if not probe_ids:
        raise SystemExit("data/probes.json vacío. Ejecuta antes select_probes.py")

    print(f"Probes source: {probe_ids}")
    print(f"Targets      : {len(TARGETS)}")
    print(f"Coste estim. : {len(probe_ids) * len(TARGETS) * 3} créditos\n")

    # --- 1. crear las 4 measurements one-off ---
    created = []
    for tgt in TARGETS:
        print(f"→ Creando one-off {tgt['label']} ({tgt['target']} IPv{tgt['af']})")
        try:
            mid = create_oneoff(tgt["label"], tgt["target"], tgt["af"], probe_ids)
        except requests.HTTPError as e:
            print(f"   ✗ ERROR {e.response.status_code}: {e.response.text[:200]}")
            continue
        print(f"   ✓ measurement_id = {mid}")
        created.append({**tgt, "measurement_id": mid})

    if not created:
        raise SystemExit("\nNinguna measurement creada. Revisa créditos/API key.")

    # --- 2. esperar resultados ---
    print(f"\nEsperando resultados (poll cada {POLL_INTERVAL_SEC}s, máx {POLL_MAX_ATTEMPTS*POLL_INTERVAL_SEC}s)...")
    expected = len(probe_ids)
    results_by_meas = {m["measurement_id"]: [] for m in created}

    for attempt in range(1, POLL_MAX_ATTEMPTS + 1):
        time.sleep(POLL_INTERVAL_SEC)
        all_done = True
        for m in created:
            mid = m["measurement_id"]
            results_by_meas[mid] = fetch(mid)
            n = len(results_by_meas[mid])
            if n < expected:
                all_done = False
        n_complete = sum(1 for m in created if len(results_by_meas[m["measurement_id"]]) >= expected)
        print(f"  t={attempt*POLL_INTERVAL_SEC:>3}s   "
              f"completas {n_complete}/{len(created)}   "
              + " ".join(f"{m['label'][:14]:>14}={len(results_by_meas[m['measurement_id']]):>1}/{expected}"
                        for m in created))
        if all_done:
            break
    else:
        print("\n(Timeout — algunas probes no han respondido; mostramos lo que haya)")

    # --- 3. imprimir tabla ---
    print("\n" + "=" * 92)
    print(f"{'TARGET':<26} {'PROBE':>7} {'CC':>3}  {'AF':>3}   {'min':>7} {'avg':>7} {'max':>7}   {'loss':>6}")
    print("=" * 92)
    for m in created:
        for row in results_by_meas[m["measurement_id"]]:
            pid = row.get("prb_id")
            cc = probe_country.get(pid, "??")
            rtt_min, rtt_avg, rtt_max, loss = summarize_row(row)
            af_str = f"v{m['af']}"
            if rtt_min is None:
                print(f"{m['label']:<26} {pid:>7} {cc:>3}  {af_str:>3}   "
                      f"{'---':>7} {'---':>7} {'---':>7}   {loss:>5.0f}%")
            else:
                print(f"{m['label']:<26} {pid:>7} {cc:>3}  {af_str:>3}   "
                      f"{rtt_min:>7.2f} {rtt_avg:>7.2f} {rtt_max:>7.2f}   {loss:>5.0f}%")
    print("=" * 92)

    # --- 4. resumen interpretativo ---
    print("\nResumen por target:")
    for m in created:
        rows = results_by_meas[m["measurement_id"]]
        good = [r for r in rows if summarize_row(r)[0] is not None]
        print(f"  {m['label']:<26}  {len(good)}/{len(rows)} probes con RTT válido  "
              f"({m['type']}, IPv{m['af']})")
    print(f"\nLinks:")
    for m in created:
        print(f"  https://atlas.ripe.net/measurements/{m['measurement_id']}/")


if __name__ == "__main__":
    main()
