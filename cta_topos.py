"""Topos: gente que estuvo en el canal de voz de una CTA sin estar anotada (sin Discord).

No es un warning: se cuenta aparte, como % de las CTA en que esa persona estuvo en voz. Lo muestra la web (Jugadores → Topos)
y el hilo de stats de cada CTA. Cuentan las CTA terminadas y el mismo mínimo de voz que ctavoice.
Los anotados como Bomb y la gente de las bombs nunca son topos (muchas veces se organizan por su lado)."""
from typing import Dict, Iterable, List, Set

import ctavoice as cv
from dbutil import connect


def bomb_people(db_path: str, guild_id: int, role_holders: Iterable[int] = ()) -> Set[int]:
    """Integrantes y callers de las bombs de /bomb, más quienes tienen el rol Bomb en Discord."""
    import bombs_db
    out = {int(u) for u in role_holders}
    for b in bombs_db.groups(db_path, guild_id):
        out |= {int(u) for u in b["members"]} | {int(b["caller_id"])}
    return out


def of_cta(voice: Iterable[int], positions: Iterable[dict], bombs: Iterable[int] = ()) -> Set[int]:
    """voice: quienes estuvieron en voz el mínimo. positions: filas de cta_positions (Bomb y Combat Looter incluidos)."""
    return set(voice) - {int(p["user_id"]) for p in positions} - set(bombs)


def rates(db_path: str, guild_id: int, bombs: Iterable[int] = ()) -> Dict[int, List]:
    """{user_id: [CTA en voz sin anotarse, CTA en voz, fecha de la última sin anotarse o None]} de las CTA terminadas."""
    bombs = set(bombs)
    conn = connect(db_path)
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cta_voice_sessions'").fetchone():
            return {}
        secs: Dict[int, Dict[int, float]] = {}
        last_seen: Dict[int, str] = {}
        for r in conn.execute("SELECT s.cta_id, s.user_id, s.joined_at, s.left_at FROM cta_voice_sessions s "
                              "JOIN cta_runs c ON c.id=s.cta_id "
                              "WHERE c.guild_id=? AND c.kind='cta' AND c.final_state='finished' AND s.left_at IS NOT NULL", (guild_id,)):
            cta, uid = int(r["cta_id"]), int(r["user_id"])
            span = max(0.0, (cv._dt(r["left_at"]) - cv._dt(r["joined_at"])).total_seconds())
            users = secs.setdefault(cta, {})
            users[uid] = users.get(uid, 0.0) + span
            last_seen[cta] = max(last_seen.get(cta, ""), r["left_at"])
        signed: Dict[int, List[dict]] = {}
        for r in conn.execute("SELECT cta_id, user_id FROM cta_positions"):
            signed.setdefault(int(r["cta_id"]), []).append({"user_id": r["user_id"]})
    finally:
        conn.close()
    out: Dict[int, List] = {}
    for cta, users in secs.items():
        voice = {u for u, s in users.items() if s >= cv.MIN_PRESENT_SECONDS}
        topos = of_cta(voice, signed.get(cta, []), bombs)
        for uid in voice:
            row = out.setdefault(uid, [0, 0, None])
            row[1] += 1
            if uid in topos:
                row[0] += 1
                row[2] = max(row[2] or "", last_seen[cta])
    return out

