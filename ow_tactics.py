"""
Overwatch Tactics Board
=======================
Controles:
  - Arrastrar íconos   : Click izquierdo sobre un ícono y mover
  - Dibujar flecha     : Click derecho, arrastrar y soltar
    - Flecha de movimiento: Alt + click izquierdo en héroe y arrastrar
  - Agregar nota       : Doble click en área vacía → escribir → Enter
  - Deshacer           : Ctrl+Z
  - Guardar imagen     : Ctrl+S
    - Cambiar de mapa    : M (Shift+M para volver)
    - Mostrar/Ocultar panel: TAB
  - Cambiar equipo     : Click en el ícono del equipo (panel lateral)
  - Borrar flecha      : Click derecho sobre una flecha existente

Estructura de carpetas (opcional):
  heroes/   → imágenes PNG de caras de héroes (ej: tracer.png, mercy.png)
  maps/     → imagen del mapa (ej: map.png)
  Si no existen, se usan placeholders de colores.
"""

import pygame
import pygame.gfxdraw
import sys
import os
import math
import json
from datetime import datetime
from pathlib import Path

# ── Configuración ──────────────────────────────────────────────────────────────
SCREEN_W, SCREEN_H = 1280, 800
PANEL_W = 256
MAP_AREA   = pygame.Rect(0, 0, SCREEN_W, SCREEN_H)
PANEL_AREA = pygame.Rect(SCREEN_W - PANEL_W, 0, PANEL_W, SCREEN_H)
ICON_SIZE  = 52
ARROW_COLOR_T1 = (57, 255, 20)    # verde fluo – equipo 1
ARROW_COLOR_T2 = (255, 36,  36)   # rojo fluo  – equipo 2
ARROW_WIDTH_MAIN = 12
ARROW_WIDTH_MOVE = 10
ARROW_WIDTH_PREVIEW = 8
BG_PANEL   = (18, 22, 30)
BG_MAP     = (30, 35, 45)
FONT_NAME  = None   # usa fuente por defecto de pygame

# Héroes de ejemplo con colores fallback
HEROES = [
    {"name": "Tracer",    "role": "damage",  "color": (255, 165,  0)},
    {"name": "Mercy",     "role": "support", "color": (255, 215,  0)},
    {"name": "Reinhardt", "role": "tank",    "color": (100, 149, 237)},
    {"name": "Genji",     "role": "damage",  "color": ( 57, 255,  20)},
    {"name": "Ana",       "role": "support", "color": ( 80, 200, 180)},
    {"name": "D.Va",      "role": "tank",    "color": (255, 105, 180)},
    {"name": "Soldier76", "role": "damage",  "color": ( 50, 120, 200)},
    {"name": "Lucio",     "role": "support", "color": ( 50, 220,  80)},
    {"name": "Zarya",     "role": "tank",    "color": (220,  80, 180)},
    {"name": "Hanzo",     "role": "damage",  "color": (200, 170,  80)},
]

ROLE_COLORS = {"tank": (100,149,237), "damage": (220,80,60), "support": (80,200,120)}

HERO_ROLE_HINTS = {
    "ana": "support", "ashe": "damage", "baptiste": "support", "bastion": "damage",
    "brigitte": "support", "cassidy": "damage", "doomfist": "tank", "dva": "tank",
    "echo": "damage", "freja": "damage", "genji": "damage", "hanzo": "damage",
    "hazard": "tank", "illari": "support", "junker_queen": "tank", "juno": "support",
    "kiriko": "support", "lifeweaver": "support", "lucio": "support", "mauga": "tank",
    "mei": "damage", "mercy": "support", "moira": "support", "orisa": "tank",
    "pharah": "damage", "ramattra": "tank", "reaper": "damage", "reinhardt": "tank",
    "roadhog": "tank", "sigma": "tank", "sojourn": "damage", "soldier_76": "damage",
    "sombra": "damage", "symmetra": "damage", "torbjorn": "damage", "tracer": "damage",
    "venture": "damage", "widowmaker": "damage", "winston": "tank", "wrecking_ball": "tank",
    "zarya": "tank", "zenyatta": "support",
}

DEFAULT_TEAM1_PREFS = ["reinhardt", "soldier_76", "cassidy", "ana", "lucio"]
DEFAULT_TEAM2_PREFS = ["dva", "tracer", "hanzo", "mercy", "kiriko"]

DEFAULT_MAP_NAME = "MAP OVERVIEW"
ROLE_FILTERS = [("tank", "TANK"), ("damage", "DPS"), ("support", "SUPPORT")]


# ── Helpers de imagen ──────────────────────────────────────────────────────────
def load_image(path, size):
    try:
        img = pygame.image.load(path).convert_alpha()
        return pygame.transform.smoothscale(img, size)
    except Exception:
        return None


def key_to_name(key):
    return " ".join(part.capitalize() for part in key.replace("-", "_").split("_"))


def map_stem_to_name(stem):
    ignored_tokens = {
        "topdown", "top", "down", "top_down", "overhead", "minimap",
        "tactical", "cenital", "overview", "map", "ow", "ow2", "overwatch",
    }
    parts = stem.replace("-", "_").lower().split("_")
    cleaned = [part for part in parts if part and part not in ignored_tokens]
    if not cleaned:
        cleaned = ["overview"]
    return " ".join(cleaned).upper()


