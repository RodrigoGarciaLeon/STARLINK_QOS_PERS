"""Reemplaza una probe muerta del estratificado por otra europea validada.

Motivación (ver bitácora E5): la probe 1001356 (BE) figura como `Connected`
en la API pero no devuelve resultados (data-plane caído). Este script:

  1. Carga data/probes.json y localiza la probe a sustituir.
  2. Consulta /probes/?asn_v4=14593&status_name=Connected y filtra el pool
     europeo (por defecto DE, FR, GB, IT, NL, ES, SE, CH, PL), excluyendo las
     probes que ya están en el estratificado.
  3. Ordena candidatas priorizando IPv6 nativo en AS14593 (refuerza el target
     intra-ASN IPv6) y diversidad de país.
  4. VALIDA cada candidata con un ping one-off real contra un target estable
     (anchor IPv4) — y, si tiene IPv6, también contra el backbone IPv6 — hasta
     encontrar una que responda. Esto cumple la regla "status=Connected no
     garantiza que mida".
  5. Sustituye la entrada en probes.json conservando 8 probes.

Uso:
    python replace_probe.py                 # sustituye 1001356 por la mejor EU
    python replace_probe.py 1001356         # idem, explícito
    python replace_probe.py 1001356 DE FR   # restringe a esos países

Coste: ~3-6 créditos por candidata validada (1-2 one-off × 3 paquetes).
"""
import json
import sys
import time

import requests

from CONFIG import (
    ATLAS_API_KEY,
    ATLAS_BASE_URL,
    STARLINK_ASN,
    PING_PACKETS,
    PING_SIZE,
    PROBES_FILE,
    TARGETS,
)

DEFAULT_EU = ["DE", "FR", "GB", "IT", "NL", "ES", "SE", "CH", "PL"]
POLL_INTERVAL_SEC = 10
POLL_MAX_ATTEMPTS = 24  # 4 min máx por candidata

# Target IPv4 estable para validar cualquier probe (todas tienen v4).
V4_VALIDATION = next((t for t in TARGETS if t["af"] == 4), None)
# Target IPv6 (backbone intra-ASN) para validar probes con v6 en AS14593.
V6_VALIDATION = next((t for t in TARGETS if t["af"] == 6), None)


def fetch_connected_probes():
    url = f"{ATLAS_BASE_URL}/probes/"
    params = {"asn_v4": STARLINK_ASN, "status_name": "Connected", "page_size": 500}
    out = []
    while url:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        out.extend(data["results"])
        url = data.get("next")
        params = None
    return out


def create_oneoff(target, af, probe_id):
    spec = {
        "definitions": [{
            "type": "ping", "af": af, "target": target,
            "description": f"PERS Starlink — VALIDATE probe {probe_id}",
            "packets": PING_PACKETS, "size": PING_SIZE,
        }],
        "probes": [{"type": "probes", "value": str(probe_id), "requested": 1}],
        "is_oneoff": True,
    }
    r = requests.post(
        f"{ATLAS_BASE_URL}/measurements/",
        headers={"Authorization": f"Key {ATLAS_API_KEY}"},
        json=spec, timeout=30,
    )
    r.raise_for_status()
    return r.json()["measurements"][0]


def wait_for_response(meas_id):
    """Devuelve True si la probe respondió con >=1 RTT, False si 100% loss/timeout."""
    for _ in range(POLL_MAX_ATTEMPTS):
        time.sleep(POLL_INTERVAL_SEC)
        r = requests.get(f"{ATLAS_BASE_URL}/measurements/{meas_id}/results/", timeout=30)
        r.raise_for_status()
        rows = r.json()
        if rows:
            pings = rows[0].get("result", []) or []
            rtts = [p.get("rtt") for p in pings if p.get("rtt") is not None]
            return len(rtts) > 0
    return False


