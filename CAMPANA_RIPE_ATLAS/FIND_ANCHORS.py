"""Descubre RIPE Atlas anchors para usar como targets extra-ASN.

Los anchors son destinos diseñados para medición y no sufren la cuota
"25 concurrent measurements towards the same target" que afecta a IPs
populares como 1.1.1.1 / 8.8.8.8.

Salida: lista de 8 anchors en ASNs distintos (excluyendo AS14593 Starlink)
con su IP IPv4, ciudad, país y FQDN. Tú eliges 2 y pegas sus IPs en
config.py sustituyendo los placeholders.

Uso:
    python find_anchors.py
"""
import random

import requests

from CONFIG import ATLAS_BASE_URL, STARLINK_ASN


def fetch_anchors():
    url = f"{ATLAS_BASE_URL}/anchors/"
    params = {"is_disabled": "false", "page_size": 500}
    anchors = []
    while url:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        anchors.extend(data["results"])
        url = data.get("next")
        params = None
    return anchors


def main():
    print("Descargando lista de anchors...")
    anchors = fetch_anchors()
    print(f"  → {len(anchors)} anchors registrados")

    valid = [
        a for a in anchors
        if a.get("ip_v4")
        and a.get("as_v4")
        and a.get("as_v4") != STARLINK_ASN
        and not a.get("is_disabled")
    ]
    print(f"  → {len(valid)} con IPv4 y AS válida (fuera de Starlink)\n")

    # agrupar por AS para garantizar diversidad
    by_as = {}
    for a in valid:
        by_as.setdefault(a["as_v4"], []).append(a)

    rng = random.Random(42)
    # mezclar los ASNs y dentro de cada uno
    asns = list(by_as.keys())
    rng.shuffle(asns)
    for asn in asns:
        rng.shuffle(by_as[asn])

    # tomar 1 por AS, hasta 8
    picks = []
    for asn in asns:
        if len(picks) >= 8:
            break
        picks.append(by_as[asn][0])

    print("=" * 90)
    print(f"{'#':<3} {'IPv4':<18} {'AS':<8} {'País':<5} {'Ciudad':<22} {'FQDN'}")
    print("=" * 90)
    for i, a in enumerate(picks, 1):
        print(
            f"{i:<3} {a['ip_v4']:<18} "
            f"AS{a['as_v4']:<6} "
            f"{(a.get('country') or '??'):<5} "
            f"{(a.get('city') or '?')[:20]:<22} "
            f"{a.get('fqdn', '')[:30]}"
        )
    print("=" * 90)
    print("\nElige 2 de IDs distintas y pega sus IPs en config.py reemplazando")
    print("1.1.1.1 y 8.8.8.8. Recomendable: 1 europeo + 1 fuera de Europa para")
    print("máxima diversidad geográfica del baseline extra-ASN.")


if __name__ == "__main__":
    main()
