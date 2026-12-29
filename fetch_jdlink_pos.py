"""
Carga historica de posiciones (una vez, o cuando haga falta): reportes de estado de los
ultimos N dias de cada equipo -> data/jdlink_pos.json. Uso: DIAS=30 python fetch_jdlink_pos.py
"""
import os
from datetime import datetime, timedelta, timezone
from fetch_jdlink import renovar_token, API, ORG, ACCEPT, get_todo
import jdpos


def main():
    n = int(os.environ.get("DIAS", "30"))
    at = renovar_token()
    hd = {"Authorization": f"Bearer {at}", "Accept": ACCEPT}
    hasta = datetime.now(timezone.utc)
    desde = hasta - timedelta(days=n)
    fmt = "%Y-%m-%dT%H:%M:%S.000Z"
    maquinas = [m for m in get_todo(f"{API}/isg/equipment?organizationIds={ORG}", hd) if not m.get("archived")]
    pos = jdpos.cargar()
    print("Equipos:", len(maquinas), "| dias:", n)
    for m in maquinas:
        pid = m.get("principalId")
        base = f"{API}/platform/machines/{pid}/deviceStateReports"
        try:
            try:
                reps = get_todo(f"{base}?startDate={desde.strftime(fmt)}&endDate={hasta.strftime(fmt)}", hd, 300)
                modo = "con fechas"
            except Exception as ex:
                print("  (sin soporte de fechas:", ex, ") uso consulta simple")
                reps = get_todo(base, hd, 300)
                modo = "simple"
            pts = []
            for r in reps:
                loc = r.get("location") or {}
                if r.get("time") and loc.get("lat") is not None and loc.get("lon") is not None:
                    pts.append((r["time"], loc["lat"], loc["lon"]))
            jdpos.agregar(pos, pid, pts)
            ts = sorted(p[0] for p in pts)
            print(f"  {m.get('name')}: {len(reps)} reportes, {len(pts)} con posicion ({modo})",
                  f"| de {ts[0]} a {ts[-1]}" if ts else "")
        except Exception as ex:
            print("ERROR", m.get("name"), ex)
    jdpos.guardar(pos)
    print("Guardado", jdpos.POS, "-", sum(len(v) for v in pos["puntos"].values()), "puntos")


if __name__ == "__main__":
    main()