def validate(probe):
    """Pilot one-off real. Acepta si responde al menos al target IPv4."""
    pid = probe["id"]
    print(f"   · validando probe {pid} ({probe.get('country_code')}) con one-off ping...")
    mid = create_oneoff(V4_VALIDATION["target"], 4, pid)
    print(f"     measurement {mid} (IPv4 → {V4_VALIDATION['label']}); esperando...")
    ok_v4 = wait_for_response(mid)
    print(f"     IPv4: {'RESPONDE' if ok_v4 else 'sin respuesta'}")
    ok_v6 = None
    if probe.get("asn_v6") == STARLINK_ASN and V6_VALIDATION:
        mid6 = create_oneoff(V6_VALIDATION["target"], 6, pid)
        print(f"     measurement {mid6} (IPv6 → {V6_VALIDATION['label']}); esperando...")
        ok_v6 = wait_for_response(mid6)
        print(f"     IPv6: {'RESPONDE' if ok_v6 else 'sin respuesta'}")
    return ok_v4, ok_v6


def main():
    if not ATLAS_API_KEY:
        raise SystemExit("ATLAS_API_KEY no definida en .env")
    if V4_VALIDATION is None:
        raise SystemExit("No hay target IPv4 en config.TARGETS para validar.")

    args = sys.argv[1:]
    dead_id = int(args[0]) if args and args[0].isdigit() else 1001356
    countries = [c.upper() for c in args[1:]] or DEFAULT_EU

    probes = json.loads(PROBES_FILE.read_text())
    idx = next((i for i, p in enumerate(probes) if p["id"] == dead_id), None)
    if idx is None:
        raise SystemExit(f"La probe {dead_id} no está en {PROBES_FILE.name}.")
    current_ids = {p["id"] for p in probes}
    print(f"Sustituyendo probe {dead_id} ({probes[idx].get('country_code')}).")
    print(f"Pool de países candidatos: {', '.join(countries)}\n")

    print("Consultando probes Connected en AS14593...")
    pool = fetch_connected_probes()
    candidates = [
        p for p in pool
        if (p.get("country_code") in countries)
        and (p["id"] not in current_ids)
        and (p.get("address_v4"))
    ]
    if not candidates:
        raise SystemExit("No hay candidatas en esos países. Amplía la lista.")

    # Priorizar IPv6 nativo en AS14593, luego país menos representado.
    present_cc = [p.get("country_code") for p in probes]
    candidates.sort(key=lambda p: (
        0 if p.get("asn_v6") == STARLINK_ASN else 1,
        present_cc.count(p.get("country_code")),
    ))
    print(f"{len(candidates)} candidatas. Validando por orden de preferencia...\n")

    chosen = None
    for cand in candidates:
        ok_v4, ok_v6 = validate(cand)
        if ok_v4:
            chosen = cand
            chosen["_val_v4"] = ok_v4
            chosen["_val_v6"] = ok_v6
            break
        print(f"   ✗ descartada {cand['id']} (no responde)\n")

    if not chosen:
        raise SystemExit("Ninguna candidata respondió. Amplía países o revisa red.")

    entry = {
        "id": chosen["id"],
        "country_code": chosen.get("country_code"),
        "description": chosen.get("description"),
        "asn_v4": chosen.get("asn_v4"),
        "address_v4": chosen.get("address_v4"),
        "asn_v6": chosen.get("asn_v6"),
        "address_v6": chosen.get("address_v6"),
    }
    probes[idx] = entry
    PROBES_FILE.write_text(json.dumps(probes, indent=2, ensure_ascii=False))

    print("\n" + "=" * 60)
    print(f"✓ Reemplazada {dead_id} → {entry['id']} "
          f"({entry['country_code']}, "
          f"{'IPv6 nativo' if entry['asn_v6']==STARLINK_ASN else 'solo IPv4'})")
    print(f"  validación: IPv4 OK"
          + (f", IPv6 {'OK' if chosen['_val_v6'] else 'no'}" if chosen['_val_v6'] is not None else ""))
    print(f"  probes.json actualizado — {len(probes)} probes.")
    print("=" * 60)
    n_v6 = sum(1 for p in probes if p["asn_v6"] == STARLINK_ASN)
    print(f"Cobertura IPv6 (target intra-ASN): {n_v6}/{len(probes)} probes.")


if __name__ == "__main__":
    main()
