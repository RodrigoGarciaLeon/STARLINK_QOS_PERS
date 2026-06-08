"""QA diario de la campaña RIPE Atlas — SIN RED (solo lee ficheros locales).

Lee el CSV más reciente de data/results/ (generado por fetch_results.py),
lo cruza con probes.json y measurements.json, y emite un informe de control
en Markdown por stdout con flags accionables.

Está pensado para ejecutarse dentro de la tarea scheduled de Claude: Claude
lo lanza, lee la salida, la interpreta y decide si hay que aplicar algún
cambio (p. ej. reemplazar una probe que ha enmudecido a media campaña).

Detecta:
  - Probes muertas (0 RTT válido donde se esperaba respuesta).
  - Probes que ENMUDECEN a media campaña (sin datos en las últimas 24 h
    mientras el resto sigue reportando) — patrón E5 dinámico.
  - Celdas (probe × target) con pérdida alta.
  - Completitud global frente a la cadencia esperada (4 runs/día).
  - Fin de campaña / measurements detenidas.

Uso:  python monitor_check.py
"""
import csv
import datetime as dt
import glob
import json
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "DATA"
RESULTS = DATA / "RESULTS"
PROBES_FILE = DATA / "PROBES.json"
MEAS_FILE = DATA / "MEASUREMENTS.json"

STARLINK_ASN = 14593
HIGH_LOSS_PCT = 20.0          # umbral de pérdida media por celda
LOW_COMPLETENESS = 0.70       # umbral de completitud global
SILENT_GAP_HOURS = 18         # horas sin datos (≈3 runs) para marcar "enmudecida"
RUNS_PER_DAY = 4              # cadencia (intervalo 6 h)


def newest_csv():
    files = sorted(glob.glob(str(RESULTS / "ping_results_*.csv")), key=os.path.getmtime)
    return Path(files[-1]) if files else None


