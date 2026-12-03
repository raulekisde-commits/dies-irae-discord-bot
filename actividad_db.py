"""/inactividad: actividad de cada miembro (lógica y persistencia, sin Discord). Lo usa actividad.py.

Solo lee lo que el bot ya guarda; lo único nuevo es `albion_fame`, una foto semanal de la fama de cada personaje
de Smogg y Smogged que se toma de la lista de miembros que el registro ya baja de la API (no hace llamadas extra).

• CTA: se piden CTA_WEEKLY_MIN por semana, proporcional a los días evaluados (desde que entró, si entró después)
  y nunca más que las CTA hechas. Cuenta igual que /miembros asistencias: aparece en el killboard de la CTA, o se anotó
  y estuvo más de 20 min en el canal de voz. Se muestran por separado las dos formas.
• Content (/content y splits hechos a mano), orbes (core, vortex, araña, dragones) y fama del juego son puntajes aparte:
  no cambian si cumple o no con las CTA.
• /ausencia y la actividad en Discord (economía) solo se mencionan: no cambian ningún número."""
import io
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Set, Tuple

import guildcheck_db as gdb
import registration_db as rdb
from dbutil import connect, write_tx

CTA_WEEKLY_MIN = gdb.CTA_WEEKLY_MIN
NEW_DAYS = 7                                   # menos días en la guild = nuevo (se lista aparte)
FAME_EVERY_DAYS = 7                            # foto de fama: una por semana por guild
ORB_POINTS = {                                 # puntos por orbe en el que participó (quien lo reportó y sus compañeros)
    "core": {"verde": 1, "azul": 2, "morado": 3, "dorado": 5},
    "vortex": {"verde": 1, "azul": 2, "morado": 3, "dorado": 5},
    "arania": 1,
    "dragones": 2,
}
FAME_KEYS = ("pve", "pvp", "crafting", "gathering")   # pvp = kill fame

NIVELES = {                                    # clave: (emoji, nombre); el orden es el del ranking
    "inactivo": ("🔴", "Inactivo"),
    "bajo": ("🟠", "Bajo el mínimo de CTA"),
    "fuera_cta": ("🟣", "Bajo el mínimo de CTA, activo en otro contenido"),
    "sin_cta": ("⚪", "Sin CTA para evaluar"),
    "cumple": ("🟢", "Cumple"),
    "muy_activo": ("💎", "Muy activo"),
    "nuevo": ("🆕", "Nuevo"),
}
BAJO_MINIMO = ("inactivo", "bajo", "fuera_cta")

FAME_SCHEMA = """
CREATE TABLE IF NOT EXISTS albion_fame (          -- foto semanal de la fama de cada personaje de Smogg / Smogged (API)
    char_id    TEXT NOT NULL,
    char_name  TEXT NOT NULL,
    guild_name TEXT NOT NULL,
    taken_at   TEXT NOT NULL,
    kill_fame  INTEGER NOT NULL DEFAULT 0,
    death_fame INTEGER NOT NULL DEFAULT 0,
    pve        INTEGER,                            -- NULL = la API no mandó LifetimeStatistics
    pve_avalon INTEGER,
    pve_mists  INTEGER,
    pve_hellgate INTEGER,
    pve_corrupted INTEGER,
    gathering  INTEGER,
    crafting   INTEGER,
    fishing    INTEGER,
    farming    INTEGER,
    PRIMARY KEY (char_id, taken_at)
);
CREATE INDEX IF NOT EXISTS ix_albion_fame_guild ON albion_fame(guild_name, taken_at);
"""


