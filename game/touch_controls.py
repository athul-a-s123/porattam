"""Mini Militia style responsive multi-touch dual virtual joysticks & thumb controls."""

import math
from typing import Dict, List, Optional, Tuple

import pygame

from game.player import Player, PlayerInput
from settings import (
    COLOR_ACCENT,
    COLOR_DANGER,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    COLOR_WARNING,
    MELEE_COOLDOWN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)

MOUSE_SYNTH_FINGER = -999
TOP_WEAPON_CARD_RECT = pygame.Rect(SCREEN_WIDTH - 272, 12, 258, 84)


class VirtualStick:
    """Floating/anchored analog thumbstick supporting multi-touch and mouse drag fallback."""

    def __init__(self, center: Tuple[int, int], radius: int = 82, knob_radius: int = 31) -> None:
        self.home = center
        self.radius = radius
        self.knob_radius = knob_radius
        self.finger_id: Optional[int] = None
        self.dx = 0.0   # normalized [-1, +1]
        self.dy = 0.0   # normalized [-1, +1]
        self.norm = 0.0

    @property
    def active(self) -> bool:
        return self.finger_id is not None

    def try_capture(self, fid: int, px: float, py: float, max_dist: float) -> bool:
        if self.finger_id is not None:
            return False
        if math.hypot(px - self.home[0], py - self.home[1]) <= max_dist:
            self.finger_id = fid
            self.update_pos(fid, px, py)
            return True
        return False

    def update_pos(self, fid: int, px: float, py: float) -> bool:
        if self.finger_id != fid:
            return False
        vx = px - self.home[0]
        vy = py - self.home[1]
        dist = math.hypot(vx, vy)
        max_r = float(self.radius)
        if dist > max_r and dist > 0.0:
            vx = vx / dist * max_r
            vy = vy / dist * max_r
            dist = max_r
        self.dx = vx / max_r
        self.dy = vy / max_r
        self.norm = min(1.0, dist / max_r)
        return True

    def release(self, fid: int) -> bool:
        if self.finger_id != fid:
            return False
        self.finger_id = None
        self.dx = 0.0
        self.dy = 0.0
        self.norm = 0.0
        return True


