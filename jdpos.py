"""Historial de posiciones de los equipos John Deere -> data/jdlink_pos.json (ultimos 30 dias)."""
import os, json
from datetime import datetime, timedelta, timezone

POS = "data/jdlink_pos.json"
MAX_DIAS = 30


def _norm(t):
    d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cargar():
    try:
        with open(POS, encoding="utf-8") as f:
            j = json.load(f)
        j.setdefault("puntos", {})
        return j
    except Exception:
        return {"puntos": {}}


def agregar(pos, pid, nuevos):
    """nuevos: lista de (tiempo_iso, lat, lon). Mezcla, ordena, recorta a 30 dias y
    descarta puntos con las mismas coordenadas que el anterior (equipo detenido)."""
    pid = str(pid)
    por_t = {p[0]: p for p in pos["puntos"].get(pid, [])}
    for t, lat, lon in nuevos:
        try:
            tt = _norm(t)
            por_t[tt] = [tt, round(float(lat), 6), round(float(lon), 6)]
        except Exception:
            continue
    corte = (datetime.now(timezone.utc) - timedelta(days=MAX_DIAS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    lista, ult = [], None
    for t in sorted(por_t):
        if t < corte:
            continue
        p = por_t[t]
        if ult is not None and p[1] == ult[1] and p[2] == ult[2]:
            continue
        lista.append(p)
        ult = p
    pos["puntos"][pid] = lista


def guardar(pos):
    os.makedirs("data", exist_ok=True)
    pos["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M") + " UTC"
    with open(POS, "w", encoding="utf-8") as f:
        json.dump(pos, f, ensure_ascii=False, separators=(",", ":"))
