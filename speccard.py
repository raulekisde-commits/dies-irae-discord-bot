"""Imagen con la spec de la rama main de cada arma de un jugador (tickets de Foco Donor). Usa los íconos y fuentes de buildcard."""
import io
import re
from typing import Dict, List, Optional

from PIL import Image, ImageDraw

import buildcard as bc
from foco_db import SPEC_ITEMS as WEAPON_MAIN, tree_of, tree_of

COLS, CELL_W, CELL_H, ICON = 3, 380, 128, 96


def _color(level: Optional[int]):
    if level is None:
        return bc.DIM
    return bc.GREEN if level >= 100 else bc.GOLD if level >= 50 else bc.BLUE


def render(player: str, weapons: List[str], specs: Dict[str, int]) -> bytes:
    """weapons: nombres de arma del ticket (claves de WEAPON_MAIN). specs: {ítem base: nivel}."""
    weapons = [w for w in weapons if w in WEAPON_MAIN]
    cols = max(1, min(COLS, len(weapons)))
    rows = max(1, (len(weapons) + cols - 1) // cols)
    w = bc.M * 2 + cols * CELL_W + (cols - 1) * 16
    h = 110 + rows * (CELL_H + 16) + bc.M
    img = Image.new("RGBA", (w, h), bc.BG + (255,))
    d = ImageDraw.Draw(img)
    d.text((bc.M, 30), f"Specs de {player}"[:60], font=bc.font(30, True), fill=bc.TEXT)
    d.text((bc.M, 70), "Spec de crafteo · Foco Donor", font=bc.font(16), fill=bc.MUTED)
    for i, weapon in enumerate(weapons):
        key, branch = WEAPON_MAIN[weapon]
        x = bc.M + (i % cols) * (CELL_W + 16)
        y = 110 + (i // cols) * (CELL_H + 16)
        bc.card(img, (x, y, x + CELL_W, y + CELL_H), radius=14)
        d = ImageDraw.Draw(img)
        icon_id = f"T8_{key}" if not re.match(r"^T\d_", key) else key.replace("T4_", "T8_", 1)   # refinamiento: ya trae el tier
        bc.put(img, bc.icon_box(icon_id, ICON), x + 16, y + 16)
        d = ImageDraw.Draw(img)
        tx = x + 16 + ICON + 16
        d.text((tx, y + 18), branch, font=bc.font(20, True), fill=bc.TEXT)
        d.text((tx, y + 44), weapon, font=bc.font(14), fill=bc.MUTED)
        level = specs.get(key)
        d.text((tx, y + 66), "—" if level is None else str(level), font=bc.font(34, True), fill=_color(level))
        bx0, bx1, by = tx + 90, x + CELL_W - 18, y + 86
        d.rounded_rectangle((bx0, by, bx1, by + 10), radius=5, fill=bc.SLOT_BG)
        if level:
            d.rounded_rectangle((bx0, by, bx0 + max(10, int((bx1 - bx0) * level / 100)), by + 10), radius=5, fill=_color(level))
        others = sorted(((specs[k], n) for k, n in tree_of(weapon) if k != key and specs.get(k)), reverse=True)
        if others:   # el resto de la línea con spec, de mayor a menor
            f = bc.font(13)
            txt = "También: " + ", ".join(f"{n} {lv}" for lv, n in others)
            while d.textlength(txt, font=f) > x + CELL_W - 18 - tx and len(txt) > 12:
                txt = txt[:-2] + "…"
            d.text((tx, y + 104), txt, font=f, fill=bc.MUTED)
    if not weapons:
        d.text((bc.M, 120), "No eligió armas, armaduras, off-hands ni materiales.", font=bc.font(20), fill=bc.MUTED)
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG", optimize=True)
    return out.getvalue()