def clamp(value, low, high):
    return max(low, min(high, value))


def make_placeholder(color, size, label, font_small):
    surf = pygame.Surface(size, pygame.SRCALPHA)
    r = size[0] // 2
    cx, cy = r, r
    # círculo de fondo
    pygame.draw.circle(surf, (*color, 220), (cx, cy), r)
    pygame.draw.circle(surf, (255,255,255,160), (cx, cy), r, 2)
    # iniciales
    initials = label[:2].upper()
    txt = font_small.render(initials, True, (255,255,255))
    surf.blit(txt, txt.get_rect(center=(cx, cy)))
    return surf


def circle_surf(surf, pos, radius, color, width=0):
    pygame.draw.circle(surf, color, pos, radius, width)


def draw_arrow(surf, start, end, color, width=3):
    """Dibuja una flecha con cabeza."""
    if start == end:
        return
    dx, dy = end[0]-start[0], end[1]-start[1]
    length = math.hypot(dx, dy)
    if length < 10:
        return
    # línea
    pygame.draw.line(surf, color, start, end, width)
    # cabeza
    angle = math.atan2(dy, dx)
    head_len = max(22, width * 4)
    head_angle = math.radians(30)
    for side in (-1, 1):
        ax = end[0] - head_len * math.cos(angle - side * head_angle)
        ay = end[1] - head_len * math.sin(angle - side * head_angle)
        pygame.draw.line(surf, color, end, (int(ax), int(ay)), width)


def point_to_segment_dist(p, a, b):
    """Distancia de punto p al segmento ab."""
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx-ax, by-ay
    if dx == dy == 0:
        return math.hypot(px-ax, py-ay)
    t = max(0, min(1, ((px-ax)*dx + (py-ay)*dy) / (dx*dx+dy*dy)))
    return math.hypot(px - (ax+t*dx), py - (ay+t*dy))