def init_schema(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(FAME_SCHEMA)
    finally:
        conn.close()


def _dt(text: Optional[str]) -> Optional[datetime]:
    if not text:
        return None
    try:
        d = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _has(conn, table: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def _cols(conn, table: str) -> Set[str]:
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}


# ============================================================
# Foto semanal de fama (API de Albion, lista de miembros de la guild)
# ============================================================
def _int(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _get(d, *path):
    for k in path:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def parse_member_fame(raw: dict) -> Optional[dict]:
    """Fama de un miembro tal como la manda /guilds/{id}/members. None si no tiene ID o nombre."""
    if not isinstance(raw, dict) or not raw.get("Id") or not raw.get("Name"):
        return None
    life = raw.get("LifetimeStatistics")
    out = {"char_id": str(raw["Id"]), "char_name": str(raw["Name"]),
           "kill_fame": _int(raw.get("KillFame")) or 0, "death_fame": _int(raw.get("DeathFame")) or 0}
    if isinstance(life, dict):
        out.update(pve=_int(_get(life, "PvE", "Total")), pve_avalon=_int(_get(life, "PvE", "Avalon")),
                   pve_mists=_int(_get(life, "PvE", "Mists")), pve_hellgate=_int(_get(life, "PvE", "Hellgate")),
                   pve_corrupted=_int(_get(life, "PvE", "CorruptedDungeon")),
                   gathering=_int(_get(life, "Gathering", "All", "Total")), crafting=_int(_get(life, "Crafting", "Total")),
                   fishing=_int(life.get("FishingFame")), farming=_int(life.get("FarmingFame")))
    return out


def fame_due(db_path: str, guild_name: str, now: Optional[datetime] = None) -> bool:
    """True si esa guild no tiene foto de fama o la última tiene FAME_EVERY_DAYS días o más."""
    now = now or datetime.now(timezone.utc)
    init_schema(db_path)
    conn = connect(db_path)
    try:
        r = conn.execute("SELECT MAX(taken_at) AS t FROM albion_fame WHERE guild_name=?", (guild_name,)).fetchone()
        last = _dt(r["t"]) if r else None
        return last is None or now - last >= timedelta(days=FAME_EVERY_DAYS)
    finally:
        conn.close()


def save_fame(db_path: str, guild_name: str, members: Iterable[dict], now: Optional[datetime] = None) -> int:
    """Guarda la foto de fama de una guild si ya toca (una por semana). Devuelve cuántos personajes guardó (0 = no tocaba)."""
    now = now or datetime.now(timezone.utc)
    rows = [m for m in (parse_member_fame(x) for x in (members or [])) if m]
    if not rows or not fame_due(db_path, guild_name, now):
        return 0
    at = now.isoformat()
    cols = ("pve", "pve_avalon", "pve_mists", "pve_hellgate", "pve_corrupted", "gathering", "crafting", "fishing", "farming")
    conn = connect(db_path)
    try:
        with write_tx(conn):
            for m in rows:
                conn.execute(f"INSERT OR IGNORE INTO albion_fame(char_id, char_name, guild_name, taken_at, kill_fame, death_fame, "
                             f"{', '.join(cols)}) VALUES (?,?,?,?,?,?,{','.join('?' * len(cols))})",
                             (m["char_id"], m["char_name"], guild_name, at, m["kill_fame"], m["death_fame"], *(m.get(c) for c in cols)))
        return len(rows)
    finally:
        conn.close()


# ============================================================
# Ficha de actividad
# ============================================================
@dataclass
class Ficha:
    user_id: int
    char_name: Optional[str] = None
    guild: Optional[str] = None
    ingreso: Optional[datetime] = None              # primer día del tramo actual en Smogg/Smogged (sin cortes)
    en_guild_desde: Optional[datetime] = None       # desde cuándo está en la guild de hoy
    desde: Optional[datetime] = None                # inicio de lo evaluado (período o ingreso, lo que sea más tarde)
    dias: float = 0.0
    cta_hechas: int = 0
    cta_kb: int = 0                                 # CTA en cuyo killboard aparece
    cta_anotado: int = 0                            # CTA sin killboard propio pero anotado + 20 min en voz
    cta_anotado_total: int = 0                      # CTA a las que se anotó (estuviera o no)
    cta_pedidas: int = 0
    skips: int = 0
    content: int = 0                                # /content en los que se anotó
    splits: int = 0                                 # splits hechos a mano (no de una CTA) en los que figura
    orbes: int = 0
    orbes_pts: int = 0
    fama: Dict[str, Optional[int]] = field(default_factory=dict)
    fama_desde: Optional[datetime] = None
    fama_hasta: Optional[datetime] = None
    kills: int = 0
    deaths: int = 0
    asistencias_kb: int = 0
    vods: int = 0
    nota_coach: Optional[float] = None
    ultima: Optional[datetime] = None
    ultima_fuente: str = ""
    ultima_conexion: Optional[datetime] = None      # Albion, del último archivo de la guild subido
    ausencias: List[dict] = field(default_factory=list)
    ausencia_activa: Optional[dict] = None
    discord_eco: int = 0                            # movimientos de Wuju Coins (solo se menciona)
    nivel: str = ""

    @property
    def cta_total(self) -> int:
        return self.cta_kb + self.cta_anotado

    @property
    def cumple(self) -> bool:
        return self.cta_total >= self.cta_pedidas

    @property
    def fama_total(self) -> Optional[int]:
        vals = [v for v in self.fama.values() if v is not None]
        return sum(vals) if vals else None

    @property
    def otro_contenido(self) -> bool:
        return bool(self.content or self.splits or self.orbes or (self.fama_total or 0) > 0)

    def dias_sin_actividad(self, now: datetime) -> Optional[int]:
        return max(0, (now - self.ultima).days) if self.ultima else None


def _seen(f: Ficha, when: Optional[datetime], fuente: str) -> None:
    if when is not None and (f.ultima is None or when > f.ultima):
        f.ultima, f.ultima_fuente = when, fuente


def _ingresos(conn, regs) -> Dict[int, Tuple[Optional[datetime], Optional[datetime], Optional[str]]]:
    """{discord_id: (ingreso a Smogg/Smogged sin cortes, desde cuándo está en la guild de hoy, guild de hoy)} según guild_periods.
    Un pase entre Smogg y Smogged no corta el ingreso. Sin tramos: fecha de registro."""
    out = {}
    has = _has(conn, "guild_periods")
    for r in regs:
        if r.discord_id in out:
            continue
        reg_at = _dt(r.registered_at)
        if not has:
            out[r.discord_id] = (reg_at, reg_at, r.guild_name)
            continue
        rows = [(_dt(p["start_at"]), _dt(p["end_at"]), p["guild_name"]) for p in
                conn.execute("SELECT start_at, end_at, guild_name FROM guild_periods WHERE char_key=? ORDER BY start_at",
                             (rdb.char_key(r.char_id, r.char_name),))]
        rows = [x for x in rows if x[0] is not None]
        if not rows:
            out[r.discord_id] = (reg_at, reg_at, r.guild_name)
            continue
        cur = rows[-1]
        start = cur[0]
        for prev in reversed(rows[:-1]):                # tramos pegados (menos de 1 día de corte) = sin salida
            if prev[1] is not None and start - prev[1] <= timedelta(days=1):
                start = prev[0]
            else:
                break
        guild = cur[2] if cur[1] is None else r.guild_name
        out[r.discord_id] = (start, cur[0], guild)
    return out


def _runs(conn, guild_id: int, kind: str, end: datetime) -> List[Tuple[int, datetime]]:
    if not _has(conn, "cta_runs"):
        return []
    has_kind = "kind" in _cols(conn, "cta_runs")
    if not has_kind and kind != "cta":
        return []
    sql = "SELECT id, closes_at FROM cta_runs WHERE guild_id=? AND status='closed' AND closes_at<?" + (" AND kind=?" if has_kind else "")
    args = (guild_id, end.isoformat(), kind) if has_kind else (guild_id, end.isoformat())
    return [(int(r["id"]), _dt(r["closes_at"])) for r in conn.execute(sql + " ORDER BY closes_at", args) if _dt(r["closes_at"])]


def build(db_path: str, guild_id: int, user_ids: Iterable[int], start: Optional[datetime], end: datetime,
          now: Optional[datetime] = None) -> Dict[int, Ficha]:
    """Fichas de las personas pedidas (Discord IDs) para el período [start, end). start None = desde que entró.
    Solo se arman para quien tiene personaje registrado; el resto no aparece en el resultado."""
    now = now or datetime.now(timezone.utc)
    end = min(end, now)
    init_schema(db_path)
    wanted = set(int(u) for u in user_ids)
    regs = [r for r in rdb.all_registrations(db_path) if r.discord_id in wanted]
    chars = gdb.chars_by_user(db_path)
    owner = gdb.owner_of_names(chars)
    snap, _at = gdb.snapshot(db_path)
    seen = gdb.last_seen_by_user(snap, chars)
    conn = connect(db_path)
    try:
        ing = _ingresos(conn, regs)
        fichas: Dict[int, Ficha] = {}
        for r in regs:
            if r.discord_id in fichas:
                continue
            ingreso, en_guild, guild = ing.get(r.discord_id, (None, None, None))
            f = Ficha(r.discord_id, r.char_name, guild or r.guild_name or rdb.MAIN_GUILD, ingreso, en_guild)
            f.desde = max(x for x in (start, ingreso) if x is not None) if (start or ingreso) else None
            if f.desde is not None and f.desde > end:
                f.desde = end
            if r.discord_id in seen:
                f.ultima_conexion = seen[r.discord_id][1]
            fichas[r.discord_id] = f
        if not fichas:
            return {}

        def inside(f: Ficha, when: Optional[datetime]) -> bool:
            return when is not None and (f.desde is None or when >= f.desde) and when < end

        # ---------- CTA (killboard o anotado + voz) ----------
        has_kb = _has(conn, "kb_players") and _has(conn, "kb_battles")
        has_pos, has_voice = _has(conn, "cta_positions"), _has(conn, "cta_voice_sessions")
        first_cta = None
        for cta_id, when in _runs(conn, guild_id, "cta", end):
            first_cta = first_cta or when
            in_kb: Set[int] = set()
            if has_kb:
                for p in conn.execute("SELECT p.name_norm FROM kb_players p JOIN kb_battles b ON b.battle_id=p.battle_id WHERE b.cta_id=?", (cta_id,)):
                    uid = owner.get(gdb.norm(p["name_norm"]))
                    if uid is not None:
                        in_kb.add(uid)
            signed = {int(p["user_id"]) for p in conn.execute("SELECT user_id FROM cta_positions WHERE cta_id=?", (cta_id,))} if has_pos else set()
            voice: Dict[int, float] = {}
            if has_voice and signed:
                for v in conn.execute("SELECT user_id, joined_at, left_at FROM cta_voice_sessions WHERE cta_id=?", (cta_id,)):
                    a, b = _dt(v["joined_at"]), (_dt(v["left_at"]) if v["left_at"] else now)
                    if a and b:
                        voice[int(v["user_id"])] = voice.get(int(v["user_id"]), 0.0) + max(0.0, (b - a).total_seconds())
            for uid, f in fichas.items():
                went_kb = uid in in_kb
                went_voice = uid in signed and voice.get(uid, 0.0) > gdb.ATTEND_VOICE_SECS
                if went_kb or went_voice:
                    _seen(f, when, "CTA")
                if not inside(f, when):
                    continue
                f.cta_hechas += 1
                f.cta_anotado_total += uid in signed
                if went_kb:
                    f.cta_kb += 1
                elif went_voice:
                    f.cta_anotado += 1

        # ---------- /content ----------
        for run_id, when in _runs(conn, guild_id, "content", end):
            if not has_pos:
                break
            for p in conn.execute("SELECT user_id FROM cta_positions WHERE cta_id=?", (run_id,)):
                f = fichas.get(int(p["user_id"]))
                if f is not None:
                    _seen(f, when, "/content")
                    if inside(f, when):
                        f.content += 1

        # ---------- splits hechos a mano (no salen de una CTA ni de un /content) ----------
        if _has(conn, "splits") and _has(conn, "split_people"):
            scouts = _has(conn, "split_scouts")
            sql = ("SELECT s.id, s.created_at FROM splits s WHERE s.guild_id=? AND s.status='closed' AND s.source_cta_id IS NULL"
                   if "source_cta_id" in _cols(conn, "splits") else "SELECT s.id, s.created_at FROM splits s WHERE s.guild_id=? AND s.status='closed'")
            for s in conn.execute(sql, (guild_id,)).fetchall():
                when = _dt(s["created_at"])
                people = {int(p["user_id"]) for p in conn.execute("SELECT user_id FROM split_people WHERE split_id=?", (s["id"],))}
                if scouts:
                    people |= {int(p["user_id"]) for p in conn.execute("SELECT user_id FROM split_scouts WHERE split_id=?", (s["id"],))}
                for uid in people:
                    f = fichas.get(uid)
                    if f is not None:
                        _seen(f, when, "split")
                        if inside(f, when):
                            f.splits += 1

        # ---------- orbes (core, vortex, araña, dragones) ----------
        if _has(conn, "orb_reports"):
            has_mates = "mates" in _cols(conn, "orb_reports")
            for o in conn.execute("SELECT * FROM orb_reports WHERE guild_id=? AND status IN ('approved','shared')", (guild_id,)):
                when = _dt(o["created_at"])
                people = {int(o["user_id"])}
                if has_mates and o["mates"]:
                    people |= {int(x) for x in str(o["mates"]).split(",") if x.strip().isdigit()}
                pts = ORB_POINTS.get(o["kind"], 1)
                pts = pts.get(o["rarity"], 1) if isinstance(pts, dict) else pts
                for uid in people:
                    f = fichas.get(uid)
                    if f is not None:
                        _seen(f, when, f"orbe ({o['kind']})")
                        if inside(f, when):
                            f.orbes += 1
                            f.orbes_pts += pts

        # ---------- killboards: kills / muertes (CTA y sueltos) y peleas fuera de CTA ----------
        if has_kb:
            closes = {cid: w for cid, w in _runs(conn, guild_id, "cta", end)}
            for p in conn.execute("SELECT p.name_norm, p.kills, p.deaths, p.assists, b.cta_id, b.loaded_at "
                                  "FROM kb_players p JOIN kb_battles b ON b.battle_id=p.battle_id"):
                uid = owner.get(gdb.norm(p["name_norm"]))
                f = fichas.get(uid) if uid is not None else None
                if f is None:
                    continue
                when = closes.get(p["cta_id"]) if p["cta_id"] is not None else _dt(p["loaded_at"])
                if p["cta_id"] is None:
                    _seen(f, when, "killboard suelto")
                if inside(f, when):
                    f.kills += int(p["kills"] or 0)
                    f.deaths += int(p["deaths"] or 0)
                    f.asistencias_kb += int(p["assists"] or 0)

        # ---------- skips (conectado y no fue) ----------
        if _has(conn, "kb_skips"):
            closes = {cid: w for cid, w in _runs(conn, guild_id, "cta", end)}
            for s in conn.execute("SELECT cta_id, name_norm FROM kb_skips"):
                uid = owner.get(gdb.norm(s["name_norm"]))
                f = fichas.get(uid) if uid is not None else None
                if f is not None and inside(f, closes.get(s["cta_id"])):
                    f.skips += 1

        # ---------- coaching ----------
        if _has(conn, "coaching_vods"):
            for v in conn.execute("SELECT user_id, created_at FROM coaching_vods"):
                f = fichas.get(int(v["user_id"]))
                if f is not None and inside(f, _dt(v["created_at"])):
                    f.vods += 1
        if _has(conn, "coaching_grades"):
            grades: Dict[int, List[int]] = {}
            for g in conn.execute("SELECT player_id, grade, created_at FROM coaching_grades"):
                f = fichas.get(int(g["player_id"]))
                if f is not None and inside(f, _dt(g["created_at"])):
                    grades.setdefault(f.user_id, []).append(int(g["grade"]))
            for uid, gs in grades.items():
                fichas[uid].nota_coach = round(sum(gs) / len(gs), 1)

        # ---------- ausencias (solo se mencionan) ----------
        if _has(conn, "ausencias"):
            for a in conn.execute("SELECT * FROM ausencias WHERE guild_id=? ORDER BY created_at", (guild_id,)):
                f = fichas.get(int(a["user_id"]))
                if f is None:
                    continue
                a0, a1 = _dt(a["created_at"]), _dt(a["hasta"])
                if a0 and a1 and a0 < end and (f.desde is None or a1 > f.desde):
                    f.ausencias.append(dict(a))
                if a1 and a1 > now:
                    f.ausencia_activa = dict(a)

        # ---------- economía de Discord (solo se menciona) ----------
        if _has(conn, "eco_movements"):
            lo = min((f.desde for f in fichas.values() if f.desde), default=None)
            sql, args = "SELECT user_id, created_at FROM eco_movements WHERE created_at<?", [end.isoformat()]
            if lo is not None:
                sql += " AND created_at>=?"
                args.append(lo.isoformat())
            for m in conn.execute(sql, args):
                f = fichas.get(int(m["user_id"]))
                if f is not None and inside(f, _dt(m["created_at"])):
                    f.discord_eco += 1

        # ---------- fama (fotos semanales) ----------
        _fame(conn, fichas, regs, chars, end)
    finally:
        conn.close()

    for f in fichas.values():
        if f.desde is None:                                   # desde siempre y sin ingreso conocido: desde la primera CTA
            f.desde = first_cta or end
        f.dias = max(0.0, (end - f.desde).total_seconds() / 86400)
        f.cta_pedidas = min(int(CTA_WEEKLY_MIN * f.dias / 7), f.cta_hechas)
        if f.ultima_conexion is not None and (f.ultima is None or f.ultima_conexion > f.ultima):
            _seen(f, f.ultima_conexion, "conexión a Albion")
    _levels(fichas, now)
    return fichas


def _fame(conn, fichas: Dict[int, Ficha], regs, chars: Dict[int, Set[str]], end: datetime) -> None:
    """Fama ganada en el período: foto más reciente antes del final menos la más reciente antes del inicio
    (o la primera que haya, si todavía no había fotos al inicio). Suma todos los personajes de la persona (alters incluidos)."""
    if not _has(conn, "albion_fame"):
        return
    by_id = {r.char_id: r.discord_id for r in regs if r.char_id}
    owner = gdb.owner_of_names({u: n for u, n in chars.items() if u in fichas})
    series: Dict[str, List[Tuple[datetime, dict]]] = {}
    names: Dict[str, str] = {}
    for r in conn.execute("SELECT * FROM albion_fame WHERE taken_at<? ORDER BY taken_at", (end.isoformat(),)):
        when = _dt(r["taken_at"])
        if when:
            series.setdefault(r["char_id"], []).append((when, dict(r)))
            names[r["char_id"]] = r["char_name"]
    for cid, rows in series.items():
        uid = by_id.get(cid) or owner.get(gdb.norm(names[cid]))
        f = fichas.get(uid) if uid is not None else None
        if f is None or len(rows) < 2:
            continue
        last = rows[-1]
        before = [x for x in rows if f.desde is None or x[0] <= f.desde]
        first = before[-1] if before else rows[0]
        if first[0] >= last[0]:
            continue
        a, b = first[1], last[1]
        vals = {"pve": (a["pve"], b["pve"]), "pvp": (a["kill_fame"], b["kill_fame"]),
                "crafting": (a["crafting"], b["crafting"]), "gathering": (a["gathering"], b["gathering"])}
        for k, (x, y) in vals.items():
            if x is None or y is None:
                f.fama.setdefault(k, None)
                continue
            f.fama[k] = (f.fama.get(k) or 0) + max(0, int(y) - int(x))
        f.fama_desde = min(f.fama_desde or first[0], first[0])
        f.fama_hasta = max(f.fama_hasta or last[0], last[0])


def _levels(fichas: Dict[int, Ficha], now: datetime) -> None:
    famas = sorted(f.fama_total for f in fichas.values() if f.fama_total)
    mediana = famas[len(famas) // 2] if famas else None
    for f in fichas.values():
        if f.ingreso is not None and now - f.ingreso < timedelta(days=NEW_DAYS):
            f.nivel = "nuevo"
        elif f.cta_pedidas <= 0:
            f.nivel = "sin_cta"
        elif not f.cumple:
            if f.otro_contenido:
                f.nivel = "fuera_cta"
            elif f.cta_total == 0 and f.cta_anotado_total == 0 and not f.kills and (
                    f.ultima is None or now - f.ultima > timedelta(days=7)):
                f.nivel = "inactivo"
            else:
                f.nivel = "bajo"
        elif f.cta_total >= f.cta_pedidas * 1.5 or f.content or f.splits or f.orbes or (
                mediana and (f.fama_total or 0) >= mediana):
            f.nivel = "muy_activo"
        else:
            f.nivel = "cumple"


def ordenar(fichas: Iterable[Ficha], now: datetime) -> List[Ficha]:
    """Primero los que no llegan al mínimo de CTA (peor proporción primero), después los que cumplen, al final los nuevos."""
    order = {k: i for i, k in enumerate(NIVELES)}
    grupo = lambda f: 0 if f.nivel in BAJO_MINIMO else (2 if f.nivel == "nuevo" else 1)
    ratio = lambda f: (f.cta_total / f.cta_pedidas) if f.cta_pedidas else 99.0
    return sorted(fichas, key=lambda f: (grupo(f), ratio(f), order.get(f.nivel, 99),
                                         -(f.dias_sin_actividad(now) or 9999), (f.char_name or "").casefold()))


# ============================================================
# Pases sugeridos entre Smogg y Smogged
# ============================================================
def sugerencias_guild(semanas: List[Dict[int, Ficha]], main_guild: str, sister_guild: str) -> Dict[str, List[Ficha]]:
    """Con las fichas de las últimas semanas completas (más reciente primero):
    • a la principal: de la hermana, cumplió el mínimo de CTA todas las semanas.
    • a la hermana: de la principal, hizo menos de la mitad de las CTA pedidas todas las semanas.
    Se devuelven con la ficha de la semana más reciente; quien además juega otro contenido va al final de «a la hermana»."""
    if not semanas:
        return {"subir": [], "bajar": []}
    last = semanas[0]
    subir, bajar = [], []
    for uid, f in last.items():
        weeks = [w.get(uid) for w in semanas]
        if any(w is None or w.nivel in ("nuevo", "sin_cta") or w.cta_pedidas <= 0 for w in weeks):
            continue
        g = (f.guild or "").casefold()
        if g == sister_guild.casefold() and all(w.cumple for w in weeks):
            subir.append(f)
        elif g == main_guild.casefold() and all(w.cta_total * 2 < w.cta_pedidas for w in weeks):
            bajar.append(f)
    subir.sort(key=lambda f: (-f.cta_total, -(f.fama_total or 0)))
    bajar.sort(key=lambda f: (f.otro_contenido, f.cta_total, f.fama_total or 0))
    return {"subir": subir, "bajar": bajar}


# ============================================================
# Excel
# ============================================================
COLUMNS = ["Personaje", "Discord ID", "Guild", "Ingreso", "Días en la guild", "Nivel", "Cumple CTA", "CTA asistidas",
           "CTA pedidas", "% CTA", "CTA por killboard", "CTA solo anotado (+20 min voz)", "CTA anotado (total)", "CTA hechas",
           "Skips", "/content", "Splits (sin CTA)", "Orbes", "Puntos orbes", "Fama PvE", "Fama PvP (kill)", "Fama crafteo",
           "Fama recolección", "Fama total", "Fama desde", "Kills", "Muertes", "Asistencias (kb)", "VODs", "Nota coach",
           "Última actividad", "Fuente", "Días sin actividad", "Última conexión Albion", "Ausencias", "Ausencia activa hasta",
           "Actividad en Discord (Wuju Coins)"]


def _d(x: Optional[datetime]):
    return x.astimezone(timezone.utc).replace(tzinfo=None) if x else None


def row(f: Ficha, now: datetime) -> list:
    pct = round(f.cta_total * 100 / f.cta_pedidas) if f.cta_pedidas else None
    return [f.char_name, str(f.user_id), f.guild, _d(f.ingreso), (now - f.ingreso).days if f.ingreso else None,
            NIVELES.get(f.nivel, ("", f.nivel))[1], "Sí" if f.cumple else "No", f.cta_total, f.cta_pedidas, pct,
            f.cta_kb, f.cta_anotado, f.cta_anotado_total, f.cta_hechas, f.skips, f.content, f.splits, f.orbes, f.orbes_pts,
            f.fama.get("pve"), f.fama.get("pvp"), f.fama.get("crafting"), f.fama.get("gathering"), f.fama_total, _d(f.fama_desde),
            f.kills, f.deaths, f.asistencias_kb, f.vods, f.nota_coach, _d(f.ultima), f.ultima_fuente,
            f.dias_sin_actividad(now), _d(f.ultima_conexion), len(f.ausencias),
            _d(_dt(f.ausencia_activa["hasta"])) if f.ausencia_activa else None, f.discord_eco]


def to_xlsx(fichas: List[Ficha], sugerencias: Dict[str, List[Ficha]], titulo: str, now: datetime) -> Optional[bytes]:
    """Excel con las hojas Ranking, Bajo el mínimo y Cambio de guild. None si falta openpyxl."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        return None
    fills = {"inactivo": "F8CBAD", "bajo": "FCE4D6", "fuera_cta": "E4DFEC", "cumple": "E2EFDA", "muy_activo": "C6EFCE", "nuevo": "DDEBF7"}
    wb = Workbook()

    def sheet(ws, rows: List[Ficha], extra: Optional[str] = None):
        ws.append([titulo])
        ws["A1"].font = Font(bold=True)
        head = COLUMNS + ([extra] if extra else [])
        ws.append(head)
        for c in range(1, len(head) + 1):
            ws.cell(row=2, column=c).font = Font(bold=True)
        for f in rows:
            ws.append(row(f, now) + ([extra_val(f)] if extra else []))
            color = fills.get(f.nivel)
            if color:
                for c in range(1, len(head) + 1):
                    ws.cell(row=ws.max_row, column=c).fill = PatternFill("solid", fgColor=color)
        for i, name in enumerate(head, 1):
            ws.column_dimensions[get_column_letter(i)].width = max(10, min(28, len(name) + 2))
        ws.freeze_panes = "B3"
        for r in ws.iter_rows(min_row=3):
            for cell in r:
                if isinstance(cell.value, datetime):
                    cell.number_format = "yyyy-mm-dd hh:mm"

    extra_val = lambda f: ""
    ws = wb.active
    ws.title = "Ranking"
    sheet(ws, fichas)
    sheet(wb.create_sheet("Bajo el mínimo"), [f for f in fichas if f.nivel in BAJO_MINIMO])
    ws = wb.create_sheet("Cambio de guild")
    pase = {}
    for f in sugerencias.get("subir", []):
        pase[f.user_id] = f"Pasar a la principal (de {f.guild})"
    for f in sugerencias.get("bajar", []):
        pase[f.user_id] = f"Pasar a la hermana (de {f.guild})" + (" · juega otro contenido" if f.otro_contenido else "")
    extra_val = lambda f: pase.get(f.user_id, "")
    sheet(ws, sugerencias.get("subir", []) + sugerencias.get("bajar", []), "Sugerencia")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
