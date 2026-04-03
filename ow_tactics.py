"""
Overwatch Tactics Board
=======================
Controles:
  - Arrastrar íconos   : Click izquierdo sobre un ícono y mover
  - Dibujar flecha     : Click derecho, arrastrar y soltar
  - Agregar nota       : Doble click en área vacía → escribir → Enter
  - Deshacer           : Ctrl+Z
  - Guardar imagen     : Ctrl+S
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

# ── Configuración ──────────────────────────────────────────────────────────────
SCREEN_W, SCREEN_H = 1280, 800
MAP_AREA   = pygame.Rect(0, 0, 1024, 800)
PANEL_AREA = pygame.Rect(1024, 0, 256, 800)
ICON_SIZE  = 52
ARROW_COLOR_T1 = (66, 200, 245)   # azul OW – equipo 1
ARROW_COLOR_T2 = (255, 80,  80)   # rojo      – equipo 2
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


# ── Helpers de imagen ──────────────────────────────────────────────────────────
def load_image(path, size):
    try:
        img = pygame.image.load(path).convert_alpha()
        return pygame.transform.smoothscale(img, size)
    except Exception:
        return None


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
    head_len = 16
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

        # ── Mapa ──
        self.map_surf = load_image("maps/map.png", (MAP_AREA.w, MAP_AREA.h))
        if self.map_surf is None:
            self.map_surf = self._make_default_map()

        # ── Íconos de héroes ──
        self.icons = []   # lista de dicts con pos, surf, team, name
        for i, hero in enumerate(HEROES):
            img = load_image(f"heroes/{hero['name'].lower()}.png", (ICON_SIZE, ICON_SIZE))
            if img is None:
                img = make_placeholder(hero["color"], (ICON_SIZE, ICON_SIZE),
                                       hero["name"], self.font_small)
            team = 1 if i < 5 else 2
            # posición inicial en el panel
            panel_x = PANEL_AREA.x + 30 + (i % 2) * 110
            panel_y = 60 + (i // 2) * 70
            self.icons.append({
                "name": hero["name"],
                "role": hero["role"],
                "color": hero["color"],
                "surf": img,
                "pos": [panel_x, panel_y],
                "team": team,
                "on_map": False,
            })

        # ── Estado ──
        self.dragging     = None   # índice del ícono arrastrado
        self.drag_offset  = (0, 0)
        self.arrows       = []     # [(start, end, team)]
        self.drawing_arrow= False
        self.arrow_start  = None
        self.arrow_team   = 1
        self.notes        = []     # [(x, y, texto)]
        self.typing_note  = False
        self.note_pos     = None
        self.note_text    = ""
        self.history      = []     # para undo
        self.active_team  = 1      # equipo activo para flechas
        self.show_help    = True

    # ── Mapa por defecto ──────────────────────────────────────────────────────
    def _make_default_map(self):
        surf = pygame.Surface((MAP_AREA.w, MAP_AREA.h))
        surf.fill((28, 35, 28))
        # cuadrícula sutil
        for x in range(0, MAP_AREA.w, 64):
            pygame.draw.line(surf, (40,50,40), (x,0), (x, MAP_AREA.h))
        for y in range(0, MAP_AREA.h, 64):
            pygame.draw.line(surf, (40,50,40), (0,y), (MAP_AREA.w, y))
        # zonas simuladas
        zones = [
            ((200,150,300,200), (50,70,50), "SPAWN A"),
            ((600,300,160,160), (70,55,30), "OBJETIVO"),
            ((700,550,280,180), (50,70,50), "SPAWN B"),
        ]
        for rect_data, color, label in zones:
            r = pygame.Rect(*rect_data)
            pygame.draw.rect(surf, color, r, border_radius=8)
            pygame.draw.rect(surf, (80,120,80), r, 2, border_radius=8)
            txt = self.font_small.render(label, True, (180,220,180))
            surf.blit(txt, txt.get_rect(center=r.center))
        # título del mapa
        txt = self.font_big.render("HANAMURA – PUNTO A", True, (120,160,120))
        surf.blit(txt, (MAP_AREA.w//2 - txt.get_width()//2, 10))
        return surf

    # ── Guardar estado para undo ───────────────────────────────────────────────
    def _push_history(self):
        state = {
            "icons":  [(ic["pos"][0], ic["pos"][1], ic["on_map"]) for ic in self.icons],
            "arrows": list(self.arrows),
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

    # ── Dibujo ────────────────────────────────────────────────────────────────
    def draw(self):
        # mapa
        self.screen.blit(self.map_surf, MAP_AREA.topleft)

        # flechas guardadas
        for s, e, team in self.arrows:
            color = ARROW_COLOR_T1 if team == 1 else ARROW_COLOR_T2
            draw_arrow(self.screen, s, e, color)

        # flecha en construcción
        if self.drawing_arrow and self.arrow_start:
            mx, my = pygame.mouse.get_pos()
            color = ARROW_COLOR_T1 if self.active_team == 1 else ARROW_COLOR_T2
            draw_arrow(self.screen, self.arrow_start, (mx, my), color, 2)

        # notas
        for nx, ny, txt in self.notes:
            bg = pygame.Surface((len(txt)*8+10, 22), pygame.SRCALPHA)
            bg.fill((0,0,0,160))
            self.screen.blit(bg, (nx, ny-11))
            t = self.font_note.render(txt, True, (255,240,100))
            self.screen.blit(t, (nx+5, ny-9))

        # nota en edición
        if self.typing_note and self.note_pos:
            display = self.note_text + "|"
            bg = pygame.Surface((max(120, len(display)*8+10), 24), pygame.SRCALPHA)
            bg.fill((0,0,0,200))
            self.screen.blit(bg, (self.note_pos[0], self.note_pos[1]-12))
            t = self.font_note.render(display, True, (255,240,100))
            self.screen.blit(t, (self.note_pos[0]+4, self.note_pos[1]-10))

        # íconos
        for ic in self.icons:
            x, y = ic["pos"]
            half = ICON_SIZE // 2
            # sombra
            shadow = pygame.Surface((ICON_SIZE+8, ICON_SIZE+8), pygame.SRCALPHA)
            pygame.draw.circle(shadow, (0,0,0,100), (ICON_SIZE//2+4, ICON_SIZE//2+6), half+2)
            self.screen.blit(shadow, (x-half-4, y-half-2))
            # ícono
            self.screen.blit(ic["surf"], (x-half, y-half))
            # anillo de equipo
            ring_color = ARROW_COLOR_T1 if ic["team"] == 1 else ARROW_COLOR_T2
            pygame.draw.circle(self.screen, ring_color, (x,y), half+2, 3)
            # nombre
            name_surf = self.font_small.render(ic["name"], True, (255,255,255))
            nx2 = x - name_surf.get_width()//2
            ny2 = y + half + 3
            bg2 = pygame.Surface((name_surf.get_width()+4, name_surf.get_height()+2), pygame.SRCALPHA)
            bg2.fill((0,0,0,140))
            self.screen.blit(bg2, (nx2-2, ny2))
            self.screen.blit(name_surf, (nx2, ny2+1))

        # panel lateral
        self._draw_panel()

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
        t3 = self.font_small.render("Arrastrá los héroes al mapa:", True, (120,140,160))
        panel.blit(t3, (10, 100))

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
            "  Drag der  → dibujar flecha",
            "  Dbl-click → añadir nota",
            "  Ctrl+Z    → deshacer",
            "  Ctrl+S    → guardar PNG",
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
                        elif event.key == pygame.K_h:
                            self.show_help = not self.show_help

                # ── Mouse down ──
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    pos = event.pos
                    now = pygame.time.get_ticks()

                    if event.button == 1:
                        # Botones de equipo en panel
                        for ti, rect in enumerate(getattr(self, "_team_btn_rects", [])):
                            if rect.collidepoint(pos):
                                self.active_team = ti + 1
                                break
                        else:
                            # Doble click → nota
                            if (now - last_click_time < DBL_CLICK_MS and
                                    math.hypot(pos[0]-last_click_pos[0], pos[1]-last_click_pos[1]) < 20
                                    and MAP_AREA.collidepoint(pos)
                                    and self._icon_at(pos) is None):
                                self.typing_note = True
                                self.note_pos    = pos
                                self.note_text   = ""
                            else:
                                idx = self._icon_at(pos)
                                if idx is not None and not self.typing_note:
                                    self._push_history()
                                    self.dragging    = idx
                                    ic = self.icons[idx]
                                    self.drag_offset = (ic["pos"][0]-pos[0], ic["pos"][1]-pos[1])
                        last_click_time = now
                        last_click_pos  = pos

                    elif event.button == 3:
                        # Click der → borrar flecha o iniciar dibujo
                        if MAP_AREA.collidepoint(pos):
                            ai = self._arrow_at(pos)
                            if ai is not None:
                                self._push_history()
                                self.arrows.pop(ai)
                            else:
                                self.drawing_arrow = True
                                self.arrow_start   = pos

                # ── Mouse up ──
                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1 and self.dragging is not None:
                        ic = self.icons[self.dragging]
                        ic["on_map"] = MAP_AREA.collidepoint(ic["pos"])
                        self.dragging = None

                    elif event.button == 3 and self.drawing_arrow:
                        end = event.pos
                        if MAP_AREA.collidepoint(end) and self.arrow_start:
                            if math.hypot(end[0]-self.arrow_start[0],
                                          end[1]-self.arrow_start[1]) > 20:
                                self._push_history()
                                self.arrows.append((self.arrow_start, end, self.active_team))
                        self.drawing_arrow = False
                        self.arrow_start   = None

                # ── Mouse move ──
                elif event.type == pygame.MOUSEMOTION:
                    if self.dragging is not None:
                        pos = event.pos
                        ic = self.icons[self.dragging]
                        ic["pos"] = [pos[0]+self.drag_offset[0],
                                     pos[1]+self.drag_offset[1]]

            self.draw()
            self.clock.tick(60)


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    board = TacticsBoard()
    board.run()