def load_rows(csv_path):
    rows = []
    with csv_path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main():
    now = dt.datetime.now(dt.timezone.utc)
    print(f"# Monitoreo campaña Starlink — {now.isoformat(timespec='seconds')}\n")

    if not PROBES_FILE.exists() or not MEAS_FILE.exists():
        print("**ERROR**: faltan probes.json o measurements.json. ¿Se lanzó la campaña?")
        return
    probes = json.loads(PROBES_FILE.read_text())
    meas = json.loads(MEAS_FILE.read_text())

    probe_cc = {p["id"]: p.get("country_code", "??") for p in probes}
    v6_probes = {p["id"] for p in probes if p.get("asn_v6") == STARLINK_ASN}
    expected_pids = set(probe_cc)

    targets = {m["target_label"]: m for m in meas}
    start = min(m["start_time"] for m in meas)
    stop = max(m["stop_time"] for m in meas)
    start_dt = dt.datetime.fromtimestamp(start, dt.timezone.utc)
    stop_dt = dt.datetime.fromtimestamp(stop, dt.timezone.utc)

    # --- estado temporal de la campaña ---
    if now < start_dt:
        print(f"La campaña aún no ha empezado (inicio {start_dt.isoformat()}).")
        return
    ended = now >= stop_dt
    elapsed_s = (min(now, stop_dt) - start_dt).total_seconds()
    days_elapsed = max(elapsed_s / 86400.0, 0.0)
    print(f"- Ventana: {start_dt.date()} → {stop_dt.date()} "
          f"({(stop_dt - start_dt).days} días){'  **[FINALIZADA]**' if ended else ''}")
    print(f"- Transcurrido: {days_elapsed:.2f} días\n")

    csv_path = newest_csv()
    if csv_path is None:
        print("**FLAG**: no hay ningún CSV en data/results/. "
              "¿Ha corrido fetch_results.py (job launchd)?")
        print("\n**ACCIÓN**: revisar el job launchd de descarga.")
        return
    age_h = (now.timestamp() - os.path.getmtime(csv_path)) / 3600.0
    print(f"- CSV analizado: `{csv_path.name}` (antigüedad {age_h:.1f} h)")
    if age_h > 26:
        print("  **FLAG**: el CSV tiene > 26 h. El job de descarga puede haber fallado.")

    rows = load_rows(csv_path)
    print(f"- Filas totales: {len(rows)}\n")
    if not rows:
        print("**FLAG**: CSV vacío — sin resultados aún. Reintentar mañana.")
        return

    # --- agregación por (probe, target) ---
    cell = defaultdict(lambda: {"runs": 0, "recv": 0, "loss_sum": 0.0, "last_ts": 0})
    probe_last_ts = defaultdict(int)
    max_ts = 0
    target_labels = set()
    for r in rows:
        pid = int(r["probe_id"]) if r.get("probe_id") else None
        tl = r.get("target_label")
        if pid is None or tl is None:
            continue
        target_labels.add(tl)
        ts = int(r["timestamp"]) if r.get("timestamp") else 0
        nrecv = int(fnum(r.get("n_received")) or 0)
        loss = fnum(r.get("loss_pct"))
        c = cell[(pid, tl)]
        c["runs"] += 1
        c["recv"] += nrecv
        if loss is not None:
            c["loss_sum"] += loss
        c["last_ts"] = max(c["last_ts"], ts)
        probe_last_ts[pid] = max(probe_last_ts[pid], ts)
        max_ts = max(max_ts, ts)

    def reachable(pid, target_label):
        """¿Se espera que esta probe alcance este target?"""
        af = targets[target_label]["af"]
        return True if af == 4 else (pid in v6_probes)

    # --- 1. completitud global ---
    exp_runs_per_cell = RUNS_PER_DAY * days_elapsed
    exp_cells = [(pid, tl) for pid in expected_pids for tl in targets if reachable(pid, tl)]
    total_exp = exp_runs_per_cell * len(exp_cells)
    total_runs = sum(cell[(pid, tl)]["runs"] for pid, tl in exp_cells)
    completeness = (total_runs / total_exp) if total_exp else 0.0
    print(f"## Completitud\n")
    print(f"- Runs observados / esperados: {total_runs} / {total_exp:.0f} "
          f"= **{completeness*100:.0f}%**")
    if completeness < LOW_COMPLETENESS:
        print(f"  **FLAG**: completitud < {LOW_COMPLETENESS*100:.0f}%. "
              "Revisar probes mudas / measurements detenidas.")
    print()

    # --- 2. matriz de cobertura por probe ---
    print("## Cobertura por probe (RTT válido / runs)\n")
    tl_sorted = sorted(targets)
    header = "| probe | CC | " + " | ".join(t[:18] for t in tl_sorted) + " |"
    print(header)
    print("|" + "---|" * (len(tl_sorted) + 2))
    dead, silent, highloss, partial = [], [], [], []
    for pid in sorted(expected_pids):
        cells_txt = []
        for tl in tl_sorted:
            if not reachable(pid, tl):
                cells_txt.append("n/a")
                continue
            c = cell.get((pid, tl))
            if not c or c["runs"] == 0:
                cells_txt.append("**0 runs**")
                continue
            ratio = c["recv"] / (c["runs"] * 3) if c["runs"] else 0  # 3 paquetes/run
            mean_loss = c["loss_sum"] / c["runs"]
            cells_txt.append(f"{c['recv']}/{c['runs']*3} ({mean_loss:.0f}% loss)")
            if mean_loss >= HIGH_LOSS_PCT and mean_loss < 100:
                highloss.append((pid, tl, mean_loss))
        print(f"| {pid} | {probe_cc[pid]} | " + " | ".join(cells_txt) + " |")
    print()

    # --- 3. probes muertas y enmudecidas ---
    for pid in sorted(expected_pids):
        exp_t = [tl for tl in targets if reachable(pid, tl)]
        valid_total = sum(cell.get((pid, tl), {}).get("recv", 0) for tl in exp_t)
        if exp_t and valid_total == 0:
            dead.append(pid)
            continue
        # enmudecida: tiene historial pero su último dato va > SILENT_GAP_HOURS
        # por detrás del frente de la campaña
        last = probe_last_ts.get(pid, 0)
        if last and max_ts and (max_ts - last) > SILENT_GAP_HOURS * 3600:
            gap_h = (max_ts - last) / 3600.0
            silent.append((pid, gap_h))

    print("## Flags accionables\n")
    actionable = False
    if dead:
        actionable = True
        for pid in dead:
            print(f"- **PROBE MUERTA** {pid} ({probe_cc[pid]}): 0 RTT válido en toda "
                  "la campaña. → `python replace_probe.py {0}` y relanzar.".format(pid))
    if silent:
        actionable = True
        for pid, gap in silent:
            print(f"- **PROBE ENMUDECIDA** {pid} ({probe_cc[pid]}): sin datos desde "
                  f"hace {gap:.0f} h (patrón E5 dinámico). → vigilar 24 h; si persiste, "
                  f"`python replace_probe.py {pid}` y relanzar.")
    if highloss:
        actionable = True
        seen = set()
        for pid, tl, loss in highloss:
            key = (pid, tl)
            if key in seen:
                continue
            seen.add(key)
            print(f"- **PÉRDIDA ALTA** probe {pid} ({probe_cc[pid]}) → {tl}: "
                  f"{loss:.0f}% media. Anotar para el análisis (¿meteo? ¿enlace?).")
    if ended:
        actionable = True
        print("- **CAMPAÑA FINALIZADA**: descargar CSV final y arrancar el pipeline "
              "de análisis (boxplot → ANOVA univariante → posthoc por MSS → VASCA).")
    if not actionable:
        print("- Sin incidencias. Campaña progresando con normalidad; no se requiere cambio.")
    print()

    # --- 4. veredicto compacto (línea para el log) ---
    verdict = "OK" if not (dead or silent or completeness < LOW_COMPLETENESS) else "ATENCIÓN"
    print(f"## Veredicto: **{verdict}**  "
          f"(completitud {completeness*100:.0f}%, muertas {len(dead)}, "
          f"enmudecidas {len(silent)}, pérdida-alta {len(set((p,t) for p,t,_ in highloss))})")


if __name__ == "__main__":
    main()