# ── Clase principal ────────────────────────────────────────────────────────────
class TacticsBoard:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Overwatch – Tactics Board")

        self.font       = pygame.font.SysFont(FONT_NAME, 14, bold=True)
        self.font_small = pygame.font.SysFont(FONT_NAME, 12)
        self.font_big   = pygame.font.SysFont(FONT_NAME, 18, bold=True)
        self.font_note  = pygame.font.SysFont(FONT_NAME, 14)

        self.clock = pygame.time.Clock()

        self.selected_icon_idx = None
        self.hero_list_scroll = 0
        self.hero_option_rects = []
        self.role_filter_rects = []
        self.current_role_filter = "tank"

        self.hero_library = self._build_hero_library()

        # ── Mapas ──
        self.available_maps = self._discover_maps()
        self.active_map_idx = 0
        self.active_map_name = DEFAULT_MAP_NAME
        self.map_surf = None
        self.zoom = 1.0
        self.min_zoom = 0.55
        self.max_zoom = 2.4
        self.camera = [MAP_AREA.w / 2, MAP_AREA.h / 2]
        self.panning = False
        self.pan_last_mouse = (0, 0)
        if self.available_maps:
            self._set_active_map(self._get_default_map_index())
        else:
            print("[!] No se encontraron map overviews validos en assets/images/maps o maps.")
            print("    Usa nombres con tokens como: topdown, overview, overhead, minimap, cenital.")
            self.map_surf = self._make_default_map()

        # ── Íconos de héroes ──
        self.icons = []   # lista de dicts con pos, surf, team, name
        default_keys = self._build_default_lineup_keys()
        for i, hero_key in enumerate(default_keys):
            hero_data = self._hero_data_from_key(hero_key)
            team = 1 if i < 5 else 2
            self.icons.append({
                "name": hero_data["name"],
                "hero_key": hero_data["key"],
                "role": hero_data["role"],
                "color": hero_data["color"],
                "surf": hero_data["surf"],
                "pos": [0, 0],
                "team": team,
                "on_map": True,
            })

        self._place_default_formation()

        # ── Estado ──
        self.dragging     = None   # índice del ícono arrastrado
        self.drag_offset  = (0, 0)
        self.dragging_team_indices = []
        self.drag_team_start_mouse = None
        self.drag_team_start_positions = {}
        self.arrows       = []     # [(start, end, team)]
        self.move_arrows  = []     # [{"icon_idx": int, "end": (x, y)}]
        self.drawing_arrow= False
        self.arrow_start  = None
        self.drawing_move_arrow = False
        self.move_arrow_icon_idx = None
        self.arrow_team   = 1
        self.notes        = []     # [(x, y, texto)]
        self.typing_note  = False
        self.note_pos     = None
        self.note_text    = ""
        self.history      = []     # para undo
        self.active_team  = 1      # equipo activo para flechas
        self.show_help    = True
        self.show_panel   = True
        self._team_btn_rects = []

    def _build_hero_library(self):
        library = {}
        hero_dir = Path("assets/images/heroes")
        exts = {".png", ".jpg", ".jpeg", ".webp", ".jfif"}

        if hero_dir.exists():
            for file in sorted(hero_dir.iterdir()):
                if not file.is_file() or file.suffix.lower() not in exts:
                    continue
                key = file.stem.lower().replace("-", "_")
                role = HERO_ROLE_HINTS.get(key, "damage")
                color = ROLE_COLORS.get(role, (180, 180, 180))
                img = load_image(str(file), (ICON_SIZE, ICON_SIZE))
                if img is None:
                    img = make_placeholder(color, (ICON_SIZE, ICON_SIZE), key_to_name(key), self.font_small)
                library[key] = {
                    "key": key,
                    "name": key_to_name(key),
                    "role": role,
                    "color": color,
                    "surf": img,
                }

        if not library:
            for hero in HEROES:
                key = hero["name"].lower().replace(".", "").replace(" ", "_")
                img = make_placeholder(hero["color"], (ICON_SIZE, ICON_SIZE), hero["name"], self.font_small)
                library[key] = {
                    "key": key,
                    "name": hero["name"],
                    "role": hero["role"],
                    "color": hero["color"],
                    "surf": img,
                }

        return library

    def _discover_maps(self):
        exts = {".png", ".jpg", ".jpeg", ".webp"}
        tokens = (
            "topdown", "top_down", "overhead", "minimap", "tactical", "cenital",
            "overview", "top-view", "topview", "birdview", "birdseye",
        )
        overview_files = []

        for map_dir in (Path("assets/images/maps"), Path("maps")):
            if not map_dir.exists():
                continue
            for file in sorted(map_dir.iterdir()):
                if not file.is_file() or file.suffix.lower() not in exts:
                    continue
                stem = file.stem.lower()
                if any(token in stem for token in tokens) or stem.isdigit():
                    overview_files.append(file)

        maps = []
        for file in overview_files:
            img = load_image(str(file), (MAP_AREA.w, MAP_AREA.h))
            if img is not None:
                maps.append({
                    "path": file,
                    "stem": file.stem.lower(),
                    "name": map_stem_to_name(file.stem),
                    "surf": img,
                })
        return maps

    def _get_default_map_index(self):
        for i, data in enumerate(self.available_maps):
            if data.get("stem") == "1":
                return i
        return 0

    def _set_active_map(self, idx):
        if not self.available_maps:
            return
        self.active_map_idx = idx % len(self.available_maps)
        active = self.available_maps[self.active_map_idx]
        self.active_map_name = active["name"]
        self.map_surf = active["surf"]

    def _cycle_map(self, step=1):
        if not self.available_maps:
            return
        self._set_active_map(self.active_map_idx + step)

    def _clamp_camera(self):
        half_w = MAP_AREA.w / (2 * self.zoom)
        half_h = MAP_AREA.h / (2 * self.zoom)
        if half_w >= MAP_AREA.w / 2:
            self.camera[0] = MAP_AREA.w / 2
        else:
            self.camera[0] = clamp(self.camera[0], half_w, MAP_AREA.w - half_w)

        if half_h >= MAP_AREA.h / 2:
            self.camera[1] = MAP_AREA.h / 2
        else:
            self.camera[1] = clamp(self.camera[1], half_h, MAP_AREA.h - half_h)

    def _world_to_screen(self, pos):
        x = (pos[0] - self.camera[0]) * self.zoom + MAP_AREA.w / 2
        y = (pos[1] - self.camera[1]) * self.zoom + MAP_AREA.h / 2
        return (int(x), int(y))

    def _screen_to_world(self, pos):
        x = (pos[0] - MAP_AREA.w / 2) / self.zoom + self.camera[0]
        y = (pos[1] - MAP_AREA.h / 2) / self.zoom + self.camera[1]
        return (x, y)

    def _zoom_at_screen_pos(self, mouse_pos, zoom_factor):
        old_zoom = self.zoom
        new_zoom = clamp(old_zoom * zoom_factor, self.min_zoom, self.max_zoom)
        if abs(new_zoom - old_zoom) < 1e-6:
            return

        world_before = self._screen_to_world(mouse_pos)
        self.zoom = new_zoom
        self.camera[0] = world_before[0] - (mouse_pos[0] - MAP_AREA.w / 2) / self.zoom
        self.camera[1] = world_before[1] - (mouse_pos[1] - MAP_AREA.h / 2) / self.zoom
        self._clamp_camera()

    def _hero_data_from_key(self, key):
        if key in self.hero_library:
            return self.hero_library[key]
        for data in self.hero_library.values():
            return data
        fallback = HEROES[0]
        img = make_placeholder(fallback["color"], (ICON_SIZE, ICON_SIZE), fallback["name"], self.font_small)
        return {
            "key": fallback["name"].lower(),
            "name": fallback["name"],
            "role": fallback["role"],
            "color": fallback["color"],
            "surf": img,
        }

    def _pick_first_available(self, preferred_keys, used):
        for key in preferred_keys:
            if key in self.hero_library and key not in used:
                return key
        for key in sorted(self.hero_library.keys()):
            if key not in used:
                return key
        return sorted(self.hero_library.keys())[0]

    def _build_default_lineup_keys(self):
        used = set()
        lineup = []
        for prefs in (DEFAULT_TEAM1_PREFS, DEFAULT_TEAM2_PREFS):
            team_pick = []
            for pref in prefs:
                key = self._pick_first_available([pref], used)
                team_pick.append(key)
                used.add(key)
            lineup.extend(team_pick)
        return lineup

    def _place_default_formation(self):
        team_slots = {
            1: [(460, 400), (340, 280), (340, 360), (340, 440), (340, 520)],
            2: [(564, 400), (684, 280), (684, 360), (684, 440), (684, 520)],
        }

        for team in (1, 2):
            team_icons = [ic for ic in self.icons if ic["team"] == team]
            team_icons.sort(key=lambda ic: 0 if ic["role"] == "tank" else (1 if ic["role"] == "damage" else 2))
            for i, ic in enumerate(team_icons[:5]):
                sx, sy = team_slots[team][i]
                ic["pos"] = [sx, sy]
                ic["on_map"] = True

    def _assign_hero_to_icon(self, icon_idx, hero_key):
        data = self._hero_data_from_key(hero_key)
        ic = self.icons[icon_idx]
        ic["hero_key"] = data["key"]
        ic["name"] = data["name"]
        ic["role"] = data["role"]
        ic["color"] = data["color"]
        ic["surf"] = data["surf"]

    # ── Mapa por defecto ──────────────────────────────────────────────────────
    def _make_default_map(self):
        surf = pygame.Surface((MAP_AREA.w, MAP_AREA.h))
        surf.fill((43, 52, 58))

        # Rejilla cenital para ubicar héroes con precisión.
        for x in range(0, MAP_AREA.w, 48):
            col = (62, 72, 78) if x % 96 else (72, 84, 92)
            pygame.draw.line(surf, col, (x, 0), (x, MAP_AREA.h), 1)
        for y in range(0, MAP_AREA.h, 48):
            col = (62, 72, 78) if y % 96 else (72, 84, 92)
            pygame.draw.line(surf, col, (0, y), (MAP_AREA.w, y), 1)

        lanes = [
            (pygame.Rect(40, 300, 320, 190), (70, 90, 95), "SPAWN DEF"),
            (pygame.Rect(330, 320, 170, 150), (92, 108, 112), "PASILLO"),
            (pygame.Rect(490, 300, 110, 190), (132, 117, 78), "PUNTO"),
            (pygame.Rect(600, 320, 170, 150), (92, 108, 112), "PASILLO"),
            (pygame.Rect(750, 300, 234, 190), (95, 78, 72), "SPAWN ATK"),
        ]
        for rect, color, label in lanes:
            pygame.draw.rect(surf, color, rect, border_radius=10)
            pygame.draw.rect(surf, (180, 196, 205), rect, 2, border_radius=10)
            txt = self.font_small.render(label, True, (228, 236, 242))
            surf.blit(txt, txt.get_rect(center=rect.center))

        covers = [
            pygame.Rect(280, 260, 60, 30), pygame.Rect(280, 510, 60, 30),
            pygame.Rect(680, 260, 60, 30), pygame.Rect(680, 510, 60, 30),
            pygame.Rect(510, 230, 70, 35), pygame.Rect(510, 535, 70, 35),
        ]
        for c in covers:
            pygame.draw.rect(surf, (32, 38, 44), c, border_radius=6)
            pygame.draw.rect(surf, (104, 118, 126), c, 1, border_radius=6)

        txt = self.font_big.render(f"{self.active_map_name} - TOP-DOWN", True, (228, 236, 242))
        surf.blit(txt, (MAP_AREA.w//2 - txt.get_width()//2, 10))
        return surf

    # ── Guardar estado para undo ───────────────────────────────────────────────
    def _push_history(self):
        state = {
            "icons":  [(ic["pos"][0], ic["pos"][1], ic["on_map"]) for ic in self.icons],
            "arrows": list(self.arrows),
            "move_arrows": list(self.move_arrows),
            "notes":  list(self.notes),
        }
        self.history.append(state)
        if len(self.history) > 50:
            self.history.pop(0)

    def _undo(self):
        if not self.history:
            return
        state = self.history.pop()
        for i, ic in enumerate(self.icons):
            ic["pos"]    = [state["icons"][i][0], state["icons"][i][1]]
            ic["on_map"] = state["icons"][i][2]
        self.arrows = state["arrows"]
        self.move_arrows = state.get("move_arrows", [])
        self.notes  = state["notes"]

    # ── Hit-test ──────────────────────────────────────────────────────────────
    def _icon_at(self, pos):
        for i in range(len(self.icons)-1, -1, -1):
            ic = self.icons[i]
            r = pygame.Rect(ic["pos"][0]-ICON_SIZE//2, ic["pos"][1]-ICON_SIZE//2,
                            ICON_SIZE, ICON_SIZE)
            if r.collidepoint(pos):
                return i
        return None

    def _arrow_at(self, pos, threshold=8):
        for i, (s, e, t) in enumerate(self.arrows):
            if point_to_segment_dist(pos, s, e) < threshold:
                return i
        return None

    def _move_arrow_at(self, pos, threshold=10):
        for i, data in enumerate(self.move_arrows):
            icon_idx = data["icon_idx"]
            if not (0 <= icon_idx < len(self.icons)):
                continue
            start = tuple(self.icons[icon_idx]["pos"])
            end = data["end"]
            if point_to_segment_dist(pos, start, end) < threshold:
                return i
        return None

    def _set_move_arrow(self, icon_idx, end_pos):
        for data in self.move_arrows:
            if data["icon_idx"] == icon_idx:
                data["end"] = end_pos
                return
        self.move_arrows.append({"icon_idx": icon_idx, "end": end_pos})

    # ── Dibujo ────────────────────────────────────────────────────────────────
    def draw(self):
        # mapa
        scaled_w = max(1, int(MAP_AREA.w * self.zoom))
        scaled_h = max(1, int(MAP_AREA.h * self.zoom))
        scaled_map = pygame.transform.smoothscale(self.map_surf, (scaled_w, scaled_h))
        map_top_left = self._world_to_screen((0, 0))
        self.screen.blit(scaled_map, map_top_left)

        # flechas guardadas
        for s, e, team in self.arrows:
            color = ARROW_COLOR_T1 if team == 1 else ARROW_COLOR_T2
            draw_arrow(
                self.screen,
                self._world_to_screen(s),
                self._world_to_screen(e),
                color,
                max(6, int(ARROW_WIDTH_MAIN * self.zoom)),
            )

        # flechas de movimiento por héroe (ancladas al ícono)
        for data in self.move_arrows:
            icon_idx = data["icon_idx"]
            if not (0 <= icon_idx < len(self.icons)):
                continue
            ic = self.icons[icon_idx]
            start = tuple(ic["pos"])
            end = data["end"]
            color = ARROW_COLOR_T1 if ic["team"] == 1 else ARROW_COLOR_T2
            draw_arrow(
                self.screen,
                self._world_to_screen(start),
                self._world_to_screen(end),
                color,
                max(5, int(ARROW_WIDTH_MOVE * self.zoom)),
            )

        # flecha en construcción
        if self.drawing_arrow and self.arrow_start:
            mx, my = self._screen_to_world(pygame.mouse.get_pos())
            color = ARROW_COLOR_T1 if self.active_team == 1 else ARROW_COLOR_T2
            draw_arrow(
                self.screen,
                self._world_to_screen(self.arrow_start),
                self._world_to_screen((mx, my)),
                color,
                max(4, int(ARROW_WIDTH_PREVIEW * self.zoom)),
            )

        # preview de flecha de movimiento
        if self.drawing_move_arrow and self.move_arrow_icon_idx is not None:
            if 0 <= self.move_arrow_icon_idx < len(self.icons):
                mx, my = self._screen_to_world(pygame.mouse.get_pos())
                ic = self.icons[self.move_arrow_icon_idx]
                color = ARROW_COLOR_T1 if ic["team"] == 1 else ARROW_COLOR_T2
                draw_arrow(
                    self.screen,
                    self._world_to_screen(tuple(ic["pos"])),
                    self._world_to_screen((mx, my)),
                    color,
                    max(4, int(ARROW_WIDTH_PREVIEW * self.zoom)),
                )

        # notas
        for nx, ny, txt in self.notes:
            sx, sy = self._world_to_screen((nx, ny))
            bg = pygame.Surface((len(txt)*8+10, 22), pygame.SRCALPHA)
            bg.fill((0,0,0,160))
            self.screen.blit(bg, (sx, sy-11))
            t = self.font_note.render(txt, True, (255,240,100))
            self.screen.blit(t, (sx+5, sy-9))

        # nota en edición
        if self.typing_note and self.note_pos:
            sx, sy = self._world_to_screen(self.note_pos)
            display = self.note_text + "|"
            bg = pygame.Surface((max(120, len(display)*8+10), 24), pygame.SRCALPHA)
            bg.fill((0,0,0,200))
            self.screen.blit(bg, (sx, sy-12))
            t = self.font_note.render(display, True, (255,240,100))
            self.screen.blit(t, (sx+4, sy-10))

        # íconos
        for ic in self.icons:
            x, y = self._world_to_screen(ic["pos"])
            icon_px = max(30, int(ICON_SIZE * self.zoom))
            half = icon_px // 2
            icon_surf = pygame.transform.smoothscale(ic["surf"], (icon_px, icon_px))
            # sombra
            shadow = pygame.Surface((icon_px+8, icon_px+8), pygame.SRCALPHA)
            pygame.draw.circle(shadow, (0,0,0,100), (icon_px//2+4, icon_px//2+6), half+2)
            self.screen.blit(shadow, (x-half-4, y-half-2))
            # ícono
            self.screen.blit(icon_surf, (x-half, y-half))
            # anillo de equipo
            ring_color = ARROW_COLOR_T1 if ic["team"] == 1 else ARROW_COLOR_T2
            pygame.draw.circle(self.screen, ring_color, (x,y), half+2, max(2, int(3*self.zoom)))
            # nombre
            name_surf = self.font_small.render(ic["name"], True, (255,255,255))
            nx2 = x - name_surf.get_width()//2
            ny2 = y + half + 3
            bg2 = pygame.Surface((name_surf.get_width()+4, name_surf.get_height()+2), pygame.SRCALPHA)
            bg2.fill((0,0,0,140))
            self.screen.blit(bg2, (nx2-2, ny2))
            self.screen.blit(name_surf, (nx2, ny2+1))

        # panel lateral
        if self.show_panel:
            self._draw_panel()
        else:
            self.hero_option_rects = []
            self.role_filter_rects = []
            self._team_btn_rects = []

        # ayuda
        if self.show_help:
            self._draw_help()

        pygame.display.flip()

    def _draw_panel(self):
        panel = pygame.Surface((PANEL_AREA.w, PANEL_AREA.h))
        panel.fill(BG_PANEL)
        pygame.draw.line(panel, (60,70,80), (0,0), (0, PANEL_AREA.h), 2)

        # título
        t = self.font_big.render("TACTICS BOARD", True, (180,200,220))
        panel.blit(t, (PANEL_AREA.w//2 - t.get_width()//2, 10))
        map_title = self.font_small.render(self.active_map_name, True, (130, 170, 190))
        panel.blit(map_title, (PANEL_AREA.w//2 - map_title.get_width()//2, 30))

        map_help = self.font_small.render("M: cambiar mapa", True, (110, 135, 160))
        panel.blit(map_help, (10, 78))

        # selector de equipo activo para flechas
        y0 = 40
        t2 = self.font_small.render("Equipo activo (flechas):", True, (140,160,180))
        panel.blit(t2, (10, y0))
        for ti, (label, col) in enumerate([(f" T1 ", ARROW_COLOR_T1), (f" T2 ", ARROW_COLOR_T2)]):
            bx = 10 + ti*90
            by = y0 + 18
            bw, bh = 80, 26
            selected = (self.active_team == ti+1)
            pygame.draw.rect(panel, col if selected else (40,50,60),
                             (bx, by, bw, bh), border_radius=5)
            if not selected:
                pygame.draw.rect(panel, col, (bx, by, bw, bh), 2, border_radius=5)
            lt = self.font_small.render(f"Equipo {ti+1}", True,
                                        (20,20,20) if selected else (200,200,200))
            panel.blit(lt, (bx + bw//2 - lt.get_width()//2, by+5))

        # separador
        pygame.draw.line(panel, (60,70,80), (10, 94), (PANEL_AREA.w-10, 94))

        # lista de héroes en panel
        t3 = self.font_small.render("Click icono + elegir heroe:", True, (120,140,160))
        panel.blit(t3, (10, 100))

        self.hero_option_rects = []
        self.role_filter_rects = []
        selected_name = "Ninguno"
        if self.selected_icon_idx is not None:
            selected_name = self.icons[self.selected_icon_idx]["name"]
        t4 = self.font_small.render(f"Seleccionado: {selected_name}", True, (200, 220, 230))
        panel.blit(t4, (10, 120))

        # Filtros por categoría de rol
        filter_y = 142
        btn_w = 74
        for i, (role, label) in enumerate(ROLE_FILTERS):
            bx = 10 + i * 80
            rect_rel = pygame.Rect(bx, filter_y, btn_w, 22)
            selected = self.current_role_filter == role
            base_col = ROLE_COLORS[role]
            pygame.draw.rect(panel, base_col if selected else (36, 44, 55), rect_rel, border_radius=4)
            if not selected:
                pygame.draw.rect(panel, base_col, rect_rel, 1, border_radius=4)
            txt = self.font_small.render(label, True, (22, 22, 22) if selected else (210, 220, 230))
            panel.blit(txt, (rect_rel.x + rect_rel.w//2 - txt.get_width()//2, rect_rel.y + 4))
            self.role_filter_rects.append((pygame.Rect(PANEL_AREA.x + rect_rel.x,
                                                       PANEL_AREA.y + rect_rel.y,
                                                       rect_rel.w,
                                                       rect_rel.h), role))

        start_y = 171
        row_h = 24
        visible_rows = 9
        hero_keys = sorted([k for k, v in self.hero_library.items() if v["role"] == self.current_role_filter])
        max_scroll = max(0, len(hero_keys) - visible_rows)
        self.hero_list_scroll = max(0, min(self.hero_list_scroll, max_scroll))

        if self.selected_icon_idx is None:
            hint = self.font_small.render("Selecciona una ficha primero", True, (120, 140, 160))
            panel.blit(hint, (10, start_y))
        elif not hero_keys:
            hint = self.font_small.render("No hay heroes en esta categoria", True, (120, 140, 160))
            panel.blit(hint, (10, start_y))
        else:
            for row in range(visible_rows):
                idx = self.hero_list_scroll + row
                if idx >= len(hero_keys):
                    break
                key = hero_keys[idx]
                hero = self.hero_library[key]
                by = start_y + row * row_h
                rect_rel = pygame.Rect(10, by, PANEL_AREA.w - 20, row_h - 2)
                is_current = self.icons[self.selected_icon_idx].get("hero_key") == key
                pygame.draw.rect(panel, (46, 62, 78) if is_current else (28, 36, 48), rect_rel, border_radius=4)
                pygame.draw.rect(panel, hero["color"], rect_rel, 1, border_radius=4)
                text = self.font_small.render(hero["name"], True, (235, 235, 235))
                panel.blit(text, (rect_rel.x + 8, rect_rel.y + 5))
                self.hero_option_rects.append((pygame.Rect(PANEL_AREA.x + rect_rel.x,
                                                           PANEL_AREA.y + rect_rel.y,
                                                           rect_rel.w,
                                                           rect_rel.h), key))

            if max_scroll > 0:
                scroll_info = self.font_small.render(
                    f"Rueda: {self.hero_list_scroll+1}/{max_scroll+1}", True, (130, 150, 170)
                )
                panel.blit(scroll_info, (10, start_y + visible_rows * row_h + 4))

        self.screen.blit(panel, PANEL_AREA.topleft)

        # botones de equipo (coordenadas absolutas para hit-test)
        self._team_btn_rects = []
        for ti in range(2):
            bx = PANEL_AREA.x + 10 + ti*90
            by = PANEL_AREA.y + 58
            self._team_btn_rects.append(pygame.Rect(bx, by, 80, 26))

    def _draw_help(self):
        lines = [
            "Controles:",
            "  Drag izq  → mover héroe",
            "  Drag héroe del equipo activo → mover equipo",
            "  Drag der  → dibujar flecha",
            "  Alt+Drag izq → flecha movimiento",
            "  Dbl-click → añadir nota",
            "  Ctrl+Z    → deshacer",
            "  Ctrl+S    → guardar PNG",
            "  M / Shift+M → mapa +/-",
            "  Rueda mouse → zoom mapa",
            "  Rueda presionada + drag → mover vista",
            "  TAB       → mostrar/ocultar panel",
            "  H         → ocultar ayuda",
        ]
        w = 210; h = len(lines)*18 + 14
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((10,10,20,210))
        pygame.draw.rect(surf, (80,100,120), (0,0,w,h), 1, border_radius=6)
        for i, line in enumerate(lines):
            color = (200,220,240) if i == 0 else (160,180,200)
            t = self.font_small.render(line, True, color)
            surf.blit(t, (8, 8+i*18))
        self.screen.blit(surf, (MAP_AREA.w - w - 10, MAP_AREA.h - h - 10))

    # ── Guardar imagen ─────────────────────────────────────────────────────────
    def save_screenshot(self):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"tactica_{ts}.png"
        pygame.image.save(self.screen, fname)
        print(f"[✓] Táctica guardada como {fname}")

    # ── Loop principal ─────────────────────────────────────────────────────────
    def run(self):
        last_click_time = 0
        last_click_pos  = (0, 0)
        DBL_CLICK_MS = 350

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()

                # ── Teclado ──
                elif event.type == pygame.KEYDOWN:
                    if self.typing_note:
                        if event.key == pygame.K_RETURN:
                            if self.note_text.strip():
                                self._push_history()
                                self.notes.append((self.note_pos[0], self.note_pos[1],
                                                   self.note_text.strip()))
                            self.typing_note = False
                            self.note_text = ""
                        elif event.key == pygame.K_ESCAPE:
                            self.typing_note = False
                            self.note_text = ""
                        elif event.key == pygame.K_BACKSPACE:
                            self.note_text = self.note_text[:-1]
                        else:
                            if event.unicode and len(self.note_text) < 60:
                                self.note_text += event.unicode
                    else:
                        mods = pygame.key.get_mods()
                        if event.key == pygame.K_z and (mods & pygame.KMOD_CTRL):
                            self._undo()
                        elif event.key == pygame.K_s and (mods & pygame.KMOD_CTRL):
                            self.save_screenshot()
                        elif event.key == pygame.K_m:
                            self._cycle_map(-1 if (mods & pygame.KMOD_SHIFT) else 1)
                        elif event.key == pygame.K_TAB:
                            self.show_panel = not self.show_panel
                        elif event.key == pygame.K_h:
                            self.show_help = not self.show_help

                # ── Mouse down ──
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    pos = event.pos
                    world_pos = self._screen_to_world(pos)
                    now = pygame.time.get_ticks()

                    if event.button == 1:
                        handled_click = False
                        mods = pygame.key.get_mods()
                        panel_contains = self.show_panel and PANEL_AREA.collidepoint(pos)

                        # Botones de equipo en panel
                        if panel_contains:
                            for ti, rect in enumerate(getattr(self, "_team_btn_rects", [])):
                                if rect.collidepoint(pos):
                                    self.active_team = ti + 1
                                    handled_click = True
                                    break

                        # Filtro por categoría (Tank / DPS / Support)
                        if panel_contains and not handled_click:
                            for rect, role in getattr(self, "role_filter_rects", []):
                                if rect.collidepoint(pos):
                                    self.current_role_filter = role
                                    self.hero_list_scroll = 0
                                    handled_click = True
                                    break

                        # Selector de héroes en panel
                        if panel_contains and not handled_click and self.selected_icon_idx is not None:
                            for rect, hero_key in getattr(self, "hero_option_rects", []):
                                if rect.collidepoint(pos):
                                    self._push_history()
                                    self._assign_hero_to_icon(self.selected_icon_idx, hero_key)
                                    handled_click = True
                                    break

                        if not handled_click:
                            # Doble click → nota
                            if (now - last_click_time < DBL_CLICK_MS and
                                    math.hypot(pos[0]-last_click_pos[0], pos[1]-last_click_pos[1]) < 20
                                    and MAP_AREA.collidepoint(pos)
                                    and not panel_contains
                                    and self._icon_at(world_pos) is None):
                                self.typing_note = True
                                self.note_pos    = world_pos
                                self.note_text   = ""
                            else:
                                idx = self._icon_at(world_pos)
                                if idx is not None and not self.typing_note and not panel_contains:
                                    self.selected_icon_idx = idx
                                    if mods & pygame.KMOD_ALT:
                                        self.drawing_move_arrow = True
                                        self.move_arrow_icon_idx = idx
                                    else:
                                        self._push_history()
                                        if self.icons[idx]["team"] == self.active_team:
                                            self.dragging = None
                                            self.dragging_team_indices = [
                                                i for i, ic in enumerate(self.icons)
                                                if ic["team"] == self.active_team
                                            ]
                                            self.drag_team_start_mouse = pos
                                            self.drag_team_start_positions = {
                                                i: tuple(self.icons[i]["pos"]) for i in self.dragging_team_indices
                                            }
                                        else:
                                            self.dragging_team_indices = []
                                            self.drag_team_start_mouse = None
                                            self.drag_team_start_positions = {}
                                            self.dragging    = idx
                                            ic = self.icons[idx]
                                            self.drag_offset = (ic["pos"][0]-world_pos[0], ic["pos"][1]-world_pos[1])
                        last_click_time = now
                        last_click_pos  = pos

                    elif event.button == 3:
                        # Click der → borrar flecha o iniciar dibujo
                        panel_contains = self.show_panel and PANEL_AREA.collidepoint(pos)
                        if MAP_AREA.collidepoint(pos) and not panel_contains:
                            mi = self._move_arrow_at(world_pos)
                            if mi is not None:
                                self._push_history()
                                self.move_arrows.pop(mi)
                            else:
                                ai = self._arrow_at(world_pos)
                                if ai is not None:
                                    self._push_history()
                                    self.arrows.pop(ai)
                                else:
                                    self.drawing_arrow = True
                                    self.arrow_start   = world_pos

                    elif event.button == 2:
                        panel_contains = self.show_panel and PANEL_AREA.collidepoint(pos)
                        if MAP_AREA.collidepoint(pos) and not panel_contains:
                            self.panning = True
                            self.pan_last_mouse = pos

                    elif event.button in (4, 5):
                        # Rueda del mouse para scroll de lista de héroes en panel
                        if self.show_panel and PANEL_AREA.collidepoint(pos) and self.selected_icon_idx is not None:
                            delta = -1 if event.button == 4 else 1
                            self.hero_list_scroll += delta
                        else:
                            self._zoom_at_screen_pos(pos, 1.1 if event.button == 4 else 1/1.1)

                # ── Mouse up ──
                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1:
                        world_end = self._screen_to_world(event.pos)
                        if self.dragging_team_indices:
                            for idx in self.dragging_team_indices:
                                self.icons[idx]["on_map"] = MAP_AREA.collidepoint(self.icons[idx]["pos"])
                            self.dragging_team_indices = []
                            self.drag_team_start_mouse = None
                            self.drag_team_start_positions = {}

                        if self.dragging is not None:
                            ic = self.icons[self.dragging]
                            ic["on_map"] = MAP_AREA.collidepoint(ic["pos"])
                            self.dragging = None

                        if self.drawing_move_arrow and self.move_arrow_icon_idx is not None:
                            end = world_end
                            if MAP_AREA.collidepoint(event.pos):
                                icon_pos = self.icons[self.move_arrow_icon_idx]["pos"]
                                if math.hypot(end[0]-icon_pos[0], end[1]-icon_pos[1]) > 20:
                                    self._push_history()
                                    self._set_move_arrow(self.move_arrow_icon_idx, end)
                            self.drawing_move_arrow = False
                            self.move_arrow_icon_idx = None

                    elif event.button == 3 and self.drawing_arrow:
                        end = self._screen_to_world(event.pos)
                        panel_contains = self.show_panel and PANEL_AREA.collidepoint(event.pos)
                        if MAP_AREA.collidepoint(event.pos) and not panel_contains and self.arrow_start:
                            if math.hypot(end[0]-self.arrow_start[0],
                                          end[1]-self.arrow_start[1]) > 20:
                                self._push_history()
                                self.arrows.append((self.arrow_start, end, self.active_team))
                        self.drawing_arrow = False
                        self.arrow_start   = None

                    elif event.button == 2:
                        self.panning = False

                # ── Mouse move ──
                elif event.type == pygame.MOUSEMOTION:
                    if self.panning:
                        dx = event.pos[0] - self.pan_last_mouse[0]
                        dy = event.pos[1] - self.pan_last_mouse[1]
                        self.camera[0] -= dx / self.zoom
                        self.camera[1] -= dy / self.zoom
                        self._clamp_camera()
                        self.pan_last_mouse = event.pos

                    if self.dragging_team_indices and self.drag_team_start_mouse is not None:
                        world_pos = self._screen_to_world(event.pos)
                        world_start = self._screen_to_world(self.drag_team_start_mouse)
                        dx = world_pos[0] - world_start[0]
                        dy = world_pos[1] - world_start[1]
                        for idx in self.dragging_team_indices:
                            sx, sy = self.drag_team_start_positions[idx]
                            self.icons[idx]["pos"] = [sx + dx, sy + dy]
                    elif self.dragging is not None:
                        pos = self._screen_to_world(event.pos)
                        ic = self.icons[self.dragging]
                        ic["pos"] = [pos[0]+self.drag_offset[0],
                                     pos[1]+self.drag_offset[1]]

            self.draw()
            self.clock.tick(60)


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    board = TacticsBoard()
    board.run()
