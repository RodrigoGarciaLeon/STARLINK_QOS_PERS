"""Paso 1 — Selección estratificada de probes Starlink.

Consulta /api/v2/probes/?asn_v4=14593&status_name=Connected, muestra la
distribución por país y selecciona N_SOURCE_PROBES intentando maximizar
la dispersión geográfica (round-robin por country_code, semilla fija para
reproducibilidad).

Salida: data/probes.json con los probes elegidos (id, country_code,
description, asn_v4, address_v4).
"""
import json
import random
from collections import defaultdict

import requests

from CONFIG import (
    ATLAS_BASE_URL,
    STARLINK_ASN,
    N_SOURCE_PROBES,
    PROBES_FILE,
)


def fetch_starlink_probes():
    """Itera la paginación y devuelve todos los probes conectados de AS14593."""
    url = f"{ATLAS_BASE_URL}/probes/"
    params = {
        "asn_v4": STARLINK_ASN,
        "status_name": "Connected",
        "page_size": 500,
    }
    probes = []
    while url:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        probes.extend(data["results"])
        url = data.get("next")
        params = None  # la URL "next" ya incluye los params
    return probes


def stratify(probes, k=8, seed=42):
    """Selecciona k probes maximizando diversidad de country_code."""
    rng = random.Random(seed)
    by_country = defaultdict(list)
    for p in probes:
        by_country[p.get("country_code") or "??"].append(p)

    for c in by_country:
        rng.shuffle(by_country[c])

    selected = []
    countries = sorted(by_country.keys())
    while len(selected) < k and any(by_country.values()):
        for c in countries:
            if by_country[c] and len(selected) < k:
                selected.append(by_country[c].pop())
    return selected


def main():
    print(f"Consultando probes en AS{STARLINK_ASN} con status=Connected...")
    probes = fetch_starlink_probes()
    print(f"  → {len(probes)} probes conectados")

    distribution = defaultdict(int)
    for p in probes:
        distribution[p.get("country_code") or "??"] += 1
    print("\nDistribución por país:")
    for cc, n in sorted(distribution.items(), key=lambda x: -x[1]):
        print(f"  {cc}: {n}")

    selected = stratify(probes, N_SOURCE_PROBES)
    print(f"\n{len(selected)} probes seleccionadas:")
    for p in selected:
        desc = (p.get("description") or "")[:50]
        print(f"  id={p['id']:>6}  {p.get('country_code', '??')}  {desc}")

    payload = [
        {
            "id": p["id"],
            "country_code": p.get("country_code"),
            "description": p.get("description"),
            "asn_v4": p.get("asn_v4"),
            "address_v4": p.get("address_v4"),
            "asn_v6": p.get("asn_v6"),
            "address_v6": p.get("address_v6"),
        }
        for p in selected
    ]
    PROBES_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False))

    n_v6 = sum(1 for p in payload if p["asn_v6"] == STARLINK_ASN)
    print(f"\nProbes con IPv6 en AS{STARLINK_ASN}: {n_v6}/{len(payload)}")
    if n_v6 < len(payload):
        print(
            "  Aviso: las probes sin IPv6 en Starlink no devolverán datos "
            "para los targets IPv6 intra-ASN."
        )

    print(f"\nGuardado en {PROBES_FILE}")


if __name__ == "__main__":
    main()
