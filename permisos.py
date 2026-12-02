"""Quién puede hacer qué: los roles de la guild y las reglas de permisos, en un solo lugar.

Cada ID se lee de la variable de entorno del mismo nombre; si no está, usa el ID del servidor de Smogg.
Los módulos importan los IDs y las reglas desde acá en lugar de copiarlos: si cambia un rol en Discord,
alcanza con cambiar la variable (o el valor por defecto de este archivo) y todo el bot lo respeta.

Este archivo no importa nada del proyecto, así cualquier módulo lo puede usar sin ciclos.
"""
import os


def _env_id(name: str, default: int, *aliases: str) -> int:
    """ID de rol desde la variable `name` (o, si no está, desde alguno de sus nombres anteriores)."""
    for key in (name, *aliases):
        value = (os.getenv(key) or "").strip()
        if value:
            return int(value)
    return default


# ---------- Roles de jerarquía ----------
STAFF_ROLE_ID = _env_id("STAFF_ROLE_ID", 1257896709246423083)
COUNCIL_ROLE_ID = _env_id("COUNCIL_ROLE_ID", 1257896977220501557)
CALLER_ROLE_ID = _env_id("CALLER_ROLE_ID", 1559711827422617720)
RECRUITER_ROLE_ID = _env_id("RECRUITER_ROLE_ID", 1257896905099444354)

# ---------- Membresía ----------
MIEMBRO_ROLE_ID = _env_id("MIEMBRO_ROLE_ID", 1257896455860129822)
PUBLIC_ROLE_ID = _env_id("PUBLIC_ROLE_ID", 1266805315547041902)
OBSERVACION_ROLE_ID = _env_id("OBSERVACION_ROLE_ID", 1559680220800360519)
# Legacy (hoy "Core member"): prioridad en Party 1 de la CTA y se destaca en /stats.
LEGACY_ROLE_ID = _env_id("LEGACY_ROLE_ID", 1465833385804038427, "CORE_MEMBER_ROLE_ID")

# ---------- Roles de tareas ----------
OPINOLOGO_ROLE_ID = _env_id("OPINOLOGO_ROLE_ID", 1559747434651852880)
COACHING_ROLE_ID = _env_id("COACHING_ROLE_ID", 1566691393726980167)
CONTENT_CREATOR_ROLE_ID = _env_id("CONTENT_CREATOR_ROLE_ID", 1258562816512884808)  # puede usar /content
LOG_UPLOADER_ROLE_ID = _env_id("LOG_UPLOADER_ROLE_ID", 1462619849221079235)        # puede subir combatlog y chestlog

# ---------- Roles de CTA ----------
BOMB_ROLE_ID = _env_id("BOMB_ROLE_ID", 1565982191945519194)                  # se anota con «bomb» en el hilo de la CTA
COMBAT_LOOTER_ROLE_ID = _env_id("COMBAT_LOOTER_ROLE_ID", 1570558058105544714)  # se anota con «cl» y entra al split como looter


# ============================================================
# Reglas
# ============================================================
def role_ids(member) -> set:
    """IDs de los roles de un miembro (vacío si no es un miembro del servidor)."""
    return {getattr(r, "id", None) for r in getattr(member, "roles", None) or []}


def has_any_role(member, *ids: int) -> bool:
    return bool(role_ids(member) & set(ids))


def is_owner_or_admin(member) -> bool:
    """Dueño del servidor o con permiso de Administrador."""
    guild = getattr(member, "guild", None)
    if guild is not None and getattr(guild, "owner_id", None) == getattr(member, "id", object()):
        return True
    perms = getattr(member, "guild_permissions", None)
    return bool(perms and perms.administrator)


def is_staff(member) -> bool:
    return has_any_role(member, STAFF_ROLE_ID)


def is_council_or_admin(member) -> bool:
    """Council, dueño del servidor o administrador."""
    return has_any_role(member, COUNCIL_ROLE_ID) or is_owner_or_admin(member)


def is_staff_or_council(member) -> bool:
    """Staff, Council, dueño del servidor o administrador."""
    return is_staff(member) or is_council_or_admin(member)


def is_member(member) -> bool:
    """Miembro de la guild (o Staff/Council/admin)."""
    return has_any_role(member, MIEMBRO_ROLE_ID) or is_staff_or_council(member)


def is_cta_manager(member) -> bool:
    """Puede iniciar y administrar CTA: Staff, Caller, Council y administradores."""
    return is_staff_or_council(member) or has_any_role(member, CALLER_ROLE_ID)


def can_upload_logs(member) -> bool:
    """Puede subir combatlog y chestlog: el rol de logs, Staff, Council y administradores."""
    return is_staff_or_council(member) or has_any_role(member, LOG_UPLOADER_ROLE_ID)
