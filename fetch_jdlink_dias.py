"""
Horas de funcionamiento por dia y por equipo (John Deere) -> data/jdlink_dias.json
Usa hoursOfOperation (tramos con engineState) de los ultimos N dias.
Dia = dia calendario de Argentina (UTC-3). Se recalcula entero cada vez (idempotente).
Uso: DIAS=60 python fetch_jdlink_dias.py
"""
import os, sys, json, re, requests
from datetime import datetime, timedelta, timezone
from fetch_jdlink import renovar_token, API, ORG, ACCEPT

OUT = "data/jdlink_dias.json"
TZ = timezone(timedelta(hours=-3))
MIN_PARADA = 15 * 60  # segundos


def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def get_todo(url, hd, max_paginas=300):
    vals = []
    for _ in range(max_paginas):
        r = requests.get(url, headers=hd, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code} en {url.replace(API, '')[:80]}")
        j = r.json()
        vals += j.get("values", [])
        url = next((l.get("uri") for l in j.get("links", []) if l.get("rel") == "nextPage"), None)
        if not url:
            break
    return vals


def calcular_dias(tramos, desde, hasta):
    """tramos: lista de dicts con startDate, endDate, engineState. Devuelve {dia: {...}} en segundos->horas."""
    segs = []
    for t in tramos:
        try:
            a, b = parse(t["startDate"]), parse(t["endDate"])
        except Exception:
            continue
        a, b = max(a, desde), min(b, hasta)
        if b > a:
            segs.append((a, b, t.get("engineState")))
    segs.sort(key=lambda x: x[0])
    dias = {}

    def dia(d):
        return dias.setdefault(d, {"on": 0.0, "off": 0.0, "ev": []})

    for a, b, est in segs:
        cur = a
        while cur < b:
            loc = cur.astimezone(TZ)
            fin_dia = (loc.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone(timezone.utc)
            fin = min(b, fin_dia)
            d = dia(loc.strftime("%Y-%m-%d"))
            seg = (fin - cur).total_seconds()
            if est == 1:
                d["on"] += seg
            else:
                d["off"] += seg
            d["ev"].append((cur, fin, est == 1))
            cur = fin
    res = {}
    for k, d in sorted(dias.items()):
        ev = sorted(d["ev"], key=lambda x: x[0])
        ons = [e for e in ev if e[2]]
        paradas, maxp = 0, 0.0
        # paradas = huecos >=15 min ENTRE dos tramos encendidos del mismo dia
        for i in range(1, len(ons)):
            gap = (ons[i][0] - ons[i - 1][1]).total_seconds()
            if gap >= MIN_PARADA:
                paradas += 1
                maxp = max(maxp, gap)
        res[k] = {"on": round(d["on"] / 3600, 2), "off": round(d["off"] / 3600, 2),
                  "paradas": paradas, "max_parada": round(maxp / 3600, 2)}
    return res


def codigo(nombre):
    m = re.search(r"riego\s+(.+?)(?:\s+-\s+.*)?$", nombre or "", re.I)
    return (m.group(1) if m else nombre or "?").strip()


def main():
    n = int(os.environ.get("DIAS", "60"))
    at = renovar_token()
    hd = {"Authorization": f"Bearer {at}", "Accept": ACCEPT}
    hasta = datetime.now(timezone.utc)
    desde = (hasta.astimezone(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
             - timedelta(days=n - 1)).astimezone(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%S.000Z"
    maquinas = [m for m in get_todo(f"{API}/isg/equipment?organizationIds={ORG}", hd) if not m.get("archived")]
    print("Equipos:", len(maquinas), "| dias:", n)
    equipos, errores = [], []
    for m in maquinas:
        try:
            url = (f"{API}/platform/machines/{m.get('principalId')}/hoursOfOperation"
                   f"?startDate={desde.strftime(fmt)}&endDate={hasta.strftime(fmt)}")
            tr = get_todo(url, hd)
            estados = {}
            for t in tr:
                estados[str(t.get("engineState"))] = estados.get(str(t.get("engineState")), 0) + 1
            dias = calcular_dias(tr, desde, hasta)
            equipos.append({"nombre": m.get("name"), "codigo": codigo(m.get("name")),
                            "tramos": len(tr), "estados_vistos": estados, "dias": dias})
            print(f"  {m.get('name')}: {len(tr)} tramos, {len(dias)} dias, estados {estados}")
        except Exception as ex:
            errores.append({"equipo": m.get("name"), "error": str(ex)})
            print("ERROR", m.get("name"), ex)
    if not equipos:
        sys.exit("Sin datos: no se actualiza jdlink_dias.json")
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M") + " UTC",
                   "dias_pedidos": n, "equipos": equipos, "errores": errores}, f, ensure_ascii=False)
    print(f"{OUT} guardado ({len(equipos)} equipos, {len(errores)} errores)")


if __name__ == "__main__":
    main()
