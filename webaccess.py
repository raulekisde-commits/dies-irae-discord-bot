"""/web habilitar | quitar | lista: quién puede entrar a la web de Smogg con su cuenta de Discord.

La lista vive en Supabase (tabla guild_access_discord, migración v17 de la web). El bot la cambia con la función
bot_web_access y la misma clave que las specs y las CTA (SMOGG_SPECS_KEY o /clave-specs). Acá no hay nada de Discord."""
from typing import List, Optional

ROLES = {"miembro": "member", "staff": "staff"}
ROLE_LABEL = {"member": "Miembro (solo ve)", "staff": "Staff (crea y edita)"}


def _call(key: str, action: str, **kw):
    import compoweb
    if not key:
        raise compoweb.WebError("Falta la clave del bot para la web de Smogg (/clave-specs o SMOGG_SPECS_KEY).")
    body = {"p_key": key, "p_action": action}
    body.update({f"p_{k}": v for k, v in kw.items() if v is not None})
    return compoweb._smogg_post("bot_web_access", body)


def enable(key: str, discord_id: int, role: str, name: Optional[str], actor_id: int) -> dict:
    role = ROLES.get(role, role)
    if role not in ROLE_LABEL:
        raise ValueError("rol inválido")
    return _call(key, "add", discord_id=str(int(discord_id)), role=role, name=(name or "").strip()[:60] or None,
                 actor=str(int(actor_id))) or {}


def disable(key: str, discord_id: int) -> dict:
    return _call(key, "remove", discord_id=str(int(discord_id))) or {}


def listing(key: str) -> List[dict]:
    out = _call(key, "list")
    return out if isinstance(out, list) else []


def format_list(rows: List[dict], limit: int = 60) -> str:
    """Texto para Discord: staff primero, después miembros."""
    if not rows:
        return "Todavía no hay cuentas de Discord habilitadas en la web."
    lines = []
    for role in ("staff", "member"):
        group = [r for r in rows if r.get("role") == role]
        if not group:
            continue
        lines.append(f"**{ROLE_LABEL[role]}** · {len(group)}")
        for r in group[:limit]:
            name = (r.get("name") or "").replace("*", "").replace("_", "\\_")
            lines.append(f"• <@{r['discord_id']}>" + (f" ({name})" if name else ""))
        if len(group) > limit:
            lines.append(f"… y {len(group) - limit} más")
    return "\n".join(lines)
