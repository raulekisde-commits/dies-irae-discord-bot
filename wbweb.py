"""/wb de Bounders en la web de Smogg: el bot manda cada /wb (quién lo tiró, compo, estado y horas) para que el recolector de loot
sepa cuándo empezó y terminó. Es una COPIA: el dato de verdad sigue en la base del bot (bounders_db.wb_runs).

Se guarda con la función bot_wb_push de Supabase (migración v25 de la web), con la misma clave del bot que las CTA:
SMOGG_SPECS_KEY o la cargada con /clave-specs. Sin clave no se manda nada y el /wb en Discord sigue igual.
Acá está la parte sin Discord: armar lo que se manda y mandarlo."""
from typing import Optional

STATUSES = ("signup", "running", "closed", "cancelled")


def build_payload(run, guild_id: int, creator_name: Optional[str] = None, creator_char: Optional[str] = None) -> dict:
    """Lo que se guarda en la web. Los ids de Discord van como texto (en JavaScript un número tan largo pierde precisión).
    `run` es un bounders_db.Run. Las horas ya están en ISO UTC."""
    return {
        "guild_id": str(int(guild_id)),
        "run_id": int(run.id),
        "status": run.status if run.status in STATUSES else "signup",
        "creator_id": str(int(run.created_by)),
        "creator_name": str(creator_name or "")[:60],
        "creator_char": str(creator_char or "")[:40],
        "comp": str(run.comp_name or "")[:80],
        "created_at": run.created_at or None,        # comando /wb (inicio de la inscripción)
        "started_at": run.started_at or None,        # «Empezar» (fin de la inscripción)
        "ended_at": run.ended_at or None,            # «Finalizar» o cancelación
    }


def push(payload: dict, key: str):
    """1 pedido a Supabase (RPC bot_wb_push). Lanza compoweb.WebError si falla."""
    import compoweb
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    return compoweb._smogg_post("bot_wb_push", {"p_key": key, "p_payload": payload})