class MobileTouchController:
    """Full Mini Militia dual-stick mobile overlay (Move/Fly + Aim/Shoot + Thumb Actions)."""

    def __init__(self) -> None:
        self.move_stick = VirtualStick((146, SCREEN_HEIGHT - 134), radius=82, knob_radius=30)
        self.aim_stick = VirtualStick((SCREEN_WIDTH - 146, SCREEN_HEIGHT - 134), radius=82, knob_radius=30)
        self.last_aim_angle = 0.0

        # Thumb-arc action pads arranged around the Right Aim/Shoot stick
        self.action_buttons: Dict[str, Tuple[Tuple[int, int], int]] = {
            "reload": ((SCREEN_WIDTH - 270, SCREEN_HEIGHT - 84), 26),
            "melee": ((SCREEN_WIDTH - 270, SCREEN_HEIGHT - 154), 28),
            "grenade": ((SCREEN_WIDTH - 224, SCREEN_HEIGHT - 220), 28),
            "scope": ((SCREEN_WIDTH - 148, SCREEN_HEIGHT - 248), 28),
        }

        self._held_actions: Dict[str, Optional[int]] = {k: None for k in self.action_buttons}
        self._pulse_melee = False
        self._pulse_grenade = False
        self._pulse_reload = False
        self._pulse_scope_toggle = False
        self._pulse_swap = False

    def reset(self) -> None:
        self.move_stick.release(self.move_stick.finger_id or -1)
        self.aim_stick.release(self.aim_stick.finger_id or -1)
        self._held_actions = {k: None for k in self.action_buttons}

    def _pointer_down(self, fid: int, px: float, py: float) -> None:
        # 1. Check weapon card tap for quick gun swap
        if TOP_WEAPON_CARD_RECT.collidepoint(int(px), int(py)):
            self._pulse_swap = True
            return

        # 2. Check circular thumb action pads
        for name, (center, rad) in self.action_buttons.items():
            if math.hypot(px - center[0], py - center[1]) <= rad + 8:
                self._held_actions[name] = fid
                if name == "melee":
                    self._pulse_melee = True
                elif name == "grenade":
                    self._pulse_grenade = True
                elif name == "reload":
                    self._pulse_reload = True
                elif name == "scope":
                    self._pulse_scope_toggle = True
                return

        # 3. Left half -> Move & Jetpack Stick; Right half -> Aim & Shoot Stick
        if px < SCREEN_WIDTH * 0.45:
            self.move_stick.try_capture(fid, px, py, max_dist=220.0)
        else:
            self.aim_stick.try_capture(fid, px, py, max_dist=220.0)

    def _pointer_move(self, fid: int, px: float, py: float) -> None:
        self.move_stick.update_pos(fid, px, py)
        self.aim_stick.update_pos(fid, px, py)

    def _pointer_up(self, fid: int) -> None:
        self.move_stick.release(fid)
        self.aim_stick.release(fid)
        for name, owner in list(self._held_actions.items()):
            if owner == fid:
                self._held_actions[name] = None

    def process_events(self, events: List[pygame.event.Event]) -> bool:
        """Process touch & mouse-fallback events; return True if scope toggle was tapped."""
        self._pulse_melee = False
        self._pulse_grenade = False
        self._pulse_reload = False
        self._pulse_scope_toggle = False
        self._pulse_swap = False

        for ev in events:
            if ev.type == pygame.FINGERDOWN:
                self._pointer_down(int(ev.finger_id), ev.x * SCREEN_WIDTH, ev.y * SCREEN_HEIGHT)
            elif ev.type == pygame.FINGERMOTION:
                self._pointer_move(int(ev.finger_id), ev.x * SCREEN_WIDTH, ev.y * SCREEN_HEIGHT)
            elif ev.type == pygame.FINGERUP:
                self._pointer_up(int(ev.finger_id))
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and not getattr(ev, "touch", False):
                self._pointer_down(MOUSE_SYNTH_FINGER, float(ev.pos[0]), float(ev.pos[1]))
            elif ev.type == pygame.MOUSEMOTION and not getattr(ev, "touch", False):
                if pygame.mouse.get_pressed()[0]:
                    self._pointer_move(MOUSE_SYNTH_FINGER, float(ev.pos[0]), float(ev.pos[1]))
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and not getattr(ev, "touch", False):
                self._pointer_up(MOUSE_SYNTH_FINGER)

        return self._pulse_scope_toggle

    def build_input(self, player: Optional[Player], no_gravity: bool = False) -> PlayerInput:
        """Convert active virtual stick positions & taps into PlayerInput."""
        move_dir = 0.0
        if abs(self.move_stick.dx) > 0.16:
            move_dir = max(-1.0, min(1.0, self.move_stick.dx * 1.15))

        jet_up = self.move_stick.active and self.move_stick.dy < -0.26
        descend_down = self.move_stick.active and self.move_stick.dy > 0.36

        if self.aim_stick.active and self.aim_stick.norm > 0.14:
            self.last_aim_angle = math.atan2(self.aim_stick.dy, self.aim_stick.dx)
        aim_angle = self.last_aim_angle

        shoot = self.aim_stick.active and self.aim_stick.norm >= 0.54
        switch_slot: Optional[int] = None
        if self._pulse_swap and player is not None:
            switch_slot = 1 - player.active_slot

        return PlayerInput(
            move_dir=move_dir,
            jump=jet_up,
            jetpack=jet_up,
            descend=descend_down,
            aim_angle=aim_angle,
            shoot=shoot,
            reload=bool(self._pulse_reload or self._held_actions["reload"] is not None),
            throw_grenade=bool(self._pulse_grenade or self._held_actions["grenade"] is not None),
            melee=bool(self._pulse_melee or self._held_actions["melee"] is not None),
            switch_weapon=switch_slot,
        )

    def draw(
        self,
        surface: pygame.Surface,
        local_player: Optional[Player],
        fonts: Dict[str, pygame.font.Font],
        scope_active: bool = False,
    ) -> None:
        """Render authentic translucent Mini Militia dual sticks & thumb action buttons."""
        small = fonts["small"]

        # 1. Left Move + Jetpack Stick
        lc = self.move_stick.home
        lr = self.move_stick.radius
        base_l = pygame.Surface((lr * 2 + 8, lr * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(base_l, (14, 20, 32, 145), (lr + 4, lr + 4), lr)
        pygame.draw.circle(base_l, (*COLOR_PRIMARY, 180 if self.move_stick.active else 110), (lr + 4, lr + 4), lr, width=2)
        pygame.draw.circle(base_l, (255, 255, 255, 45), (lr + 4, lr + 4), lr // 2, width=1)
        surface.blit(base_l, (lc[0] - lr - 4, lc[1] - lr - 4))

        # Directional hints inside Left Stick
        jet_col = COLOR_ACCENT if (self.move_stick.active and self.move_stick.dy < -0.26) else COLOR_TEXT_DIM
        surface.blit(small.render("FLY", True, jet_col), small.render("FLY", True, jet_col).get_rect(center=(lc[0], lc[1] - lr + 18)))
        surface.blit(small.render("◄", True, COLOR_TEXT_DIM), small.render("◄", True, COLOR_TEXT_DIM).get_rect(center=(lc[0] - lr + 16, lc[1])))
        surface.blit(small.render("►", True, COLOR_TEXT_DIM), small.render("►", True, COLOR_TEXT_DIM).get_rect(center=(lc[0] + lr - 16, lc[1])))

        lkx = int(lc[0] + self.move_stick.dx * (lr - 18))
        lky = int(lc[1] + self.move_stick.dy * (lr - 18))
        pygame.draw.circle(surface, (10, 14, 22), (lkx, lky + 2), self.move_stick.knob_radius)
        pygame.draw.circle(surface, (46, 128, 214) if self.move_stick.active else (52, 66, 92), (lkx, lky), self.move_stick.knob_radius)
        pygame.draw.circle(surface, COLOR_ACCENT if jet_col == COLOR_ACCENT else COLOR_TEXT, (lkx, lky), self.move_stick.knob_radius, width=2)

        # 2. Right Aim + Shoot Stick (dual zone: inner Aim ring, outer Fire ring)
        rc = self.aim_stick.home
        rr = self.aim_stick.radius
        firing = self.aim_stick.active and self.aim_stick.norm >= 0.54
        aiming = self.aim_stick.active and self.aim_stick.norm >= 0.14
        base_r = pygame.Surface((rr * 2 + 8, rr * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(base_r, (14, 20, 32, 145), (rr + 4, rr + 4), rr)
        pygame.draw.circle(base_r, (*COLOR_DANGER, 220 if firing else 125), (rr + 4, rr + 4), rr, width=3 if firing else 2)
        pygame.draw.circle(base_r, (*COLOR_ACCENT, 140 if aiming else 75), (rr + 4, rr + 4), int(rr * 0.54), width=2)
        surface.blit(base_r, (rc[0] - rr - 4, rc[1] - rr - 4))

        r_tag = "FIRE" if firing else ("AIM" if aiming else "AIM/FIRE")
        r_col = COLOR_DANGER if firing else (COLOR_ACCENT if aiming else COLOR_TEXT_DIM)
        rlbl = small.render(r_tag, True, r_col)
        surface.blit(rlbl, rlbl.get_rect(center=(rc[0], rc[1] - rr + 16)))

        rkx = int(rc[0] + self.aim_stick.dx * (rr - 18))
        rky = int(rc[1] + self.aim_stick.dy * (rr - 18))
        pygame.draw.circle(surface, (10, 14, 22), (rkx, rky + 2), self.aim_stick.knob_radius)
        knob_fill = (218, 56, 56) if firing else ((214, 152, 34) if aiming else (58, 68, 90))
        pygame.draw.circle(surface, knob_fill, (rkx, rky), self.aim_stick.knob_radius)
        pygame.draw.circle(surface, COLOR_TEXT, (rkx, rky), self.aim_stick.knob_radius, width=2)
        # Crosshair pip inside right knob
        pygame.draw.circle(surface, COLOR_TEXT, (rkx, rky), 7, width=1)
        pygame.draw.circle(surface, COLOR_ACCENT, (rkx, rky), 2)

        # 3. Thumb-Arc Action Buttons (Reload, Melee, Grenade, Scope)
        for name, (center, rad) in self.action_buttons.items():
            held = self._held_actions[name] is not None
            pygame.draw.circle(surface, (10, 14, 22), (center[0], center[1] + 2), rad)
            fill = (40, 56, 78) if held else (20, 27, 40)
            border = COLOR_ACCENT if held else (92, 114, 148)

            if name == "melee":
                ready = local_player is None or local_player.melee_cooldown <= 0.0
                border = COLOR_ACCENT if held else ((238, 86, 74) if ready else (74, 86, 108))
                pygame.draw.circle(surface, fill, center, rad)
                pygame.draw.circle(surface, border, center, rad, width=2)
                pygame.draw.polygon(
                    surface,
                    (226, 236, 248) if ready else (120, 130, 145),
                    [(center[0] - 6, center[1] + 2), (center[0] + 7, center[1] - 13), (center[0] + 10, center[1] - 8), (center[0] - 2, center[1] + 5)],
                )
                if local_player is not None and not ready:
                    cd = min(1.0, local_player.melee_cooldown / MELEE_COOLDOWN)
                    pygame.draw.arc(surface, (160, 180, 210), (center[0] - 22, center[1] - 22, 44, 44), math.pi / 2, math.pi / 2 + math.tau * (1.0 - cd), 2)
                lbl = small.render("MELEE", True, COLOR_TEXT if ready else COLOR_TEXT_DIM)
                surface.blit(lbl, lbl.get_rect(center=(center[0], center[1] + 14)))

            elif name == "grenade":
                cnt = local_player.grenades if local_player is not None else 0
                border = COLOR_ACCENT if held else ((92, 198, 112) if cnt > 0 else (74, 86, 108))
                pygame.draw.circle(surface, fill, center, rad)
                pygame.draw.circle(surface, border, center, rad, width=2)
                pygame.draw.circle(surface, (94, 152, 74) if cnt > 0 else (76, 84, 94), (center[0], center[1] - 5), 8)
                pygame.draw.rect(surface, (150, 160, 174), (center[0] - 3, center[1] - 15, 6, 4))
                c_txt = small.render(f"{cnt}", True, COLOR_ACCENT if cnt > 0 else COLOR_DANGER)
                pygame.draw.circle(surface, (14, 18, 26), (center[0] + 18, center[1] - 18), 9)
                surface.blit(c_txt, c_txt.get_rect(center=(center[0] + 18, center[1] - 18)))
                lbl = small.render("NADE", True, COLOR_TEXT if cnt > 0 else COLOR_TEXT_DIM)
                surface.blit(lbl, lbl.get_rect(center=(center[0], center[1] + 14)))

            elif name == "scope":
                zoom_lbl = str(local_player.current_weapon.spec.get("scope_label", "1.5x")) if local_player else "2.0x"
                accent = local_player.current_weapon.spec["color"] if local_player else COLOR_PRIMARY
                border = accent if scope_active else border
                pygame.draw.circle(surface, (28, 54, 72) if scope_active else fill, center, rad)
                pygame.draw.circle(surface, border, center, rad, width=3 if scope_active else 2)
                pygame.draw.circle(surface, accent if scope_active else (188, 214, 240), (center[0], center[1] - 3), 8, width=2)
                pygame.draw.line(surface, accent if scope_active else (188, 214, 240), (center[0] - 10, center[1] - 3), (center[0] + 10, center[1] - 3), 1)
                pygame.draw.line(surface, accent if scope_active else (188, 214, 240), (center[0], center[1] - 13), (center[0], center[1] + 7), 1)
                z_txt = small.render(zoom_lbl, True, COLOR_ACCENT if scope_active else accent)
                surface.blit(z_txt, z_txt.get_rect(center=(center[0], center[1] + 16)))

            else:  # reload
                reloading = local_player is not None and local_player.current_weapon.reloading
                border = COLOR_WARNING if reloading else border
                pygame.draw.circle(surface, fill, center, rad)
                pygame.draw.circle(surface, border, center, rad, width=2)
                pygame.draw.arc(surface, COLOR_WARNING if reloading else COLOR_SUCCESS, (center[0] - 8, center[1] - 15, 16, 16), 0.4, 5.4, 3)
                lbl = small.render("RLD", True, COLOR_TEXT)
                surface.blit(lbl, lbl.get_rect(center=(center[0], center[1] + 12)))
