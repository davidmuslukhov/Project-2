"""Panda3D tabletop presentation of the Drink Roulette showdown."""

from __future__ import annotations

import math
import os
import random
import struct
import sys
import wave
from typing import Callable, Optional

from direct.gui.DirectGui import (
    DirectButton,
    DirectFrame,
    DirectLabel,
    DirectWaitBar,
)
from direct.filter.CommonFilters import CommonFilters
from direct.gui.OnscreenText import OnscreenText
from direct.interval.IntervalGlobal import (
    Func,
    LerpColorScaleInterval,
    LerpFunc,
    LerpHprInterval,
    LerpPosInterval,
    LerpScaleInterval,
    Parallel,
    Sequence,
    Wait,
)
from direct.showbase.ShowBase import ShowBase
from direct.task import Task
from panda3d.core import (
    AmbientLight,
    AntialiasAttrib,
    BitMask32,
    CollisionHandlerQueue,
    CollisionNode,
    CollisionRay,
    CollisionSphere,
    CollisionTraverser,
    DirectionalLight,
    Filename,
    Fog,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    CardMaker,
    Material,
    NodePath,
    PNMImage,
    Point2,
    PointLight,
    Shader,
    Spotlight,
    TextNode,
    Texture,
    TransparencyAttrib,
    Vec3,
    Vec4,
    WindowProperties,
    loadPrcFileData,
)

import reflux_dialogue as dialogue
import reflux_progress as progress
from reflux_geom import (
    apply_material,
    apply_texture,
    make_box,
    make_box_uv,
    make_brass_texture,
    make_cloth_texture,
    make_cylinder,
    make_cylinder_uv,
    make_disk,
    make_floor_texture,
    make_glass_shader,
    make_leather_texture,
    make_painting_texture,
    make_plaster_texture,
    make_polished_wood_texture,
    make_quad,
    make_sphere,
    make_tile_texture,
    make_tube,
    make_wood_texture,
)
from reflux_rules import (
    CARD_HOLD,
    CHANGE_COSTS,
    CUPS_PER_DEAL,
    FEMME_LIMITS,
    HAND_LIMIT,
    HOUSE_RULES,
    OVERKILL,
    RESULT_HOLD,
    STARTING_LIMIT,
    STARTING_LIVES,
    TRICK_TAX,
    Card,
    Contestant,
    Cup,
    Deck,
    clamp_potency,
    make_card,
    weighted_card,
)
from reflux_view import (
    COUNTER_Z,
    CUP_SPACING,
    CUP_Y,
    CupView,
    cup_slot_pos,
    liquid_color,
    liquid_fill,
)


CAM_POS = Vec3(0.0, -2.42, 2.02)
CAM_HPR = Vec3(0.0, -7.5, 0.0)
CAM_FOV = 50.0
EXPLORE_FOV = 62.0
FEMME_SPRITE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "femme")
FEMME_SPRITE_COUNT = 62

# Pose pools. Every imported sprite belongs to at least one game reaction.
FEMME_IDLE = (1, 30, 31, 32, 33, 46, 47, 55, 56, 57)
FEMME_BLINK = (8, 36, 37, 38, 39)
FEMME_SMUG = (14, 15, 17, 34, 35, 43, 44, 45)
FEMME_STRAINED = (10, 16, 22, 48, 49, 50, 51)
FEMME_LAUGH = (3, 4, 9, 17, 62)
FEMME_SHOCK = (6, 23, 24, 40, 41, 42, 58, 59, 60)
FEMME_DRINK = (2, 7, 12)
FEMME_HAPPY_DRINK = (8, 10, 12, 37)
FEMME_DOWN = (5, 21, 25, 52, 53, 54, 61)
FEMME_GLITCH = (13, 20, 26, 27, 28, 29)
FEMME_OFFER = (2, 7, 11)
FEMME_POS = Vec3(0.0, 3.55, 0.92)
FEMME_CARD_HEIGHT = 2.70
FEMME_FADE_IDLE = 0.32
FEMME_FADE_REACT = 0.20
FEMME_FADE_BLINK = 0.08
FEMME_FADE_GLITCH = 0.05
FEMME_DRINK_RAISE = 7
FEMME_DRINK_SIP = 12
# scale, x, z. Fragment poses sit low on the canvas, so they are lifted clear of the cups.
FEMME_SPRITE_FRAME = {
    5: (1.0, 0.0, -0.40),
    9: (1.0, 0.0, -0.08),
    13: (0.94, 0.04, -0.02),
    17: (1.0, 0.0, -0.05),
    18: (1.35, 0.15, 0.42),
    19: (1.22, 1.05, 0.72),
    21: (1.08, 0.12, 0.48),
    22: (1.0, 0.0, -0.12),
    26: (1.0, 0.0, -0.52),
    27: (1.40, 0.08, -0.40),
    28: (1.0, 0.0, -0.54),
    29: (1.0, 0.0, -0.50),
}
FEMME_SPRITE_TINT = {
    26: (3.4, 6.2, 3.2, 1.0),
    27: (3.6, 6.4, 3.4, 1.0),
    28: (3.4, 6.2, 3.2, 1.0),
    29: (3.8, 7.0, 3.6, 1.0),
}

HOW_TO_PLAY = (
    "Femme pours three glasses and lets you read the combination.\n"
    "Lock In, and the glasses go dark. Drink one.\n"
    "Femme drinks one of the others. The last glass stays.\n"
    "Reach your Limit and the showdown is lost.\n"
    "Cards wake as intoxication rises toward that Limit.\n"
    "The first Change is free. Later Changes cost coins.\n"
    "Her house rules stay until the showdown ends.\n"
    "Win, and the bar opens. Souls wait in the glass and the mirror.\n"
    "Three showdowns, then the next door."
)

HOTSPOT_INSPECT = {
    "shelf": "Hellmouth and Hellquila wait on the shelf. A sin sometimes drinks with them.",
    "bottle": "Virtue souls hide in the bottles behind Femme.",
    "armor": "The armor is empty. A soul may be sitting in the dark of it.",
    "counter": "Coins and a soul sometimes rest at the near end of the bar.",
    "note": "Win three showdowns. Then look in the mirror.",
    "door": "The restroom stays shut until your Limit breaks.",
    "gramophone": "The horn is quiet. A Lost Soul sometimes hides in the record.",
    "left_painting": "The large painting hangs on the left wall.",
}


class RefluxApp(ShowBase):
    """Panda3D tabletop presentation of the Drink Roulette showdown."""

    def __init__(self) -> None:
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(0.035, 0.02, 0.04, 1.0)
        self.render.setAntialias(AntialiasAttrib.MAuto)
        self.render.setShaderAuto()
        self.show_fps = False
        self.sounds: dict[str, object] = {}
        self.quit_open = False
        self.glass_shader = make_glass_shader()
        self.wood_tex = make_wood_texture("wood", (0.38, 0.20, 0.10), 0.4)
        self.bar_top_tex = make_polished_wood_texture("bar-top", (0.32, 0.16, 0.08), 0.8)
        self.dark_wood_tex = make_wood_texture("dark-wood", (0.18, 0.09, 0.05), 1.7)
        self.wall_tex = make_plaster_texture("wall", (0.18, 0.08, 0.10))
        self.floor_tex = make_floor_texture("floor", (0.16, 0.09, 0.06), 2.4)
        self.cloth_tex = make_cloth_texture("cloth", (0.46, 0.10, 0.18))
        self.leather_tex = make_leather_texture("leather", (0.28, 0.08, 0.08))
        self.brass_tex = make_brass_texture("brass")
        self.tile_tex = make_tile_texture("tile", (0.62, 0.66, 0.70))
        self.paint_left = make_painting_texture("paint-left", "landscape")
        self.paint_right = make_painting_texture("paint-right", "portrait")
        self.paint_small = make_painting_texture("paint-small", "still")

        self._raise_window()

        self.meta = progress.load_meta()
        self.run_state = progress.RunState()
        self.deck = Deck()
        self.player = Contestant("You", 0, STARTING_LIMIT, STARTING_LIVES, self.meta.coins, [])
        self.femme = Contestant("Femme Soule", 0, FEMME_LIMITS[0], 1, 0, [])
        self.round_number = 1
        self.queue: list[Cup] = []
        self.cup_views: list[CupView] = []
        self.busy = False
        self.phase = "intro"
        self.pending_card: Optional[Card] = None
        self.pending_cards: list[Card] = []
        self.queued_card: Optional[str] = None
        self.house_rules: list[str] = []
        self.femme_drinks = 0
        self.next_rule_at = 3
        self.changes_this_turn = 0
        self.paid_changes_this_turn = 0
        self.free_changes = 0
        self.last_player_gain = 0
        self.last_femme_gain = 0
        self.heaven_face = "Water"
        self.heaven_glass = None
        self.heaven_level = 1
        self.achievement_notice: Optional[OnscreenText] = None
        self.limit_extra = 0
        self.card_discount = 0
        self.coin_bonus = 1
        self.allowed_card: Optional[str] = None
        self.astaquila_abv: Optional[int] = None
        self.kiss_armed = False
        self.kiss_used = False
        self.kiss_level = 1
        self.kiss_played_turn = False
        self.half_fist = False
        self.doping_level = 0
        self.liver_bonus = 0
        self.liver_turns = 0
        self.buzz_bonus = 0
        self.buzz_turns = 0
        self.pending_rules: list[str] = []
        self.played_level = 1
        self.breakthrough_checks = 0
        self.target_card: Optional[tuple[str, int, int]] = None
        self.pending_soul: Optional[progress.SoulOffer] = None
        self._pending_start_bonus = 0
        self._quit_overlay_was_shown = False
        self._vignette_clear = False
        self._labels_hidden = False
        self.explore_room = "bar"
        self.explore_pos = Vec3(0.0, -2.4, 1.62)
        self.explore_h = 0.0
        self.explore_keys: set[str] = set()
        self.soul_offers: list[progress.SoulOffer] = []
        self.soul_nodes: list[NodePath] = []
        self.bunny_node: Optional[NodePath] = None
        self.result_player: list[int] = []
        self.result_femme: list[int] = []
        self.near_hotspot: Optional[str] = None
        self.hotspots: dict[str, Vec3] = {}
        self.pick_first: Optional[int] = None
        self.check_index: Optional[int] = None
        self.after_cards: Optional[Callable[[], None]] = None
        self.pending_rule: Optional[str] = None
        self.cards_closed = False
        self.pending_strong = False
        self.pending_hell = False
        self.current_interval: Optional[Sequence] = None
        self.shake_time = 0.0
        self.shake_mag = 0.0
        self.cam_zoom = 0.0
        self.vignette_alpha = 0.0
        self.particles: list[tuple[NodePath, Vec3, float]] = []
        self.blink_timer = 2.4
        self.blink_closed = 0.0
        self.femme_textures: dict[int, Texture] = {}
        self.femme_sprite_id = 1
        self.femme_from_id = 1
        self.femme_hold_left = 0.0
        self.femme_locked = False
        self.femme_idle_timer = 1.6
        self.femme_fade_t = 1.0
        self.femme_fade_dur = 0.0
        self.femme_bounce = 0.0
        self.femme_seen: set[int] = set()
        self.femme_pool_cursor: dict[tuple[int, ...], int] = {}
        self.femme_glitch_left = 0
        self.femme_follow_pool: tuple[int, ...] = ()
        self.vignette_rgb = (0.55, 0.02, 0.06)

        self.world = self.render.attachNewNode("world")
        self.cup_root = self.world.attachNewNode("cups")
        self.bottle_root = self.world.attachNewNode("bottles")
        self.fx_root = self.world.attachNewNode("fx")

        self._build_lights()
        self._build_bar()
        self._build_femme()
        self._setup_camera()
        self._load_ui_fonts()
        self._build_hud()
        self._bind_keys()
        self._build_audio()
        self._setup_picker()

        self.taskMgr.add(self._idle_task, "idle-sway")
        self._enable_bloom()
        self._apply_bottle_glass()
        self._show_intro()
        self._raise_window()

    def _raise_window(self) -> None:
        """Bring the game window to the front on Windows."""
        if self.win is None or not hasattr(self.win, "requestProperties"):
            return
        props = WindowProperties()
        props.setTitle("Drink Roulette")
        props.setForeground(True)
        self.win.requestProperties(props)
        if sys.platform != "win32" or not hasattr(self.win, "getWindowHandle"):
            return
        try:
            import ctypes

            handle = self.win.getWindowHandle()
            if handle is None:
                return
            hwnd = int(handle.getIntHandle())
            ctypes.windll.user32.ShowWindow(hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass

    def _enable_bloom(self) -> None:
        """Add a restrained bloom so glass and the lamp catch real highlights."""
        self.filters = None
        if self.win is None or not hasattr(self.win, "getGsg"):
            return
        try:
            filters = CommonFilters(self.win, self.cam)
            if filters.setBloom(blend=(0.22, 0.28, 0.24, 0.0), mintrigger=0.56, maxtrigger=1.0, desat=0.38, intensity=0.78, size="medium"):
                self.filters = filters
        except Exception:
            self.filters = None

    # -- Scene --------------------------------------------------------------

    def _build_lights(self) -> None:
        """Install ambient, lamp, shadow spotlight, fill, and crimson rim lights."""
        ambient = AmbientLight("ambient")
        ambient.setColor(Vec4(0.12, 0.08, 0.09, 1.0))
        self.ambient_light = ambient
        self.world.setLight(self.world.attachNewNode(ambient))

        self.lamp_light = PointLight("lamp-light")
        self.lamp_light.setColor(Vec4(1.42, 0.96, 0.58, 1.0))
        self.lamp_light.setAttenuation(Vec3(1.0, 0.048, 0.012))
        self.lamp_light_np = self.world.attachNewNode(self.lamp_light)
        self.lamp_light_np.setPos(0.0, 1.2, 5.05)
        self.world.setLight(self.lamp_light_np)

        spot = Spotlight("bar-spot")
        spot.setColor(Vec4(1.22, 0.92, 0.64, 1.0))
        spot.setShadowCaster(True, 2048, 2048)
        spot.getLens().setFov(64)
        spot.getLens().setNearFar(0.8, 16.0)
        self.spot_np = self.world.attachNewNode(spot)
        self.spot_np.setPos(0.0, 0.45, 5.28)
        self.spot_np.lookAt(0.0, 1.65, 1.12)
        self.world.setLight(self.spot_np)

        rim = DirectionalLight("rim")
        rim.setColor(Vec4(0.34, 0.08, 0.12, 1.0))
        self.rim_light = rim
        rim_np = self.world.attachNewNode(rim)
        rim_np.setHpr(35.0, -25.0, 0.0)
        self.world.setLight(rim_np)

        back = PointLight("femme-back")
        back.setColor(Vec4(0.88, 0.18, 0.26, 1.0))
        back.setAttenuation(Vec3(1.0, 0.12, 0.04))
        self.back_light = back
        back_np = self.world.attachNewNode(back)
        back_np.setPos(0.0, 5.6, 2.8)
        self.world.setLight(back_np)

        fill = PointLight("fill")
        fill.setColor(Vec4(0.16, 0.18, 0.28, 1.0))
        self.fill_light = fill
        fill_np = self.world.attachNewNode(fill)
        fill_np.setPos(-2.4, -1.5, 3.0)
        self.world.setLight(fill_np)

        shelf = PointLight("shelf-light")
        shelf.setColor(Vec4(1.05, 0.68, 0.38, 1.0))
        shelf.setAttenuation(Vec3(1.0, 0.10, 0.03))
        self.shelf_light = shelf
        shelf_np = self.world.attachNewNode(shelf)
        shelf_np.setPos(0.0, 5.15, 3.35)
        self.world.setLight(shelf_np)

        fog = Fog("bar-fog")
        fog.setColor(0.045, 0.024, 0.042)
        fog.setExpDensity(0.018)
        self.bar_fog = fog
        self.world.setFog(fog)

    def _bar_piece(
        self,
        name: str,
        size: tuple[float, float, float],
        pos: tuple[float, float, float],
        texture,
        shininess: float,
        specular: Vec4,
        tiles: tuple[float, float] = (1.0, 1.0),
        hpr: Optional[tuple[float, float, float]] = None,
    ) -> NodePath:
        """Place one textured bar prop and return it."""
        node = make_box_uv(name, size[0], size[1], size[2], Vec4(1, 1, 1, 1), tiles[0], tiles[1])
        node.reparentTo(self.world)
        node.setPos(*pos)
        if hpr is not None:
            node.setHpr(*hpr)
        apply_texture(node, texture)
        apply_material(node, shininess, specular)
        return node

    def _add_bottle(
        self,
        name: str,
        pos: tuple[float, float, float],
        color: Vec4,
        radius: float,
        height: float,
        neck: float,
    ) -> None:
        """Build one glass bottle with liquid, neck, lip, and a paper label."""
        x, y, z = pos
        glass = Vec4(min(1.0, color.x * 1.15 + 0.04), min(1.0, color.y * 1.15 + 0.03), min(1.0, color.z * 1.10 + 0.03), 0.34)
        body = make_cylinder(f"{name}-body", radius, height, glass, segments=20, radius_top=radius * 0.92)
        body.reparentTo(self.world)
        body.setPos(x, y, z)
        body.setTransparency(TransparencyAttrib.MAlpha)
        body.setBin("transparent", 18)
        body.setDepthWrite(False)
        body.setTwoSided(True)
        apply_material(body, 88, Vec4(0.9, 0.93, 0.98, 1))
        if self.glass_shader is not None:
            body.setShaderAuto(False)
            body.setShader(self.glass_shader, 1)
        liquid = make_cylinder(
            f"{name}-liquid",
            radius * 0.78,
            height * 0.68,
            Vec4(color.x, color.y, color.z, 0.92),
            segments=16,
            radius_top=radius * 0.74,
        )
        liquid.reparentTo(self.world)
        liquid.setPos(x, y, z - height * 0.08)
        apply_material(
            liquid,
            36,
            Vec4(0.45, 0.40, 0.32, 1),
            Vec4(color.x * 0.45, color.y * 0.35, color.z * 0.30, 1),
        )
        shoulder = make_cylinder(
            f"{name}-shoulder",
            radius * 0.90,
            height * 0.22,
            glass,
            segments=16,
            radius_top=radius * 0.38,
        )
        shoulder.reparentTo(self.world)
        shoulder.setPos(x, y, z + height * 0.52)
        shoulder.setTransparency(TransparencyAttrib.MAlpha)
        shoulder.setBin("transparent", 18)
        shoulder.setDepthWrite(False)
        if self.glass_shader is not None:
            shoulder.setShaderAuto(False)
            shoulder.setShader(self.glass_shader, 1)
        neck_node = make_cylinder(f"{name}-neck", radius * 0.34, neck, glass, segments=12)
        neck_node.reparentTo(self.world)
        neck_node.setPos(x, y, z + height * 0.62 + neck * 0.45)
        neck_node.setTransparency(TransparencyAttrib.MAlpha)
        neck_node.setBin("transparent", 18)
        neck_node.setDepthWrite(False)
        if self.glass_shader is not None:
            neck_node.setShaderAuto(False)
            neck_node.setShader(self.glass_shader, 1)
        lip = make_cylinder(f"{name}-lip", radius * 0.40, 0.025, glass, segments=12)
        lip.reparentTo(self.world)
        lip.setPos(x, y, z + height * 0.62 + neck * 0.95)
        lip.setTransparency(TransparencyAttrib.MAlpha)
        cork = make_cylinder(f"{name}-cork", radius * 0.30, 0.06, Vec4(0.42, 0.28, 0.14, 1.0), segments=10)
        cork.reparentTo(self.world)
        cork.setPos(x, y, z + height * 0.62 + neck * 1.05)
        apply_material(cork, 8, Vec4(0.18, 0.10, 0.05, 1))
        label = make_quad(f"{name}-label", radius * 1.15, height * 0.34, Vec4(0.86, 0.78, 0.58, 1.0))
        label.reparentTo(self.world)
        label.setPos(x, y - radius * 0.96, z)
        apply_material(label, 6, Vec4(0.12, 0.10, 0.08, 1))

    def _add_stool(self, index: int, x: float) -> None:
        """Build one leather bar stool with a chrome column and brass foot ring."""
        y = -0.55
        seat = make_cylinder_uv(f"stool-seat-{index}", 0.27, 0.07, Vec4(1, 1, 1, 1), segments=22)
        seat.reparentTo(self.world)
        seat.setPos(x, y, 0.80)
        apply_texture(seat, self.leather_tex)
        apply_material(seat, 18, Vec4(0.22, 0.10, 0.10, 1))
        cushion = make_cylinder_uv(f"stool-cushion-{index}", 0.24, 0.035, Vec4(1, 1, 1, 1), segments=20)
        cushion.reparentTo(self.world)
        cushion.setPos(x, y, 0.85)
        apply_texture(cushion, self.cloth_tex)
        apply_material(cushion, 10, Vec4(0.16, 0.06, 0.08, 1))
        column = make_cylinder(f"stool-leg-{index}", 0.038, 0.70, Vec4(0.62, 0.63, 0.66, 1.0), segments=14)
        column.reparentTo(self.world)
        column.setPos(x, y, 0.40)
        apply_material(column, 86, Vec4(0.85, 0.86, 0.90, 1))
        ring = make_cylinder_uv(f"stool-ring-{index}", 0.15, 0.025, Vec4(1, 1, 1, 1), segments=18, radius_top=0.15)
        ring.reparentTo(self.world)
        ring.setPos(x, y, 0.28)
        apply_texture(ring, self.brass_tex)
        apply_material(ring, 72, Vec4(0.85, 0.68, 0.32, 1))
        foot = make_cylinder(f"stool-foot-{index}", 0.17, 0.035, Vec4(0.28, 0.28, 0.30, 1.0), segments=16)
        foot.reparentTo(self.world)
        foot.setPos(x, y, 0.025)
        apply_material(foot, 64, Vec4(0.55, 0.56, 0.60, 1))

    def _add_door(
        self,
        name: str,
        pos: tuple[float, float, float],
        size: tuple[float, float, float],
        knob_offset: tuple[float, float, float],
    ) -> None:
        """Build a paneled wooden door with a brass knob."""
        door = self._bar_piece(
            name,
            size,
            pos,
            self.dark_wood_tex,
            24,
            Vec4(0.20, 0.12, 0.06, 1),
            (1.4, 1.8),
        )
        panel_w = size[0] * 0.62 if size[0] > size[1] else size[1] * 0.55
        panel_d = 0.03
        if size[0] > size[1]:
            upper = make_box_uv(f"{name}-upper", panel_w, panel_d, size[2] * 0.28, Vec4(1, 1, 1, 1), 1.0, 1.0)
            lower = make_box_uv(f"{name}-lower", panel_w, panel_d, size[2] * 0.34, Vec4(1, 1, 1, 1), 1.0, 1.0)
            upper.setPos(pos[0], pos[1] - size[1] * 0.55, pos[2] + size[2] * 0.18)
            lower.setPos(pos[0], pos[1] - size[1] * 0.55, pos[2] - size[2] * 0.18)
        else:
            upper = make_box_uv(f"{name}-upper", panel_d, panel_w, size[2] * 0.28, Vec4(1, 1, 1, 1), 1.0, 1.0)
            lower = make_box_uv(f"{name}-lower", panel_d, panel_w, size[2] * 0.34, Vec4(1, 1, 1, 1), 1.0, 1.0)
            upper.setPos(pos[0] + size[0] * 0.55, pos[1], pos[2] + size[2] * 0.18)
            lower.setPos(pos[0] + size[0] * 0.55, pos[1], pos[2] - size[2] * 0.18)
        for panel in (upper, lower):
            panel.reparentTo(self.world)
            apply_texture(panel, self.wood_tex)
            apply_material(panel, 20, Vec4(0.18, 0.10, 0.05, 1))
        knob = make_sphere(f"{name}-knob", 0.035, Vec4(0.78, 0.60, 0.24, 1.0), slices=10, stacks=8)
        knob.reparentTo(self.world)
        knob.setPos(pos[0] + knob_offset[0], pos[1] + knob_offset[1], pos[2] + knob_offset[2])
        apply_material(knob, 80, Vec4(0.9, 0.72, 0.32, 1))
        del door

    def _add_painting(
        self,
        name: str,
        pos: tuple[float, float, float],
        size: tuple[float, float],
        heading: float,
        texture,
    ) -> None:
        """Hang a framed canvas. Heading matches the old wall-facing quads."""
        frame = make_box_uv(f"{name}-frame", size[0] + 0.14, 0.06, size[1] + 0.14, Vec4(1, 1, 1, 1), 1.0, 1.0)
        frame.reparentTo(self.world)
        frame.setPos(*pos)
        frame.setH(heading)
        apply_texture(frame, self.dark_wood_tex)
        apply_material(frame, 36, Vec4(0.42, 0.28, 0.12, 1))
        canvas = make_box_uv(name, size[0], 0.02, size[1], Vec4(1, 1, 1, 1), 1.0, 1.0)
        canvas.reparentTo(self.world)
        canvas.setH(heading)
        # Face the room: back wall uses heading 0, side walls use +/- 90.
        if abs(heading) < 1.0:
            canvas.setPos(pos[0], pos[1] - 0.04, pos[2])
        elif heading > 0.0:
            canvas.setPos(pos[0] - 0.04, pos[1], pos[2])
        else:
            canvas.setPos(pos[0] + 0.04, pos[1], pos[2])
        apply_texture(canvas, texture)
        apply_material(canvas, 8, Vec4(0.08, 0.06, 0.05, 1))

    def _add_armor(self) -> None:
        """Build an empty suit of armor on a wooden stand."""
        stand = self._bar_piece(
            "armor-stand",
            (0.42, 0.42, 0.08),
            (5.5, 1.6, 0.06),
            self.dark_wood_tex,
            16,
            Vec4(0.14, 0.08, 0.04, 1),
        )
        del stand
        steel = Vec4(0.28, 0.30, 0.34, 1.0)
        spec = Vec4(0.78, 0.80, 0.84, 1)
        parts = (
            ("armor-boot-l", (0.12, 0.22, 0.10), (5.38, 1.58, 0.16)),
            ("armor-boot-r", (0.12, 0.22, 0.10), (5.62, 1.58, 0.16)),
            ("armor-greave-l", (0.11, 0.12, 0.42), (5.38, 1.60, 0.42)),
            ("armor-greave-r", (0.11, 0.12, 0.42), (5.62, 1.60, 0.42)),
            ("armor-torso", (0.46, 0.28, 0.52), (5.50, 1.60, 0.98)),
            ("armor-pauldron-l", (0.16, 0.18, 0.14), (5.24, 1.60, 1.18)),
            ("armor-pauldron-r", (0.16, 0.18, 0.14), (5.76, 1.60, 1.18)),
            ("armor-arm-l", (0.10, 0.10, 0.40), (5.22, 1.58, 0.90)),
            ("armor-arm-r", (0.10, 0.10, 0.40), (5.78, 1.58, 0.90)),
        )
        for name, size, pos in parts:
            piece = make_box(name, size[0], size[1], size[2], steel)
            piece.reparentTo(self.world)
            piece.setPos(*pos)
            apply_material(piece, 78, spec)
        neck = make_cylinder("armor-neck", 0.08, 0.10, steel, segments=12)
        neck.reparentTo(self.world)
        neck.setPos(5.5, 1.60, 1.28)
        apply_material(neck, 70, spec)
        chest = make_box("armor-chest", 0.34, 0.06, 0.28, Vec4(0.36, 0.38, 0.42, 1.0))
        chest.reparentTo(self.world)
        chest.setPos(5.5, 1.44, 1.00)
        apply_material(chest, 88, spec)
        helmet = make_sphere("armor-helm", 0.15, steel, slices=14, stacks=10)
        helmet.reparentTo(self.world)
        helmet.setPos(5.5, 1.60, 1.44)
        helmet.setScale(0.95, 1.05, 1.18)
        apply_material(helmet, 90, spec)
        brim = make_cylinder("armor-brim", 0.17, 0.03, steel, segments=14)
        brim.reparentTo(self.world)
        brim.setPos(5.5, 1.60, 1.34)
        apply_material(brim, 80, spec)
        visor = make_box("armor-visor", 0.16, 0.035, 0.045, Vec4(0.06, 0.06, 0.07, 1.0))
        visor.reparentTo(self.world)
        visor.setPos(5.5, 1.44, 1.43)
        plume = make_box("armor-plume", 0.035, 0.035, 0.18, Vec4(0.46, 0.08, 0.10, 1.0))
        plume.reparentTo(self.world)
        plume.setPos(5.5, 1.60, 1.66)

    def _add_gramophone(self) -> None:
        """Build a wooden gramophone with a platter, record, and brass horn."""
        cabinet = self._bar_piece(
            "gramophone",
            (0.62, 0.46, 0.28),
            (-3.4, 4.55, 1.38),
            self.wood_tex,
            22,
            Vec4(0.22, 0.12, 0.06, 1),
            (1.2, 0.6),
        )
        del cabinet
        platter = make_cylinder("gramophone-platter", 0.20, 0.025, Vec4(0.18, 0.16, 0.14, 1.0), segments=20)
        platter.reparentTo(self.world)
        platter.setPos(-3.4, 4.55, 1.54)
        apply_material(platter, 40, Vec4(0.3, 0.28, 0.24, 1))
        disc = make_cylinder("gramophone-disc", 0.18, 0.012, Vec4(0.05, 0.05, 0.06, 1.0), segments=20)
        disc.reparentTo(self.world)
        disc.setPos(-3.4, 4.55, 1.56)
        apply_material(disc, 70, Vec4(0.4, 0.4, 0.45, 1))
        label = make_cylinder("gramophone-label", 0.05, 0.014, Vec4(0.72, 0.18, 0.16, 1.0), segments=12)
        label.reparentTo(self.world)
        label.setPos(-3.4, 4.55, 1.57)
        arm = make_box("gramophone-arm", 0.04, 0.22, 0.02, Vec4(0.55, 0.55, 0.58, 1.0))
        arm.reparentTo(self.world)
        arm.setPos(-3.22, 4.48, 1.58)
        arm.setH(25)
        horn_base = make_cylinder_uv(
            "gramophone-horn",
            0.05,
            0.28,
            Vec4(1, 1, 1, 1),
            segments=14,
            radius_top=0.09,
        )
        horn_base.reparentTo(self.world)
        horn_base.setPos(-3.4, 4.55, 1.72)
        apply_texture(horn_base, self.brass_tex)
        apply_material(horn_base, 76, Vec4(0.86, 0.68, 0.30, 1))
        horn = make_cylinder_uv(
            "gramophone-bell",
            0.09,
            0.34,
            Vec4(1, 1, 1, 1),
            segments=16,
            radius_top=0.28,
        )
        horn.reparentTo(self.world)
        horn.setPos(-3.4, 4.42, 1.98)
        horn.setP(-28)
        apply_texture(horn, self.brass_tex)
        apply_material(horn, 80, Vec4(0.90, 0.72, 0.32, 1))

    def _apply_bottle_glass(self) -> None:
        """Bind the glass shader after the window exists so shelf bottles stay translucent."""
        if self.glass_shader is None:
            return
        for node in self.world.findAllMatches("**/bottle*"):
            name = node.getName()
            if not name.endswith(("-body", "-shoulder", "-neck", "-lip")):
                continue
            node.setTransparency(TransparencyAttrib.MAlpha)
            node.setDepthWrite(False)
            node.setBin("transparent", 18)
            node.setShaderAuto(False)
            node.setShader(self.glass_shader, 1)

    def _build_bar(self) -> None:
        """Build a dressed bar: walls, ceiling, counter, bottles, mirror, stools."""
        floor = make_box_uv("floor", 16.0, 14.0, 0.12, Vec4(1, 1, 1, 1), 6.0, 5.2)
        floor.reparentTo(self.world)
        floor.setZ(-0.06)
        apply_texture(floor, self.floor_tex)
        apply_material(floor, 28, Vec4(0.22, 0.14, 0.08, 1))

        wall = make_box_uv("wall", 14.0, 0.3, 6.0, Vec4(1, 1, 1, 1), 3.2, 1.8)
        wall.reparentTo(self.world)
        wall.setPos(0.0, 6.4, 2.6)
        apply_texture(wall, self.wall_tex)
        apply_material(wall, 6, Vec4(0.08, 0.04, 0.05, 1))

        for name, x in (("wall-l", -6.6), ("wall-r", 6.6)):
            side = make_box_uv(name, 0.28, 12.0, 6.0, Vec4(1, 1, 1, 1), 2.6, 1.8)
            side.reparentTo(self.world)
            side.setPos(x, 1.2, 2.6)
            apply_texture(side, self.wall_tex)
            apply_material(side, 6, Vec4(0.08, 0.04, 0.05, 1))

        ceiling = make_box_uv("ceiling", 14.0, 12.0, 0.16, Vec4(1, 1, 1, 1), 2.4, 2.2)
        ceiling.reparentTo(self.world)
        ceiling.setPos(0.0, 1.4, 5.7)
        apply_texture(ceiling, self.wall_tex)
        apply_material(ceiling, 4, Vec4(0.04, 0.03, 0.03, 1))
        for i, y in enumerate((-1.6, 0.6, 2.8, 5.0)):
            beam = self._bar_piece(
                f"beam-{i}",
                (13.4, 0.18, 0.16),
                (0.0, y, 5.52),
                self.dark_wood_tex,
                14,
                Vec4(0.12, 0.07, 0.04, 1),
                (6.0, 0.4),
            )
            del beam

        self._bar_piece("wainscot", (13.6, 0.08, 1.22), (0.0, 6.22, 0.74), self.dark_wood_tex, 22, Vec4(0.16, 0.09, 0.05, 1), (6.0, 1.0))
        self._bar_piece("wainscot-l", (0.06, 11.2, 1.22), (-6.42, 1.2, 0.74), self.dark_wood_tex, 22, Vec4(0.16, 0.09, 0.05, 1), (4.5, 1.0))
        self._bar_piece("wainscot-r", (0.06, 11.2, 1.22), (6.42, 1.2, 0.74), self.dark_wood_tex, 22, Vec4(0.16, 0.09, 0.05, 1), (4.5, 1.0))
        self._bar_piece("chair-rail", (13.6, 0.10, 0.06), (0.0, 6.18, 1.38), self.wood_tex, 30, Vec4(0.28, 0.16, 0.08, 1), (6.0, 0.3))
        self._bar_piece("baseboard", (13.6, 0.10, 0.12), (0.0, 6.18, 0.08), self.dark_wood_tex, 18, Vec4(0.12, 0.07, 0.04, 1), (6.0, 0.3))
        self._bar_piece("crown", (13.6, 0.12, 0.10), (0.0, 6.16, 5.48), self.wood_tex, 24, Vec4(0.24, 0.14, 0.07, 1), (6.0, 0.3))
        for i, x in enumerate((-5.2, -2.6, 0.0, 2.6, 5.2)):
            self._bar_piece(
                f"panel-{i}",
                (2.15, 0.04, 0.78),
                (x, 6.16, 0.72),
                self.wood_tex,
                18,
                Vec4(0.16, 0.09, 0.05, 1),
                (1.0, 1.0),
            )

        self._bar_piece("counter", (9.2, 2.6, 1.08), (0.0, 1.7, 0.56), self.dark_wood_tex, 24, Vec4(0.18, 0.10, 0.06, 1), (4.0, 1.1))
        self._bar_piece("counter-front", (9.2, 0.08, 0.92), (0.0, 0.40, 0.54), self.dark_wood_tex, 26, Vec4(0.20, 0.11, 0.06, 1), (5.0, 1.0))
        for i, x in enumerate((-3.4, -1.7, 0.0, 1.7, 3.4)):
            self._bar_piece(
                f"counter-panel-{i}",
                (1.35, 0.04, 0.62),
                (x, 0.35, 0.52),
                self.wood_tex,
                20,
                Vec4(0.18, 0.10, 0.05, 1),
            )
        self._bar_piece("counter-kick", (9.0, 0.10, 0.16), (0.0, 0.48, 0.10), self.dark_wood_tex, 12, Vec4(0.08, 0.05, 0.03, 1), (4.0, 0.3))
        top = make_box_uv("counter-top", 9.4, 2.75, 0.08, Vec4(1, 1, 1, 1), 4.2, 1.4)
        top.reparentTo(self.world)
        top.setPos(0.0, 1.7, COUNTER_Z)
        apply_texture(top, self.bar_top_tex)
        apply_material(top, 78, Vec4(0.55, 0.38, 0.18, 1))
        self._bar_piece("counter-bevel", (9.5, 0.10, 0.06), (0.0, 0.36, COUNTER_Z + 0.02), self.bar_top_tex, 70, Vec4(0.52, 0.34, 0.16, 1), (5.0, 0.4))
        rail = make_cylinder_uv("rail", 0.035, 9.1, Vec4(1, 1, 1, 1), segments=14)
        rail.reparentTo(self.world)
        rail.setPos(0.0, 0.22, 0.28)
        rail.setR(90)
        apply_texture(rail, self.brass_tex)
        apply_material(rail, 84, Vec4(0.88, 0.70, 0.30, 1))
        for x in (-4.2, -2.1, 0.0, 2.1, 4.2):
            bracket = make_cylinder_uv(f"rail-bracket-{x}", 0.02, 0.16, Vec4(1, 1, 1, 1), segments=8)
            bracket.reparentTo(self.world)
            bracket.setPos(x, 0.32, 0.28)
            bracket.setP(90)
            apply_texture(bracket, self.brass_tex)
            apply_material(bracket, 70, Vec4(0.8, 0.62, 0.26, 1))

        self._bar_piece("shelf", (6.4, 0.32, 0.08), (0.0, 5.7, 2.55), self.wood_tex, 30, Vec4(0.24, 0.13, 0.07, 1), (3.0, 0.4))
        self._bar_piece("shelf2", (6.4, 0.32, 0.07), (0.0, 5.7, 3.55), self.wood_tex, 30, Vec4(0.24, 0.13, 0.07, 1), (3.0, 0.4))
        for x in (-3.1, 3.1):
            self._bar_piece(f"shelf-post-{x}", (0.08, 0.34, 1.15), (x, 5.72, 3.05), self.wood_tex, 22, Vec4(0.18, 0.10, 0.05, 1))
        self._bar_piece("shelf-lip", (6.5, 0.06, 0.05), (0.0, 5.52, 2.58), self.dark_wood_tex, 28, Vec4(0.28, 0.14, 0.07, 1), (4.0, 0.2))
        self._bar_piece("shelf-lip2", (6.5, 0.06, 0.05), (0.0, 5.52, 3.58), self.dark_wood_tex, 28, Vec4(0.28, 0.14, 0.07, 1), (4.0, 0.2))
        for i, x in enumerate((-3.4, 3.4)):
            glass = make_cylinder(f"counter-glass-{i}", 0.07, 0.16, Vec4(0.82, 0.88, 0.94, 0.55), segments=12, radius_top=0.08)
            glass.reparentTo(self.world)
            glass.setPos(x, 0.15, COUNTER_Z + 0.02)
            glass.setTransparency(TransparencyAttrib.MAlpha)
            glass.setLightOff(1)
        rail = make_cylinder_uv("shelf-rail", 0.025, 6.2, Vec4(1, 1, 1, 1), segments=8)
        rail.reparentTo(self.world)
        rail.setPos(-3.1, 5.48, 3.22)
        rail.setR(90)
        apply_texture(rail, self.brass_tex)
        apply_material(rail, 70, Vec4(0.8, 0.62, 0.26, 1))

        mirror = make_quad("mirror", 4.4, 1.55, Vec4(0.10, 0.13, 0.18, 1.0))
        mirror.reparentTo(self.world)
        mirror.setPos(0.0, 6.18, 3.58)
        mirror.setLightOff(1)
        mirror.setColor(0.12, 0.16, 0.22, 1.0)
        self._bar_piece("mirror-frame", (4.72, 0.08, 1.82), (0.0, 6.26, 3.58), self.dark_wood_tex, 48, Vec4(0.48, 0.30, 0.12, 1), (2.0, 1.0))
        inner = make_quad("mirror-inner", 3.7, 0.42, Vec4(0.28, 0.34, 0.42, 1.0))
        inner.reparentTo(self.world)
        inner.setPos(0.0, 6.16, 3.92)
        inner.setLightOff(1)
        inner.setColor(0.34, 0.42, 0.52, 1.0)
        sheen = make_quad("mirror-sheen", 0.18, 1.15, Vec4(0.55, 0.62, 0.72, 1.0))
        sheen.reparentTo(self.world)
        sheen.setPos(-1.35, 6.15, 3.58)
        sheen.setLightOff(1)
        sheen.setColor(0.62, 0.70, 0.80, 1.0)

        bottle_colors = (
            Vec4(0.42, 0.10, 0.16, 1.0),
            Vec4(0.16, 0.32, 0.18, 1.0),
            Vec4(0.24, 0.12, 0.34, 1.0),
            Vec4(0.42, 0.24, 0.08, 1.0),
            Vec4(0.12, 0.20, 0.34, 1.0),
            Vec4(0.36, 0.28, 0.10, 1.0),
            Vec4(0.28, 0.08, 0.10, 1.0),
        )
        for i, x in enumerate((-2.7, -1.8, -0.9, 0.0, 0.9, 1.8, 2.7)):
            color = bottle_colors[i]
            tall = i % 2 == 0
            self._add_bottle(
                f"bottle-{i}",
                (x, 5.42, 2.88 if tall else 2.82),
                color,
                0.11 if tall else 0.13,
                0.50 if tall else 0.40,
                0.20 if tall else 0.14,
            )
            self._add_bottle(
                f"bottle2-{i}",
                (x, 5.42, 3.78),
                bottle_colors[(i + 3) % len(bottle_colors)],
                0.09,
                0.36,
                0.16,
            )

        self.lamp_root = self.world.attachNewNode("lamp-root")
        self.lamp_root.setPos(0.0, 1.2, 5.15)
        cord = make_cylinder("lamp-cord", 0.018, 0.52, Vec4(0.10, 0.08, 0.07, 1.0), segments=8)
        cord.reparentTo(self.lamp_root)
        cord.setZ(0.40)
        canopy = make_cylinder_uv("lamp-canopy", 0.08, 0.04, Vec4(1, 1, 1, 1), segments=12)
        canopy.reparentTo(self.lamp_root)
        canopy.setZ(0.66)
        apply_texture(canopy, self.brass_tex)
        shade = make_cylinder(
            "lamp-shade",
            0.34,
            0.20,
            Vec4(0.46, 0.16, 0.12, 0.92),
            segments=18,
            radius_top=0.16,
        )
        shade.reparentTo(self.lamp_root)
        shade.setZ(0.12)
        shade.setTransparency(TransparencyAttrib.MAlpha)
        apply_material(shade, 16, Vec4(0.35, 0.16, 0.10, 1), Vec4(0.55, 0.22, 0.10, 1))
        rim = make_cylinder_uv("lamp-rim", 0.35, 0.02, Vec4(1, 1, 1, 1), segments=18)
        rim.reparentTo(self.lamp_root)
        rim.setZ(0.02)
        apply_texture(rim, self.brass_tex)
        apply_material(rim, 70, Vec4(0.8, 0.6, 0.25, 1))
        self.lamp = make_sphere("lamp", 0.12, Vec4(1.0, 0.86, 0.52, 1.0), slices=16, stacks=12)
        self.lamp.reparentTo(self.lamp_root)
        self.lamp.setZ(0.08)
        apply_material(self.lamp, 20, Vec4(1.0, 0.9, 0.5, 1), Vec4(1.0, 0.74, 0.32, 1))

        for side, x in (("l", -5.9), ("r", 5.9)):
            sconce = make_cylinder_uv(f"sconce-{side}", 0.05, 0.16, Vec4(1, 1, 1, 1), segments=10)
            sconce.reparentTo(self.world)
            sconce.setPos(x, 2.4, 3.15)
            apply_texture(sconce, self.brass_tex)
            apply_material(sconce, 64, Vec4(0.75, 0.55, 0.22, 1))
            glow = make_sphere(f"sconce-glow-{side}", 0.07, Vec4(1.0, 0.72, 0.38, 1.0), slices=10, stacks=8)
            glow.reparentTo(self.world)
            glow.setPos(x + (0.12 if side == "l" else -0.12), 2.4, 3.22)
            apply_material(glow, 12, Vec4(0.8, 0.5, 0.2, 1), Vec4(0.9, 0.55, 0.22, 1))

        rack = make_box_uv("bottle-rack", 3.4, 0.22, 0.06, Vec4(1, 1, 1, 1), 2.4, 0.3)
        rack.reparentTo(self.world)
        rack.setPos(0.0, 2.28, COUNTER_Z + 0.06)
        apply_texture(rack, self.wood_tex)
        apply_material(rack, 36, Vec4(0.28, 0.16, 0.08, 1))
        rack_rail = make_box("bottle-rack-rail", 3.4, 0.04, 0.12, Vec4(0.22, 0.12, 0.07, 1.0))
        rack_rail.reparentTo(self.world)
        rack_rail.setPos(0.0, 2.38, COUNTER_Z + 0.16)

        for i, x in enumerate((-1.7, 0.0, 1.7)):
            self._add_stool(i, x)

        self._add_door("rest-door", (-6.28, 0.1, 1.15), (0.10, 1.05, 2.15), (0.08, -0.38, 0.0))
        self._bar_piece("rest-frame", (0.08, 1.22, 2.32), (-6.42, 0.1, 1.18), self.wood_tex, 20, Vec4(0.18, 0.10, 0.05, 1), (0.4, 1.4))
        self._add_door("room-door", (4.6, 5.88, 1.15), (1.05, 0.10, 2.15), (0.38, -0.08, 0.0))
        self._bar_piece("room-frame", (1.24, 0.08, 2.32), (4.6, 6.02, 1.18), self.wood_tex, 20, Vec4(0.18, 0.10, 0.05, 1), (0.8, 1.4))

        self._add_armor()
        self._add_painting("painting", (5.92, 3.3, 2.4), (1.05, 1.35), 90.0, self.paint_right)
        self._add_painting("large-painting", (-5.92, 3.1, 2.5), (1.45, 1.75), -90.0, self.paint_left)
        self._add_gramophone()

        book = self._bar_piece(
            "notes-book",
            (0.62, 0.42, 0.07),
            (-1.55, 0.62, COUNTER_Z + 0.08),
            self.leather_tex,
            14,
            Vec4(0.16, 0.06, 0.05, 1),
        )
        del book
        pages = make_box("notes-pages", 0.54, 0.34, 0.03, Vec4(0.86, 0.78, 0.58, 1.0))
        pages.reparentTo(self.world)
        pages.setPos(-1.55, 0.62, COUNTER_Z + 0.13)
        apply_material(pages, 4, Vec4(0.2, 0.18, 0.12, 1))
        cards = self._bar_piece(
            "card-case",
            (0.52, 0.34, 0.07),
            (1.45, 0.62, COUNTER_Z + 0.08),
            self.leather_tex,
            16,
            Vec4(0.18, 0.08, 0.08, 1),
        )
        del cards
        card_face = make_box("card-face", 0.28, 0.18, 0.02, Vec4(0.90, 0.82, 0.62, 1.0))
        card_face.reparentTo(self.world)
        card_face.setPos(1.45, 0.62, COUNTER_Z + 0.13)

        crate = self._bar_piece(
            "bunny-box",
            (0.55, 0.42, 0.38),
            (3.8, -2.5, 0.22),
            self.wood_tex,
            14,
            Vec4(0.16, 0.09, 0.05, 1),
        )
        del crate
        treasure = self._bar_piece(
            "bunny-treasure",
            (0.62, 0.44, 0.34),
            (4.7, 2.6, 0.20),
            self.dark_wood_tex,
            18,
            Vec4(0.16, 0.09, 0.05, 1),
        )
        del treasure
        lid = self._bar_piece(
            "bunny-treasure-lid",
            (0.64, 0.46, 0.06),
            (4.7, 2.6, 0.40),
            self.wood_tex,
            22,
            Vec4(0.24, 0.14, 0.07, 1),
        )
        del lid
        band = make_box_uv("treasure-band", 0.66, 0.06, 0.08, Vec4(1, 1, 1, 1), 1.0, 0.2)
        band.reparentTo(self.world)
        band.setPos(4.7, 2.6, 0.28)
        apply_texture(band, self.brass_tex)
        apply_material(band, 60, Vec4(0.7, 0.52, 0.22, 1))

        self.arch_root = self.world.attachNewNode("back-arches")
        self._build_back_arches()
        self._build_annex("restroom", 18.0, Vec4(0.16, 0.22, 0.28, 1.0))
        self._build_annex("chamber", -18.0, Vec4(0.32, 0.10, 0.12, 1.0))

    def _build_back_arches(self) -> None:
        """Frame the bottle shelves with barred arches and a pink glow."""
        for index, x in enumerate((-2.15, 0.0, 2.15)):
            glow = make_quad(f"arch-glow-{index}", 1.7, 2.3, Vec4(0.72, 0.16, 0.38, 1.0))
            glow.reparentTo(self.arch_root)
            glow.setPos(x, 6.05, 3.15)
            glow.setLightOff(1)
            glow.setColor(0.85, 0.22, 0.48, 1.0)
            for bar, bx in enumerate((-0.62, -0.31, 0.0, 0.31, 0.62)):
                rail = make_box(f"arch-bar-{index}-{bar}", 0.045, 0.05, 2.15, Vec4(0.08, 0.05, 0.06, 1.0))
                rail.reparentTo(self.arch_root)
                rail.setPos(x + bx, 5.92, 3.15)
            for side, sx in (("l", -0.86), ("r", 0.86)):
                post = make_box(f"arch-post-{index}-{side}", 0.08, 0.08, 2.35, Vec4(0.10, 0.06, 0.07, 1.0))
                post.reparentTo(self.arch_root)
                post.setPos(x + sx, 5.92, 3.12)
            lintel = make_box(f"arch-lintel-{index}", 1.84, 0.08, 0.10, Vec4(0.10, 0.06, 0.07, 1.0))
            lintel.reparentTo(self.arch_root)
            lintel.setPos(x, 5.92, 4.28)

    def _build_annex(self, name: str, origin_x: float, tint: Vec4) -> None:
        """Build a small side room used by restroom and back-room exploration."""
        floor_tex = self.tile_tex if name == "restroom" else self.floor_tex
        wall_tex = self.tile_tex if name == "restroom" else self.wall_tex
        floor = make_box_uv(f"{name}-floor", 6.0, 6.0, 0.1, Vec4(1, 1, 1, 1), 4.0, 4.0)
        floor.reparentTo(self.world)
        floor.setPos(origin_x, 0.0, -0.02)
        apply_texture(floor, floor_tex)
        apply_material(floor, 36 if name == "restroom" else 22, Vec4(0.35, 0.38, 0.40, 1) if name == "restroom" else Vec4(0.16, 0.10, 0.06, 1))
        for label, size, pos, tiles in (
            ("back", (6.0, 0.16, 3.2), (origin_x, 2.8, 1.5), (3.0, 1.6)),
            ("left", (0.16, 6.0, 3.2), (origin_x - 2.9, 0.0, 1.5), (3.0, 1.6)),
            ("right", (0.16, 6.0, 3.2), (origin_x + 2.9, 0.0, 1.5), (3.0, 1.6)),
        ):
            wall = make_box_uv(f"{name}-{label}", size[0], size[1], size[2], Vec4(1, 1, 1, 1), tiles[0], tiles[1])
            wall.reparentTo(self.world)
            wall.setPos(*pos)
            apply_texture(wall, wall_tex)
            apply_material(wall, 28 if name == "restroom" else 6, Vec4(tint.x * 0.4, tint.y * 0.4, tint.z * 0.4, 1))
        ceiling = make_box_uv(f"{name}-ceiling", 6.0, 6.0, 0.08, Vec4(1, 1, 1, 1), 2.0, 2.0)
        ceiling.reparentTo(self.world)
        ceiling.setPos(origin_x, 0.0, 3.12)
        apply_texture(ceiling, self.wall_tex if name == "chamber" else self.tile_tex)

        mirror = make_quad(f"{name}-mirror", 1.35, 1.52, Vec4(0.48, 0.56, 0.64, 1.0))
        mirror.reparentTo(self.world)
        mirror.setPos(origin_x, 2.66, 1.7)
        apply_material(mirror, 110, Vec4(0.8, 0.86, 0.94, 1))
        self._bar_piece(
            f"{name}-mirror-frame",
            (1.55, 0.07, 1.72),
            (origin_x, 2.74, 1.7),
            self.dark_wood_tex,
            40,
            Vec4(0.36, 0.22, 0.10, 1),
        )
        sink = make_box(f"{name}-sink", 1.05, 0.52, 0.62, Vec4(0.78, 0.80, 0.82, 1.0))
        sink.reparentTo(self.world)
        sink.setPos(origin_x - 1.6, 2.2, 0.38)
        apply_material(sink, 48, Vec4(0.7, 0.74, 0.78, 1))
        basin = make_cylinder(f"{name}-basin", 0.26, 0.08, Vec4(0.86, 0.90, 0.94, 1.0), segments=18)
        basin.reparentTo(self.world)
        basin.setPos(origin_x - 1.6, 2.15, 0.72)
        apply_material(basin, 70, Vec4(0.85, 0.88, 0.92, 1))
        faucet = make_cylinder_uv(f"{name}-faucet", 0.025, 0.18, Vec4(1, 1, 1, 1), segments=10)
        faucet.reparentTo(self.world)
        faucet.setPos(origin_x - 1.6, 2.32, 0.86)
        apply_texture(faucet, self.brass_tex)
        apply_material(faucet, 80, Vec4(0.8, 0.64, 0.28, 1))
        spout = make_cylinder_uv(f"{name}-spout", 0.02, 0.16, Vec4(1, 1, 1, 1), segments=8)
        spout.reparentTo(self.world)
        spout.setPos(origin_x - 1.6, 2.22, 0.94)
        spout.setP(90)
        apply_texture(spout, self.brass_tex)
        stall = make_box_uv(f"{name}-stall", 0.06, 1.35, 1.9, Vec4(1, 1, 1, 1), 1.0, 1.4)
        stall.reparentTo(self.world)
        stall.setPos(origin_x + 1.7, 1.4, 1.02)
        apply_texture(stall, self.dark_wood_tex if name == "chamber" else self.tile_tex)
        apply_material(stall, 18, Vec4(0.2, 0.16, 0.14, 1))
        self._add_painting(
            f"{name}-painting",
            (origin_x + 1.58, 1.35, 1.85),
            (0.82, 1.05),
            -90.0,
            self.paint_small,
        )
        self._add_painting(
            f"{name}-back-painting",
            (origin_x - 1.5, 2.70, 1.85),
            (0.72, 0.92),
            0.0,
            self.paint_small,
        )
        door = self._bar_piece(
            f"{name}-door",
            (0.9, 0.08, 2.0),
            (origin_x, -2.7, 1.05),
            self.dark_wood_tex,
            20,
            Vec4(0.16, 0.09, 0.05, 1),
            (0.8, 1.4),
        )
        del door
        if name == "restroom":
            tray = make_box(f"{name}-ice-tray", 1.15, 0.42, 0.06, Vec4(0.55, 0.58, 0.62, 1.0))
            tray.reparentTo(self.world)
            tray.setPos(origin_x + 1.5, 2.3, 0.06)
            apply_material(tray, 50, Vec4(0.6, 0.64, 0.68, 1))
            for i, dx in enumerate((-0.28, 0.0, 0.28)):
                cube = make_box(f"{name}-ice-{i}", 0.16, 0.16, 0.12, Vec4(0.78, 0.88, 0.95, 0.72))
                cube.reparentTo(self.world)
                cube.setPos(origin_x + 1.5 + dx, 2.3, 0.14)
                cube.setTransparency(TransparencyAttrib.MAlpha)
                apply_material(cube, 90, Vec4(0.85, 0.92, 1.0, 1))
        else:
            frame = self._bar_piece(
                f"{name}-bed-frame",
                (1.9, 1.2, 0.16),
                (origin_x - 0.2, 1.6, 0.14),
                self.dark_wood_tex,
                16,
                Vec4(0.14, 0.08, 0.04, 1),
            )
            del frame
            bed = make_box_uv(f"{name}-bed", 1.75, 1.05, 0.18, Vec4(1, 1, 1, 1), 1.4, 1.0)
            bed.reparentTo(self.world)
            bed.setPos(origin_x - 0.2, 1.6, 0.30)
            apply_texture(bed, self.cloth_tex)
            apply_material(bed, 8, Vec4(0.16, 0.06, 0.07, 1))
            pillow = make_box_uv(f"{name}-pillow", 0.42, 0.28, 0.10, Vec4(1, 1, 1, 1), 1.0, 1.0)
            pillow.reparentTo(self.world)
            pillow.setPos(origin_x - 0.75, 1.6, 0.44)
            apply_texture(pillow, self.cloth_tex)
            lamp = make_sphere(f"{name}-lamp", 0.10, Vec4(1.0, 0.62, 0.32, 1.0), slices=12, stacks=8)
            lamp.reparentTo(self.world)
            lamp.setPos(origin_x + 1.3, 2.1, 1.15)
            apply_material(lamp, 16, Vec4(0.8, 0.5, 0.2, 1), Vec4(0.9, 0.48, 0.18, 1))
            shade = make_cylinder(f"{name}-shade", 0.14, 0.12, Vec4(0.42, 0.16, 0.12, 1.0), segments=12, radius_top=0.09)
            shade.reparentTo(self.world)
            shade.setPos(origin_x + 1.3, 2.1, 1.26)

    def _femme_sprite_path(self, sprite_id: int) -> str:
        """Return the on-disk path for one Femme sprite."""
        return os.path.join(FEMME_SPRITE_DIR, f"sprite_{sprite_id:02d}.png")

    def _load_femme_textures(self) -> None:
        """Load every Femme pose. The waist-up set replaces the old portrait."""
        missing = [
            self._femme_sprite_path(sprite_id)
            for sprite_id in range(1, FEMME_SPRITE_COUNT + 1)
            if not os.path.isfile(self._femme_sprite_path(sprite_id))
        ]
        if missing:
            raise FileNotFoundError("Missing Femme sprites:\n" + "\n".join(missing))

        for sprite_id in range(1, FEMME_SPRITE_COUNT + 1):
            path = self._femme_sprite_path(sprite_id)
            texture = self.loader.loadTexture(Filename.fromOsSpecific(path))
            if texture is None:
                raise FileNotFoundError(f"Could not load Femme sprite: {path}")
            texture.setFormat(Texture.F_rgba)
            texture.setMinfilter(Texture.FT_linear_mipmap_linear)
            texture.setMagfilter(Texture.FT_linear)
            texture.setWrapU(Texture.WM_clamp)
            texture.setWrapV(Texture.WM_clamp)
            self.femme_textures[sprite_id] = texture

    def _build_femme(self) -> None:
        """Place the reactive Femme Soule sprite behind the counter."""
        self.femme_root = self.world.attachNewNode("femme")
        # Waist-up art is cropped at the skirt, so the card sits on the bar line.
        self.femme_root.setPos(FEMME_POS)
        self._load_femme_textures()

        height = FEMME_CARD_HEIGHT
        width = height * (1024.0 / 576.0)
        card = CardMaker("femme-sprite")
        card.setFrame(-width * 0.5, width * 0.5, 0.0, height)
        # Motion lives on a child so breathing and lean move both fade layers together.
        self.femme_motion = self.femme_root.attachNewNode("femme-motion")
        self.femme_from = self._make_femme_card("femme-from", card, 36)
        self.femme_to = self._make_femme_card("femme-to", card, 37)
        self.femme_sprite = self.femme_to
        self.femme_from.hide()
        self._set_femme_sprite(1, snap=True)

        self.femme_base_z = self.femme_root.getZ()
        self.femme_base_p = 0.0

    def _place_femme_for_view(self) -> None:
        """Drop Femme during the duel so the numbered bottles clear her face."""
        if not hasattr(self, "femme_root"):
            return
        drop = 0.0 if self.phase == "explore" else 0.52
        self.femme_base_z = FEMME_POS.z - drop

    def _place_status_for_view(self) -> None:
        """Keep the duel caption under the counter, clear of the bottle shelf."""
        if self.phase == "explore":
            self.status_panel.setPos(0, 0, 0.94)
            self.status.setPos(0.0, 0.935)
            self.subtitle.setPos(0.0, 0.875)
        else:
            self.status_panel.setPos(0, 0, -0.62)
            self.status.setPos(0.0, -0.605)
            self.subtitle.setPos(0.0, -0.665)

    def _make_femme_card(self, name: str, card: CardMaker, sort: int) -> NodePath:
        """Build one transparent Femme billboard on the motion node."""
        node = self.femme_motion.attachNewNode(card.generate())
        node.setName(name)
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setDepthWrite(False)
        node.setBin("transparent", sort)
        node.setTwoSided(True)
        node.setLightOff(1)
        node.setShaderOff(1)
        node.setBillboardAxis()
        return node

    def _femme_frame(self, sprite_id: int) -> tuple[float, float, float]:
        """Return scale, x, and z for one Femme pose."""
        return FEMME_SPRITE_FRAME.get(sprite_id, (1.0, 0.0, 0.0))

    def _femme_tint(self, sprite_id: int) -> tuple[float, float, float, float]:
        """Return the color scale for one Femme pose."""
        return FEMME_SPRITE_TINT.get(sprite_id, (1.0, 1.0, 1.0, 1.0))

    def _dress_femme_card(self, node: NodePath, sprite_id: int, alpha: float) -> None:
        """Put one pose on a billboard, with fade alpha multiplied into its tint."""
        texture = self.femme_textures.get(sprite_id)
        if texture is None:
            return
        node.setTexture(texture, 1)
        scale, x, z = self._femme_frame(sprite_id)
        node.setScale(scale)
        node.setPos(x, 0.0, z)
        red, green, blue, tint_alpha = self._femme_tint(sprite_id)
        node.setColorScale(red, green, blue, tint_alpha * max(0.0, min(1.0, alpha)))

    def _femme_smooth(self, amount: float) -> float:
        """Ease a 0..1 fade so the crossfade starts and ends softly."""
        amount = max(0.0, min(1.0, amount))
        return amount * amount * (3.0 - 2.0 * amount)

    def _clear_femme_beats(self) -> None:
        """Cancel delayed Femme pose beats."""
        self.taskMgr.remove("femme-collapse")
        self.taskMgr.remove("femme-follow")
        self.taskMgr.remove("femme-drink")

    def _femme_nudge(self, amount: float = 0.05) -> None:
        """Kick a short settle bounce when Femme changes pose."""
        self.femme_bounce = max(self.femme_bounce, amount)

    def _set_femme_sprite(self, sprite_id: int, fade: float = FEMME_FADE_REACT, snap: bool = False) -> None:
        """Crossfade the billboard to one loaded Femme pose."""
        sprite_id = max(1, min(FEMME_SPRITE_COUNT, int(sprite_id)))
        if self.femme_textures.get(sprite_id) is None:
            return
        if sprite_id == self.femme_sprite_id and self.femme_fade_t >= 1.0 and not snap:
            return

        if snap or fade <= 0.0:
            self._dress_femme_card(self.femme_to, sprite_id, 1.0)
            self.femme_to.show()
            self.femme_from.hide()
            self.femme_sprite_id = sprite_id
            self.femme_from_id = sprite_id
            self.femme_fade_t = 1.0
            self.femme_fade_dur = 0.0
            self.femme_seen.add(sprite_id)
            return

        # Keep the outgoing card fully opaque and fade the new pose in over it,
        # so mismatched silhouettes do not open transparent holes.
        if self.femme_fade_t < 1.0 and self.femme_fade_t >= 0.5:
            self.femme_from_id = self.femme_sprite_id
        elif self.femme_fade_t >= 1.0:
            self.femme_from_id = self.femme_sprite_id
        self._dress_femme_card(self.femme_from, self.femme_from_id, 1.0)
        self.femme_from.show()
        self._dress_femme_card(self.femme_to, sprite_id, 0.0)
        self.femme_to.show()
        self.femme_sprite_id = sprite_id
        self.femme_fade_t = 0.0
        self.femme_fade_dur = max(0.04, fade)
        self.femme_seen.add(sprite_id)
        if fade > FEMME_FADE_BLINK:
            self._femme_nudge(0.055)

    def _update_femme_fade(self, dt: float) -> None:
        """Advance an in-progress Femme crossfade."""
        if self.femme_fade_t >= 1.0 or self.femme_fade_dur <= 0.0:
            return
        self.femme_fade_t = min(1.0, self.femme_fade_t + dt / self.femme_fade_dur)
        alpha = self._femme_smooth(self.femme_fade_t)
        self._dress_femme_card(self.femme_to, self.femme_sprite_id, alpha)
        if self.femme_fade_t >= 1.0:
            self._dress_femme_card(self.femme_to, self.femme_sprite_id, 1.0)
            self.femme_from.hide()
            self.femme_from_id = self.femme_sprite_id

    def _pick_femme(self, pool: tuple[int, ...]) -> int:
        """Choose the next pose from a pool, preferring sprites not yet shown."""
        unseen = [sprite_id for sprite_id in pool if sprite_id not in self.femme_seen]
        if unseen:
            return unseen[0]
        cursor = self.femme_pool_cursor.get(pool, 0) % len(pool)
        self.femme_pool_cursor[pool] = cursor + 1
        return pool[cursor]

    def _show_femme(
        self,
        choice: int | tuple[int, ...],
        hold: float = 1.15,
        lock: bool = False,
        fade: float = FEMME_FADE_REACT,
        follow: bool = True,
    ) -> None:
        """Show a pose, optionally holding or locking it through the next beat."""
        self.taskMgr.remove("femme-follow")
        self.taskMgr.remove("femme-drink")
        sprite_id = choice if isinstance(choice, int) else self._pick_femme(choice)
        self._set_femme_sprite(sprite_id, fade=fade)
        self.femme_locked = lock
        self.femme_hold_left = 0.0 if lock else max(0.0, hold)
        self.blink_closed = 0.0
        if follow and isinstance(choice, tuple) and not lock and hold >= 0.95:
            self.femme_follow_pool = choice
            self.taskMgr.doMethodLater(min(0.46, hold * 0.42), self._femme_follow_pose, "femme-follow")

    def _femme_rest_pool(self) -> tuple[int, ...]:
        """Return the idle pose pool that matches the current table state."""
        if self.phase == "intro":
            return (1, 30, 31, 55)
        if self.femme.near_limit():
            return FEMME_STRAINED
        candles = progress.candles_for_level(self.meta.player_level)
        if self.player.near_limit() or (candles > 0 and self.player.lives < candles):
            return FEMME_SMUG
        return FEMME_IDLE

    def _femme_drink_line(self, potency: int) -> str:
        """Return Femme's short reaction to the glass she just drank."""
        return dialogue.drink_line(potency)

    def _femme_ratio(self, who: Contestant) -> float:
        """Return how close a contestant is to their Limit."""
        return who.overload / float(max(1, who.limit))

    def _femme_react_drink(self, potency: int, drinker: Contestant) -> None:
        """React after someone drinks, based on potency and who is close to busting."""
        if drinker is self.femme and drinker.is_busted():
            self._show_femme(FEMME_SHOCK, hold=0.45)
            return
        if drinker is self.player and drinker.is_busted():
            self._show_femme(FEMME_LAUGH, hold=1.6)
            return
        if potency >= 5 or drinker.near_limit():
            if drinker is self.femme:
                self._show_femme(FEMME_STRAINED if potency < 9 else FEMME_SHOCK, hold=1.35)
            else:
                self._show_femme(FEMME_LAUGH, hold=1.25)
            return
        if potency < 0:
            self._show_femme(FEMME_HAPPY_DRINK if drinker is self.femme else (43, 44, 8), hold=1.15)
            return
        if drinker is self.femme:
            self._show_femme(FEMME_HAPPY_DRINK, hold=1.15)
        else:
            self._show_femme(FEMME_SMUG, hold=1.1)

    def _femme_collapse(self) -> None:
        """Flicker through chaos frames, then settle on a downed pose."""
        self._clear_femme_beats()
        self.femme_glitch_left = 3
        self._femme_collapse_flash()

    def _femme_collapse_flash(self, task: Optional[Task] = None) -> int:
        """Show the next collapse glitch frame."""
        self._show_femme(FEMME_GLITCH, hold=0.14, fade=FEMME_FADE_GLITCH, follow=False)
        self.femme_glitch_left -= 1
        if self.femme_glitch_left > 0:
            self.taskMgr.doMethodLater(0.11, self._femme_collapse_flash, "femme-collapse")
        else:
            self.taskMgr.doMethodLater(0.12, self._femme_collapse_settle, "femme-collapse")
        return Task.done

    def _femme_collapse_settle(self, task: Task) -> int:
        """Hold a defeated Femme pose after the glitch beat."""
        self._show_femme(FEMME_DOWN, lock=self.phase == "ending", fade=0.18, follow=False)
        if not self.femme_locked:
            self.femme_hold_left = 1.8
        return Task.done

    def _femme_react_reveal(self) -> None:
        """Change Femme's face after Check shows a glass."""
        if self.check_index is None or self.check_index >= len(self.queue):
            return
        cup = self.queue[self.check_index]
        if cup.potency >= 9:
            self._show_femme(FEMME_SHOCK, hold=1.2)
        elif cup.potency < 0:
            self._show_femme(FEMME_HAPPY_DRINK, hold=1.15)
        elif cup.potency >= 5:
            self._show_femme((14, 17, 34), hold=1.1)
        else:
            self._show_femme((31, 33, 46, 47), hold=1.05)

    def _setup_camera(self) -> None:
        """Seat the camera at the bar in a fixed first-person view."""
        self.camera.setPos(CAM_POS)
        self.camera.setHpr(CAM_HPR)
        self.camLens.setFov(CAM_FOV)
        self.camLens.setNear(0.1)

    def _idle_task(self, task: Task) -> int:
        """Animate camera sway, lamp flicker, cups, Femme, particles, and vignette."""
        dt = globalClock.getDt()
        t = globalClock.getFrameTime()
        breath = math.sin(t * 1.15) * 0.028
        sway = math.sin(t * 0.72) * 0.18
        shake_x = 0.0
        shake_z = 0.0
        if self.shake_time > 0.0:
            self.shake_time = max(0.0, self.shake_time - dt)
            shake_x = math.sin(t * 48.0) * self.shake_mag
            shake_z = math.cos(t * 41.0) * self.shake_mag
            self.shake_mag *= 0.92
        if self.cam_zoom > 0.0:
            self.cam_zoom = max(0.0, self.cam_zoom - dt * 0.85)
        if self.phase == "explore":
            self._update_explore(dt)
        else:
            self.camera.setPos(
                CAM_POS.x + shake_x,
                CAM_POS.y + self.cam_zoom,
                CAM_POS.z + breath + shake_z,
            )
            self.camera.setHpr(CAM_HPR.x + sway * 0.15, CAM_HPR.y + breath * 4.0, CAM_HPR.z)

        bob = math.sin(t * 1.35) * 0.04
        self.lamp_root.setZ(5.15 + bob)
        self.lamp_light_np.setZ(5.05 + bob)
        flicker = 1.05 + 0.12 * math.sin(t * 7.5) + 0.05 * math.sin(t * 13.0)
        if self.phase == "explore" and self.explore_room == "bar":
            self.lamp_light.setColor(Vec4(1.15 * flicker, 0.80 * flicker, 0.42 * flicker, 1.0))
        elif self.phase != "explore":
            self.lamp_light.setColor(Vec4(0.42 * flicker, 0.12 * flicker, 0.22 * flicker, 1.0))

        self._update_femme_sprite(t, dt)

        for view in self.cup_views:
            view.update_fx(t, dt)
        if self.cup_views or not self._labels_hidden:
            self._refresh_glass_labels()
        if self.phase == "lineup":
            self._refresh_bottle_labels()
        if self.particles:
            self._update_particles(dt)
        self._update_vignette(dt)
        if self.show_fps:
            self._update_fps(dt)
        return Task.cont

    def _update_fps(self, dt: float) -> None:
        """Refresh the bottom-left frame-rate readout."""
        if not self.show_fps:
            return
        self.fps_timer += dt
        if self.fps_timer < 0.25:
            return
        self.fps_timer = 0.0
        self.fps_text.setText(f"{globalClock.getAverageFrameRate():.0f} FPS")

    def _update_femme_sprite(self, t: float, dt: float) -> None:
        """Breathe, sway, crossfade, and advance idle blinks once a reaction hold ends."""
        self._update_femme_fade(dt)

        look = 0.0
        if self.cup_views:
            look = max(-4.0, min(4.0, self.cup_views[0].root.getX() * 1.4))
        pace = 1.55 if self.femme.near_limit() else 1.22
        breath = math.sin(t * pace)
        weight = math.sin(t * 0.58)
        self.femme_bounce = max(0.0, self.femme_bounce - dt * 1.7)
        settle = math.sin(self.femme_bounce * 26.0) * self.femme_bounce
        self.femme_root.setX(FEMME_POS.x + look * 0.035 + weight * 0.04)
        self.femme_root.setZ(self.femme_base_z + breath * 0.085 + settle)
        self.femme_root.setP(0.0)
        self.femme_motion.setHpr(weight * 2.2, breath * 1.4, math.sin(t * 0.92) * 3.1)
        self.femme_motion.setScale(1.0 + breath * 0.018, 1.0, 1.0 + breath * 0.028)

        if self.femme_locked:
            return
        if self.femme_hold_left > 0.0:
            self.femme_hold_left = max(0.0, self.femme_hold_left - dt)
            return
        if self.phase not in {"intro", "lineup", "player", "check", "double_fist"}:
            return

        if self.blink_closed > 0.0:
            self.blink_closed = max(0.0, self.blink_closed - dt)
            if self.blink_closed <= 0.0:
                self._set_femme_sprite(self._pick_femme(self._femme_rest_pool()), fade=FEMME_FADE_BLINK)
            return

        self.blink_timer -= dt
        if self.blink_timer <= 0.0:
            self.blink_timer = 2.0 + random.random() * 2.2
            self.blink_closed = 0.18
            self._set_femme_sprite(self._pick_femme(FEMME_BLINK), fade=FEMME_FADE_BLINK)
            return

        self.femme_idle_timer -= dt
        if self.femme_idle_timer <= 0.0:
            self.femme_idle_timer = 1.5 + random.random() * 1.5
            self._set_femme_sprite(self._pick_femme(self._femme_rest_pool()), fade=FEMME_FADE_IDLE)

    def _femme_follow_pose(self, task: Task) -> int:
        """Shift to a related pose while a reaction is still holding."""
        pool = self.femme_follow_pool
        if (
            pool
            and not self.femme_locked
            and self.femme_hold_left > 0.18
            and self.blink_closed <= 0.0
        ):
            nxt = self._pick_femme(pool)
            if nxt == self.femme_sprite_id and len(pool) > 1:
                nxt = pool[(pool.index(nxt) + 1) % len(pool)]
            self._set_femme_sprite(nxt, fade=FEMME_FADE_REACT)
        return Task.done

    def _femme_begin_drink(self) -> None:
        """Raise a shot, then sip, so the drink reads as a short motion."""
        self._show_femme(FEMME_DRINK_RAISE, hold=1.45, fade=0.16, follow=False)
        self.taskMgr.doMethodLater(0.36, self._femme_drink_sip, "femme-drink")

    def _femme_drink_sip(self, task: Task) -> int:
        """Finish the drink beat on the sipping pose."""
        if self.phase == "anim" and not self.femme_locked:
            self._set_femme_sprite(FEMME_DRINK_SIP, fade=0.12)
            self.femme_hold_left = max(self.femme_hold_left, 0.72)
            self._femme_nudge(0.04)
        return Task.done

    def _shake_camera(self, magnitude: float = 0.07, duration: float = 0.38) -> None:
        """Start a brief camera shake."""
        self.shake_mag = max(self.shake_mag, magnitude)
        self.shake_time = max(self.shake_time, duration)

    def _nudge_camera(self, amount: float = 0.55) -> None:
        """Ease the seated camera a little closer, then let idle restore it."""
        self.cam_zoom = amount

    def _spawn_motes(self, origin: Vec3, color: Vec4, count: int = 10) -> None:
        """Spawn a short burst of procedural motes at a world position."""
        for _ in range(count):
            mote = make_sphere("mote", 0.035, color, slices=6, stacks=4)
            mote.reparentTo(self.fx_root)
            mote.setPos(origin)
            mote.setTransparency(TransparencyAttrib.MAlpha)
            mote.setDepthWrite(False)
            velocity = Vec3(
                random.uniform(-0.7, 0.7),
                random.uniform(-0.5, 0.5),
                random.uniform(0.4, 1.3),
            )
            self.particles.append((mote, velocity, 0.55 + random.random() * 0.25))

    def _update_particles(self, dt: float) -> None:
        """Advance and retire mote particles."""
        write = 0
        particles = self.particles
        for node, velocity, life in particles:
            life -= dt
            if life <= 0.0 or node.isEmpty():
                if not node.isEmpty():
                    node.removeNode()
                continue
            node.setPos(node.getPos() + velocity * dt)
            velocity.z -= 0.8 * dt
            fade = max(0.0, life / 0.7)
            node.setColorScale(1.0, 1.0, 1.0, fade)
            particles[write] = (node, velocity, life)
            write += 1
        del particles[write:]

    def _flash_overload(self) -> None:
        """Flash a crimson edge vignette after an Overload."""
        self.vignette_rgb = (0.55, 0.02, 0.06)
        self.vignette_alpha = 0.72
        self._vignette_clear = False

    def _flash_warning(self) -> None:
        """Flash a white edge when the chosen glass is stronger than 5."""
        self.vignette_rgb = (1.0, 1.0, 1.0)
        self.vignette_alpha = 0.88
        self._vignette_clear = False
        self._play_sound("warn")

    def _update_vignette(self, dt: float) -> None:
        """Fade the overload vignette back to clear."""
        if self.vignette_alpha <= 0.0:
            alpha = 0.0
        else:
            self.vignette_alpha = max(0.0, self.vignette_alpha - dt * 1.4)
            alpha = self.vignette_alpha
        if alpha <= 0.0 and self._vignette_clear:
            return
        self._vignette_clear = alpha <= 0.0
        red, green, blue = self.vignette_rgb
        for frame in self.vignette_frames:
            frame["frameColor"] = (red, green, blue, alpha)

    # -- HUD ----------------------------------------------------------------

    def _load_ui_fonts(self) -> None:
        """Load a bar-menu serif for reading and a script face for titles."""
        self.font_body = self._load_font_file(("constan.ttf", "pala.ttf", "georgia.ttf"))
        self.font_title = self._load_font_file(("Gabriola.ttf", "palai.ttf", "constan.ttf"))
        if self.font_body is not None:
            TextNode.setDefaultFont(self.font_body)

    def _load_font_file(self, names: tuple[str, ...]):
        """Load the first available Windows font from a preference list."""
        folder = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        for name in names:
            path = os.path.realpath(os.path.join(folder, name))
            if not os.path.isfile(path):
                continue
            panda_path = Filename.fromOsSpecific(path).getFullpath()
            try:
                font = self.loader.loadFont(panda_path, pixelsPerUnit=60)
            except OSError:
                font = None
            if font is not None:
                return font
        return None

    def _build_hud(self) -> None:
        """Create the DirectGUI overlay."""
        self.hud = DirectFrame(frameColor=(0, 0, 0, 0), parent=self.aspect2d)
        self.vignette_frames = [
            DirectFrame(frameColor=(0.55, 0.02, 0.06, 0.0), frameSize=(-1.8, 1.8, 0.78, 1.05), pos=(0, 0, 0)),
            DirectFrame(frameColor=(0.55, 0.02, 0.06, 0.0), frameSize=(-1.8, 1.8, -1.05, -0.78), pos=(0, 0, 0)),
            DirectFrame(frameColor=(0.55, 0.02, 0.06, 0.0), frameSize=(-1.8, -1.35, -1.05, 1.05), pos=(0, 0, 0)),
            DirectFrame(frameColor=(0.55, 0.02, 0.06, 0.0), frameSize=(1.35, 1.8, -1.05, 1.05), pos=(0, 0, 0)),
        ]
        self.vignette_rgb = (0.55, 0.02, 0.06)
        self._vignette_clear = False

        self.fps_text = OnscreenText(
            text="0 FPS",
            parent=self.a2dBottomLeft,
            pos=(0.04, 0.045),
            scale=0.034,
            fg=(1.0, 1.0, 1.0, 1.0),
            shadow=(0, 0, 0, 0.75),
            align=TextNode.ALeft,
            mayChange=True,
            font=self.font_body,
        )
        self.fps_text.setBin("fixed", 80)
        self._build_scoreboard()
        if not self.show_fps:
            self.fps_text.hide()
        self.fps_timer = 0.0
        self.hint = OnscreenText(
            text="",
            pos=(0.0, -0.98),
            scale=0.042,
            fg=(0.92, 0.82, 0.70, 1.0),
            shadow=(0, 0, 0, 0.7),
            align=TextNode.ACenter,
            mayChange=True,
            font=self.font_body,
        )
        self.crosshair = OnscreenText(
            text="+",
            pos=(0.0, -0.02),
            scale=0.06,
            fg=(1.0, 0.9, 0.7, 0.9),
            align=TextNode.ACenter,
            mayChange=False,
        )
        self.crosshair.hide()

        self.status_panel = DirectFrame(
            frameColor=(0.04, 0.02, 0.03, 0.72),
            frameSize=(-0.74, 0.74, -0.11, 0.09),
            pos=(0, 0, -0.62),
        )
        self.status = OnscreenText(
            text="",
            pos=(0.0, -0.485),
            scale=0.046,
            fg=(1.0, 0.90, 0.72, 1.0),
            shadow=(0, 0, 0, 0.7),
            align=TextNode.ACenter,
            mayChange=True,
            font=self.font_title,
        )
        self.subtitle = OnscreenText(
            text="",
            pos=(0.0, -0.545),
            scale=0.030,
            fg=(0.92, 0.80, 0.84, 1.0),
            shadow=(0, 0, 0, 0.6),
            align=TextNode.ACenter,
            mayChange=True,
            font=self.font_body,
        )
        self.bonus_text = OnscreenText(
            text="",
            pos=(0.0, 0.755),
            scale=0.034,
            fg=(1.0, 0.86, 0.62, 1.0),
            shadow=(0, 0, 0, 0.65),
            align=TextNode.ACenter,
            mayChange=True,
            font=self.font_body,
        )
        self.bonus_text.hide()
        self.bonus_panel = DirectFrame(
            frameColor=(0.16, 0.08, 0.05, 0.96),
            frameSize=(-0.38, 0.38, -0.30, 0.32),
            pos=(-1.02, 0, -0.12),
        )
        DirectFrame(
            parent=self.bonus_panel,
            frameColor=(0.62, 0.38, 0.16, 1.0),
            frameSize=(-0.40, 0.40, -0.32, 0.34),
        )
        DirectFrame(
            parent=self.bonus_panel,
            frameColor=(0.12, 0.06, 0.04, 1.0),
            frameSize=(-0.36, 0.36, -0.28, 0.30),
        )
        self.bonus_title = DirectLabel(
            parent=self.bonus_panel,
            text="CHALLENGE BONUS",
            pos=(0, 0, 0.22),
            scale=0.036,
            text_fg=(1.0, 0.92, 0.62, 1.0),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.bonus_body = DirectLabel(
            parent=self.bonus_panel,
            text="",
            pos=(0, 0, -0.02),
            scale=0.040,
            text_fg=(1.0, 0.96, 0.86, 1.0),
            text_font=self.font_body,
            frameColor=(0, 0, 0, 0),
        )
        self.bonus_panel.hide()

        self.bar_panel = DirectFrame(
            frameColor=(0.05, 0.02, 0.04, 0.62),
            frameSize=(-0.48, 0.48, -0.22, 0.22),
            pos=(-0.92, 0, 0.74),
        )
        self.player_bar = DirectWaitBar(
            text="",
            value=0,
            range=STARTING_LIMIT,
            pos=(-0.92, 0, 0.86),
            scale=0.42,
            barColor=(0.95, 0.45, 0.18, 1.0),
            frameColor=(0.10, 0.05, 0.06, 0.92),
        )
        self.player_bar_label = DirectLabel(
            text="YOU  0/15",
            pos=(-0.92, 0, 0.78),
            scale=0.042,
            text_fg=(1, 0.9, 0.75, 1),
            text_font=self.font_body,
            frameColor=(0, 0, 0, 0),
            text_align=TextNode.ACenter,
        )
        self.femme_bar = DirectWaitBar(
            text="",
            value=0,
            range=FEMME_LIMITS[0],
            pos=(-0.92, 0, 0.68),
            scale=0.42,
            barColor=(0.85, 0.15, 0.32, 1.0),
            frameColor=(0.10, 0.05, 0.06, 0.92),
        )
        self.femme_bar_label = DirectLabel(
            text="FEMME  0/6",
            pos=(-0.92, 0, 0.60),
            scale=0.042,
            text_fg=(1, 0.75, 0.80, 1),
            text_font=self.font_body,
            frameColor=(0, 0, 0, 0),
            text_align=TextNode.ACenter,
        )

        self.stats = DirectLabel(
            text="",
            pos=(1.22, 0, 0.90),
            scale=0.038,
            text_fg=(0.95, 0.88, 0.72, 1),
            text_font=self.font_body,
            frameColor=(0.06, 0.03, 0.04, 0.72),
            frameSize=(-8.4, 0.4, -6.4, 1.1),
            text_align=TextNode.ARight,
            text_wordwrap=22,
        )

        self.hand_panel = DirectFrame(
            frameColor=(0.05, 0.02, 0.04, 0.28),
            frameSize=(-0.95, 0.95, -0.13, 0.13),
            pos=(0.0, 0, -0.90),
        )
        self.card_buttons: list[DirectButton] = []
        for i in range(HAND_LIMIT):
            btn = DirectButton(
                text="",
                scale=0.042,
                pos=(-1.15 + i * 0.29, 0, -0.90),
                frameSize=(-3.0, 3.0, -1.25, 1.35),
                frameColor=(
                    (0.28, 0.10, 0.14, 0.94),
                    (0.18, 0.07, 0.10, 0.90),
                    (0.40, 0.16, 0.18, 0.96),
                    (0.12, 0.06, 0.08, 0.70),
                ),
                text_fg=(1.0, 0.92, 0.78, 1.0),
                text_font=self.font_body,
                text_scale=0.62,
                command=self._on_card,
                extraArgs=[i],
                rolloverSound=None,
                clickSound=None,
            )
            btn.bind("enter", self._hover_card, [i])
            btn.bind("exit", self._leave_card)
            self.card_buttons.append(btn)

        self.glass_buttons: list[DirectButton] = []
        for i in range(CUPS_PER_DEAL):
            btn = DirectButton(
                text=f"GLASS {i + 1}",
                scale=0.048,
                pos=(-0.62 + i * 0.62, 0, -0.62),
                frameSize=(-4.4, 4.4, -0.85, 1.05),
                frameColor=(0.22, 0.10, 0.12, 0.92),
                text_fg=(1, 0.92, 0.8, 1),
                text_font=self.font_body,
                command=self._on_glass,
                extraArgs=[i],
                rolloverSound=None,
                clickSound=None,
            )
            btn.hide()
            self.glass_buttons.append(btn)

        self.glass_labels: list[OnscreenText] = []
        for _i in range(CUPS_PER_DEAL):
            label = OnscreenText(
                text="",
                pos=(0.0, -0.42),
                scale=0.08,
                fg=(1.0, 0.72, 0.92, 1.0),
                bg=(0.08, 0.02, 0.06, 0.55),
                shadow=(1.0, 0.4, 0.7, 0.8),
                align=TextNode.ACenter,
                mayChange=True,
                font=self.font_body,
            )
            label.hide()
            self.glass_labels.append(label)

        self.bottle_labels: list[OnscreenText] = []
        for _i in range(CUPS_PER_DEAL):
            label = OnscreenText(
                text="",
                pos=(0.0, 0.55),
                scale=0.038,
                fg=(1.0, 0.94, 0.90, 1.0),
                bg=(0.08, 0.02, 0.06, 0.82),
                shadow=(0, 0, 0, 0.7),
                align=TextNode.ACenter,
                mayChange=True,
                font=self.font_body,
            )
            label.hide()
            self.bottle_labels.append(label)

        self.lock_btn = DirectButton(
            text="LOCK IN",
            scale=0.055,
            pos=(1.22, 0, -0.70),
            frameSize=(-2.3, 2.3, -0.75, 0.95),
            frameColor=(0.50, 0.18, 0.10, 0.94),
            text_fg=(1, 0.93, 0.8, 1),
            text_font=self.font_title,
            command=self._on_lock_in,
            rolloverSound=None,
            clickSound=None,
        )
        self.change_btn = DirectButton(
            text="CHANGE",
            scale=0.055,
            pos=(1.22, 0, -0.86),
            frameSize=(-2.3, 2.3, -0.75, 0.95),
            frameColor=(0.32, 0.08, 0.16, 0.94),
            text_fg=(1, 0.86, 0.9, 1),
            text_font=self.font_title,
            command=self._on_change,
            rolloverSound=None,
            clickSound=None,
        )

        self.overlay = DirectFrame(
            frameColor=(0.03, 0.01, 0.03, 0.90),
            frameSize=(-1.22, 1.22, -0.82, 0.68),
            pos=(0, 0, 0),
        )
        self.overlay.hide()
        self.overlay_title = DirectLabel(
            parent=self.overlay,
            text="",
            pos=(0, 0, 0.52),
            scale=0.09,
            text_fg=(1, 0.88, 0.62, 1),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.overlay_body = DirectLabel(
            parent=self.overlay,
            text="",
            pos=(0, 0, 0.18),
            scale=0.045,
            text_fg=(0.95, 0.86, 0.80, 1),
            text_font=self.font_body,
            frameColor=(0, 0, 0, 0),
            text_wordwrap=36,
        )
        self.overlay_buttons: list[DirectButton] = []
        self.achievement_left = DirectLabel(
            parent=self.overlay,
            text="",
            pos=(-1.05, 0, 0.38),
            scale=0.038,
            text_fg=(0.95, 0.86, 0.80, 1),
            text_font=self.font_body,
            text_align=TextNode.ALeft,
            frameColor=(0, 0, 0, 0),
        )
        self.achievement_right = DirectLabel(
            parent=self.overlay,
            text="",
            pos=(0.08, 0, 0.38),
            scale=0.038,
            text_fg=(0.95, 0.86, 0.80, 1),
            text_font=self.font_body,
            text_align=TextNode.ALeft,
            frameColor=(0, 0, 0, 0),
        )
        self.achievement_left.hide()
        self.achievement_right.hide()

        self.quit_overlay = DirectFrame(
            frameColor=(0.02, 0.01, 0.02, 0.94),
            frameSize=(-0.72, 0.72, -0.38, 0.36),
            pos=(0, 0, 0),
        )
        self.quit_overlay.hide()
        self.quit_title = DirectLabel(
            parent=self.quit_overlay,
            text="Leave the stool?",
            pos=(0, 0, 0.16),
            scale=0.07,
            text_fg=(1, 0.88, 0.62, 1),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.quit_yes = DirectButton(
            parent=self.quit_overlay,
            text="LEAVE",
            scale=0.05,
            pos=(-0.28, 0, -0.2),
            frameSize=(-2.4, 2.4, -0.7, 0.9),
            frameColor=(0.42, 0.12, 0.12, 0.95),
            text_fg=(1, 0.92, 0.8, 1),
            text_font=self.font_title,
            command=self._quit,
            rolloverSound=None,
            clickSound=None,
        )
        self.quit_no = DirectButton(
            parent=self.quit_overlay,
            text="STAY",
            scale=0.05,
            pos=(0.28, 0, -0.2),
            frameSize=(-2.4, 2.4, -0.7, 0.9),
            frameColor=(0.18, 0.10, 0.12, 0.95),
            text_fg=(1, 0.92, 0.8, 1),
            text_font=self.font_title,
            command=self._cancel_quit,
            rolloverSound=None,
            clickSound=None,
        )
        self.lock_btn.hide()
        self.change_btn.hide()
        self._build_hand_glass()

    def _build_scoreboard(self) -> None:
        """Build the duel scoreboard and the top-left rule readout."""
        self.scoreboard = DirectFrame(
            frameColor=(0.20, 0.11, 0.06, 0.96),
            frameSize=(-0.34, 0.34, -0.48, 0.46),
            pos=(1.12, 0, 0.18),
        )
        DirectFrame(
            parent=self.scoreboard,
            frameColor=(0.46, 0.26, 0.12, 1.0),
            frameSize=(-0.37, 0.37, -0.51, 0.49),
        )
        DirectFrame(
            parent=self.scoreboard,
            frameColor=(0.14, 0.07, 0.04, 1.0),
            frameSize=(-0.32, 0.32, -0.46, 0.44),
        )
        self.score_femme_name = DirectLabel(
            parent=self.scoreboard,
            text="FEMME",
            pos=(-0.10, 0, 0.30),
            scale=0.036,
            text_fg=(1.0, 0.78, 0.86, 1.0),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.score_you_name = DirectLabel(
            parent=self.scoreboard,
            text="YOU",
            pos=(0.12, 0, 0.30),
            scale=0.036,
            text_fg=(0.78, 1.0, 0.78, 1.0),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.score_femme = DirectLabel(
            parent=self.scoreboard,
            text="0 / 6",
            pos=(-0.10, 0, 0.18),
            scale=0.048,
            text_fg=(1.0, 0.86, 0.92, 1.0),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.score_you = DirectLabel(
            parent=self.scoreboard,
            text="0 / 15",
            pos=(0.12, 0, 0.18),
            scale=0.048,
            text_fg=(0.86, 1.0, 0.86, 1.0),
            text_font=self.font_title,
            frameColor=(0, 0, 0, 0),
        )
        self.femme_meter = DirectFrame(
            parent=self.scoreboard,
            frameColor=(0.08, 0.03, 0.05, 1.0),
            frameSize=(-0.046, 0.046, 0.0, 0.58),
            pos=(-0.24, 0, -0.22),
        )
        self.femme_fill = DirectFrame(
            parent=self.femme_meter,
            frameColor=(0.72, 0.18, 0.62, 1.0),
            frameSize=(-0.038, 0.038, 0.0, 0.02),
            pos=(0, 0, 0),
        )
        self.you_meter = DirectFrame(
            parent=self.scoreboard,
            frameColor=(0.03, 0.06, 0.03, 1.0),
            frameSize=(-0.046, 0.046, 0.0, 0.58),
            pos=(0.24, 0, -0.22),
        )
        self.you_fill = DirectFrame(
            parent=self.you_meter,
            frameColor=(0.28, 0.78, 0.32, 1.0),
            frameSize=(-0.038, 0.038, 0.0, 0.02),
            pos=(0, 0, 0),
        )
        self.score_meta = DirectLabel(
            parent=self.scoreboard,
            text="",
            pos=(0.0, 0, -0.38),
            scale=0.028,
            text_fg=(0.95, 0.86, 0.70, 1.0),
            text_font=self.font_body,
            frameColor=(0, 0, 0, 0),
        )
        self.rule_readout = DirectLabel(
            text="",
            pos=(-1.28, 0, 0.92),
            scale=0.038,
            text_fg=(1.0, 0.86, 0.72, 1.0),
            text_font=self.font_body,
            text_align=TextNode.ALeft,
            frameColor=(0.05, 0.02, 0.03, 0.72),
            frameSize=(-0.2, 8.5, -1.6, 0.7),
        )
        self.scoreboard.hide()
        self.rule_readout.hide()

    def _build_hand_glass(self) -> None:
        """Build the first-person shot glass raised when the player drinks."""
        self.hand_glass = self.camera.attachNewNode("hand-glass")
        glass = make_tube("hand-glass-body", 0.055, 0.13, Vec4(0.86, 0.92, 0.98, 0.42), segments=16, radius_top=0.064)
        glass.reparentTo(self.hand_glass)
        glass.setTransparency(TransparencyAttrib.MAlpha)
        glass.setLightOff(1)
        glass.setDepthWrite(False)
        glass.setBin("fixed", 40)
        liquid = make_cylinder("hand-glass-liquid", 0.044, 0.07, Vec4(0.92, 0.28, 0.42, 0.92), segments=14)
        liquid.reparentTo(self.hand_glass)
        liquid.setZ(0.01)
        liquid.setTransparency(TransparencyAttrib.MAlpha)
        liquid.setLightOff(1)
        liquid.setBin("fixed", 41)
        self.hand_glass.setScale(0.62)
        self.hand_glass.setPos(0.30, 0.48, -0.16)
        self.hand_glass.hide()

    def _raise_hand_glass(self) -> None:
        """Lift the player's shot into the lower right, then lower it."""
        if self.hand_glass is None:
            return
        self.hand_glass.show()
        self.hand_glass.setScale(0.62)
        self.hand_glass.setPos(0.30, 0.48, -0.16)
        Sequence(
            LerpPosInterval(self.hand_glass, 0.22, Vec3(0.22, 0.56, -0.02), blendType="easeOut"),
            Wait(0.85),
            LerpPosInterval(self.hand_glass, 0.20, Vec3(0.30, 0.48, -0.16), blendType="easeIn"),
            Func(self.hand_glass.hide),
        ).start()

    def _bind_keys(self) -> None:
        """Bind keyboard shortcuts for cards and cup actions."""
        self.accept("escape", self._request_quit)
        self.accept("f3", self._toggle_fps)
        self.accept("mouse1", self._on_mouse_glass)
        self.accept("enter", self._on_lock_in)
        self.accept("space", self._stop_heaven_coin)
        self.accept("c", self._on_change)
        self.accept("q", self._on_glass, [0])
        self.accept("w", self._on_key_w)
        self.accept("e", self._on_key_e)
        self.accept("a", self._explore_hold, ["a"])
        self.accept("a-up", self._explore_release, ["a"])
        self.accept("s", self._explore_hold, ["s"])
        self.accept("s-up", self._explore_release, ["s"])
        self.accept("d", self._explore_hold, ["d"])
        self.accept("d-up", self._explore_release, ["d"])
        self.accept("arrow_left", self._explore_hold, ["left"])
        self.accept("arrow_left-up", self._explore_release, ["left"])
        self.accept("arrow_right", self._explore_hold, ["right"])
        self.accept("arrow_right-up", self._explore_release, ["right"])
        self.accept("arrow_up", self._explore_hold, ["forward"])
        self.accept("arrow_up-up", self._explore_release, ["forward"])
        self.accept("arrow_down", self._explore_hold, ["back"])
        self.accept("arrow_down-up", self._explore_release, ["back"])
        self.accept("w-up", self._explore_release, ["forward"])
        for i in range(HAND_LIMIT):
            self.accept(str(i + 1), self._on_card, [i])

    def _clear_overlay_buttons(self) -> None:
        """Destroy transient overlay buttons."""
        for btn in self.overlay_buttons:
            btn.destroy()
        self.overlay_buttons.clear()
        if getattr(self, "achievement_left", None) is not None:
            self.achievement_left.hide()
            self.achievement_right.hide()

    def _add_overlay_button(self, text: str, x: float, z: float, command: Callable, extra: Optional[list] = None) -> DirectButton:
        """Add a button to the modal overlay."""
        btn = DirectButton(
            parent=self.overlay,
            text=text,
            scale=0.05,
            pos=(x, 0, z),
            frameSize=(-3.4, 3.4, -0.75, 0.95),
            frameColor=(0.32, 0.12, 0.16, 0.95),
            text_fg=(1, 0.92, 0.8, 1),
            text_font=self.font_title,
            command=command,
            extraArgs=extra or [],
            rolloverSound=None,
            clickSound=None,
        )
        self.overlay_buttons.append(btn)
        return btn

    def _refresh_hints(self) -> None:
        """Show the controls that match the current beat."""
        if self.quit_open or not self.overlay.isHidden():
            self.hint.setText("")
            return
        self.hint.setPos(0.0, -0.98)
        if self.phase == "lineup":
            self.hint.setText("Lock In, or Change the bottles.")
            self.hint.setPos(0.0, -0.98)
        elif self.phase == "coin":
            self.hint.setText("Stop the coin.  Space or STOP.")
        elif self.phase in {"player", "check", "double_fist", "heaven", "blessing", "breakthrough"}:
            self.hint.setText("Click a glass, or press Q, W, or E.")
        elif self.phase == "explore":
            self.hint.setText("WASD to walk.  Mouse to look.  E to use.")
        else:
            self.hint.setText("")

    def _hover_card(self, index: int, _event=None) -> None:
        """Show a held card's rule while the pointer rests on it."""
        if index < 0 or index >= len(self.player.hand):
            return
        card = self.player.hand[index]
        self._set_status(card.name, card.description)

    def _leave_card(self, _event=None) -> None:
        """Restore the turn prompt after a card hover ends."""
        if self.phase == "lineup":
            spoken = dialogue.lineup_line(self.run_state.story_level, self.run_state.strong)
            self._set_status("The bottles", self.deck.combination_text(self.queue) + "\n" + spoken)
        elif self.phase == "player":
            self._set_status("Your glass", self.deck.summarize_hidden(self.queue))

    def _show_help(self) -> None:
        """Show the first-night rules."""
        self.phase = "help"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "THE SHOWDOWN"
        self.overlay_body["text"] = HOW_TO_PLAY
        self._add_overlay_button("BACK", 0.0, -0.62, self._show_intro)
        self.overlay.show()
        self._refresh_hud()

    def _show_endings(self) -> None:
        """List every ending and whether this save has reached it."""
        self.phase = "endings"
        self.busy = True
        self._clear_overlay_buttons()
        lines = []
        for ending_id, (title, _body) in progress.ENDINGS.items():
            mark = "found" if ending_id in self.meta.endings else "locked"
            lines.append(f"{title}  ({mark})")
        self.overlay_title["text"] = "ENDINGS OF THE NIGHT"
        self.overlay_body["text"] = "\n".join(lines)
        self.overlay_body["text_fg"] = (0.95, 0.86, 0.80, 1)
        self.overlay_body["text_scale"] = 0.9
        self._add_overlay_button("BACK", 0.0, -0.62, self._restore_intro_scale)
        self.overlay.show()
        self._refresh_hud()

    def _restore_intro_scale(self) -> None:
        """Return the ending list to the title screen."""
        self.overlay_body["text_scale"] = 1
        self.overlay_body["text_wordwrap"] = 36
        self.achievement_left.hide()
        self.achievement_right.hide()
        self._show_intro()

    def _build_audio(self) -> None:
        """Load original bar sounds for pours, glasses, cards, and the room."""
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sfx")
        os.makedirs(folder, exist_ok=True)
        marker = os.path.join(folder, "bar-sounds.v2")
        names = ("pour", "glass", "card", "bust", "click", "drink", "puke", "soul", "bar", "warn", "coin", "rule", "achieve")
        rewrite = not os.path.isfile(marker)
        for name in names:
            path = os.path.join(folder, f"{name}.wav")
            if rewrite or not os.path.isfile(path):
                self._write_bar_sound(path, name)
            try:
                sound = self.loader.loadSfx(Filename.fromOsSpecific(path))
            except Exception:
                sound = None
            if sound is not None:
                self.sounds[name] = sound
        if rewrite:
            with open(marker, "w", encoding="utf-8") as handle:
                handle.write("bar sounds\n")

    def _write_bar_sound(self, path: str, name: str) -> None:
        """Write one original bar sound as a mono WAV."""
        rate = 22050
        durations = {
            "pour": 0.42,
            "glass": 0.22,
            "card": 0.16,
            "bust": 0.55,
            "click": 0.07,
            "drink": 0.38,
            "puke": 0.62,
            "soul": 0.48,
            "bar": 3.6,
            "warn": 0.18,
            "coin": 0.28,
            "rule": 0.46,
            "achieve": 0.62,
        }
        duration = durations.get(name, 0.2)
        count = max(1, int(rate * duration))
        rng = random.Random(name)
        noise = 0.0
        with wave.open(path, "w") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(rate)
            frames = bytearray()
            for index in range(count):
                t = index / rate
                u = index / max(1, count - 1)
                env = min(1.0, index / 90.0) * min(1.0, (count - index) / (rate * (0.35 if name == "bar" else 0.12)))
                noise = noise * 0.72 + (rng.random() * 2.0 - 1.0) * 0.28
                sample = 0.0
                if name == "pour":
                    sample = noise * (0.55 - 0.25 * u) + 0.18 * math.sin(2.0 * math.pi * (220.0 - 80.0 * u) * t)
                elif name == "glass":
                    sample = math.sin(2.0 * math.pi * 1860.0 * t) * math.exp(-t * 18.0)
                    sample += 0.45 * math.sin(2.0 * math.pi * 2740.0 * t) * math.exp(-t * 26.0)
                    sample += 0.12 * noise * math.exp(-t * 30.0)
                elif name == "card":
                    sample = noise * math.exp(-t * 16.0) * 0.8
                    sample += 0.15 * math.sin(2.0 * math.pi * 640.0 * t) * math.exp(-t * 22.0)
                elif name == "click":
                    sample = noise * math.exp(-t * 48.0)
                elif name == "drink":
                    gulp = 0.5 + 0.5 * math.sin(2.0 * math.pi * 7.0 * t)
                    sample = math.sin(2.0 * math.pi * (140.0 - 40.0 * u) * t) * gulp * 0.55
                    sample += noise * 0.18 * gulp
                elif name == "puke" or name == "bust":
                    sample = math.sin(2.0 * math.pi * (78.0 - 20.0 * u) * t) * 0.45
                    sample += noise * (0.35 - 0.15 * u)
                elif name == "soul":
                    sample = math.sin(2.0 * math.pi * 520.0 * t) * math.exp(-t * 3.2)
                    sample += 0.4 * math.sin(2.0 * math.pi * 780.0 * t) * math.exp(-t * 4.0)
                elif name == "bar":
                    sample = 0.22 * math.sin(2.0 * math.pi * 55.0 * t)
                    sample += 0.08 * math.sin(2.0 * math.pi * 82.5 * t)
                    sample += noise * 0.10
                    sample += 0.04 * math.sin(2.0 * math.pi * 196.0 * t + math.sin(t * 1.7))
                elif name == "warn":
                    sample = math.sin(2.0 * math.pi * 920.0 * t) * math.exp(-t * 10.0)
                elif name == "coin":
                    sample = math.sin(2.0 * math.pi * 1480.0 * t) * math.exp(-t * 14.0)
                    sample += 0.7 * math.sin(2.0 * math.pi * 1980.0 * t) * math.exp(-max(0.0, t - 0.06) * 16.0)
                elif name == "rule":
                    sample = math.sin(2.0 * math.pi * 196.0 * t) * 0.4
                    sample += 0.3 * math.sin(2.0 * math.pi * 247.0 * t)
                    sample += 0.2 * math.sin(2.0 * math.pi * 294.0 * t)
                elif name == "achieve":
                    sample = math.sin(2.0 * math.pi * 392.0 * t) * math.exp(-t * 2.4)
                    sample += 0.6 * math.sin(2.0 * math.pi * 523.0 * t) * math.exp(-max(0.0, t - 0.08) * 2.6)
                    sample += 0.45 * math.sin(2.0 * math.pi * 784.0 * t) * math.exp(-max(0.0, t - 0.16) * 3.0)
                sample *= env * 0.55
                frames += struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767))
            handle.writeframes(frames)

    def _play_sound(self, name: str) -> None:
        """Play one loaded sound if audio is available."""
        sound = self.sounds.get(name)
        if sound is None:
            return
        try:
            sound.play()
        except Exception:
            return

    def _set_bar_ambience(self, on: bool) -> None:
        """Loop the bar room tone while the player walks the bar."""
        sound = self.sounds.get("bar")
        if sound is None:
            return
        try:
            if on:
                sound.setLoop(True)
                sound.play()
            else:
                sound.stop()
        except Exception:
            return

    def _set_room_light(self, room: str) -> None:
        """Give the bar, restroom, and back room their own light."""
        if hasattr(self, "arch_root") and self.phase == "explore":
            self.arch_root.hide()
        if room == "restroom":
            self.ambient_light.setColor(Vec4(0.06, 0.09, 0.11, 1.0))
            self.lamp_light.setColor(Vec4(0.55, 0.78, 0.95, 1.0))
            self.lamp_light_np.setPos(18.0, 0.2, 2.7)
            self.rim_light.setColor(Vec4(0.20, 0.42, 0.62, 1.0))
            self.back_light.setColor(Vec4(0.30, 0.55, 0.70, 1.0))
            self.fill_light.setColor(Vec4(0.10, 0.16, 0.22, 1.0))
            self.bar_fog.setColor(0.04, 0.06, 0.08)
            self.shelf_light.setColor(Vec4(0.12, 0.16, 0.20, 1.0))
            self.setBackgroundColor(0.03, 0.05, 0.07, 1.0)
        elif room == "chamber":
            self.ambient_light.setColor(Vec4(0.09, 0.03, 0.04, 1.0))
            self.lamp_light.setColor(Vec4(1.15, 0.42, 0.28, 1.0))
            self.lamp_light_np.setPos(-18.0, 0.4, 2.6)
            self.rim_light.setColor(Vec4(0.72, 0.10, 0.16, 1.0))
            self.back_light.setColor(Vec4(0.85, 0.18, 0.22, 1.0))
            self.fill_light.setColor(Vec4(0.22, 0.06, 0.08, 1.0))
            self.bar_fog.setColor(0.07, 0.02, 0.03)
            self.shelf_light.setColor(Vec4(0.16, 0.05, 0.06, 1.0))
            self.setBackgroundColor(0.05, 0.015, 0.02, 1.0)
        elif self.phase == "explore":
            self.ambient_light.setColor(Vec4(0.12, 0.08, 0.09, 1.0))
            self.lamp_light.setColor(Vec4(1.42, 0.96, 0.58, 1.0))
            self.lamp_light_np.setPos(0.0, 1.2, 5.05)
            self.rim_light.setColor(Vec4(0.34, 0.08, 0.12, 1.0))
            self.back_light.setColor(Vec4(0.42, 0.22, 0.16, 1.0))
            self.fill_light.setColor(Vec4(0.16, 0.18, 0.28, 1.0))
            self.bar_fog.setColor(0.045, 0.024, 0.042)
            self.shelf_light.setColor(Vec4(1.05, 0.68, 0.38, 1.0))
            self.setBackgroundColor(0.028, 0.016, 0.03, 1.0)
            if hasattr(self, "arch_root"):
                self.arch_root.hide()
        else:
            self._set_duel_light()

    def _set_duel_light(self) -> None:
        """Light the seated showdown from a pink back bar."""
        if hasattr(self, "arch_root"):
            self.arch_root.show()
        self.ambient_light.setColor(Vec4(0.05, 0.03, 0.05, 1.0))
        self.lamp_light.setColor(Vec4(0.38, 0.10, 0.20, 1.0))
        self.lamp_light_np.setPos(0.0, 1.1, 4.6)
        self.rim_light.setColor(Vec4(0.55, 0.08, 0.22, 1.0))
        self.back_light.setColor(Vec4(1.35, 0.28, 0.62, 1.0))
        self.fill_light.setColor(Vec4(0.08, 0.04, 0.08, 1.0))
        self.bar_fog.setColor(0.06, 0.02, 0.05)
        self.shelf_light.setColor(Vec4(1.45, 0.32, 0.72, 1.0))
        self.setBackgroundColor(0.04, 0.01, 0.035, 1.0)

    def _setup_picker(self) -> None:
        """Prepare a mouse ray for clicking glasses on the counter."""
        self.picker = CollisionTraverser("glass-picker")
        self.picker_queue = CollisionHandlerQueue()
        self.picker_ray = CollisionRay()
        ray_node = CollisionNode("glass-ray")
        ray_node.addSolid(self.picker_ray)
        ray_node.setFromCollideMask(BitMask32.bit(1))
        ray_node.setIntoCollideMask(BitMask32.allOff())
        self.picker_np = self.camera.attachNewNode(ray_node)
        self.picker.addCollider(self.picker_np, self.picker_queue)

    def _on_mouse_glass(self) -> None:
        """Pick the glass under the cursor when a glass choice is open."""
        if self.busy or self.quit_open or not self.overlay.isHidden():
            return
        if self.phase not in {"player", "check", "double_fist", "heaven", "blessing", "breakthrough"}:
            return
        if not self.mouseWatcherNode.hasMouse():
            return
        if self.mouseWatcherNode.getOverRegion() is not None:
            return
        mouse = self.mouseWatcherNode.getMouse()
        self.picker_ray.setFromLens(self.camNode, mouse.getX(), mouse.getY())
        self.picker.traverse(self.cup_root)
        if self.picker_queue.getNumEntries() <= 0:
            return
        self.picker_queue.sortEntries()
        picked = self.picker_queue.getEntry(0).getIntoNodePath()
        index = picked.getPythonTag("cup-index")
        if index is None and picked.getParent() is not None:
            index = picked.getParent().getPythonTag("cup-index")
        if index is None:
            return
        self._play_sound("click")
        self._on_glass(int(index))

    def _checkpoint(self) -> None:
        """Save a resumable night when the player is waiting on a choice."""
        if self.phase not in {"lineup", "player", "explore", "result", "rule", "discard", "bust", "draw", "round_win"}:
            return
        queue = []
        for cup in self.queue:
            queue.append({
                "name": cup.name,
                "potency": cup.potency,
                "revealed": cup.revealed,
                "tier": cup.tier,
                "mystery": cup.mystery,
                "deals_card": cup.deals_card,
            })
        progress.write_run({
            "phase": self.phase,
            "run": progress.run_to_dict(self.run_state),
            "player": {
                "overload": self.player.overload,
                "lives": self.player.lives,
                "coins": self.player.coins,
                "hand": [card.effect_id for card in self.player.hand],
            },
            "femme": {
                "overload": self.femme.overload,
                "limit": self.femme.limit,
            },
            "queue": queue,
            "house_rules": list(self.house_rules),
            "femme_drinks": self.femme_drinks,
            "next_rule_at": self.next_rule_at,
            "free_changes": self.free_changes,
            "limit_extra": self.limit_extra,
            "card_discount": self.card_discount,
            "coin_bonus": self.coin_bonus,
            "allowed_card": self.allowed_card,
            "astaquila_abv": self.astaquila_abv,
            "queued_card": self.queued_card,
            "kiss_used": self.kiss_used,
            "doping_level": self.doping_level,
            "liver_bonus": self.liver_bonus,
            "liver_turns": self.liver_turns,
            "buzz_bonus": self.buzz_bonus,
            "buzz_turns": self.buzz_turns,
            "hell_level": self.meta.player_level,
            "hell_xp": self.meta.xp,
            "explore_room": self.explore_room,
            "explore_pos": [self.explore_pos.x, self.explore_pos.y, self.explore_pos.z],
            "explore_h": self.explore_h,
            "cards_closed": self.cards_closed,
            "half_fist": self.half_fist,
            "kiss_armed": self.kiss_armed,
            "kiss_level": self.kiss_level,
            "kiss_played_turn": self.kiss_played_turn,
            "changes_this_turn": self.changes_this_turn,
            "paid_changes_this_turn": self.paid_changes_this_turn,
            "pending_rules": list(self.pending_rules),
            "pending_cards": [card.effect_id for card in self.pending_cards],
            "pending_card": None if self.pending_card is None else self.pending_card.effect_id,
            "result_player": list(self.result_player),
            "result_femme": list(self.result_femme),
            "bunny_spot": None if "bunny" not in self.hotspots else [
                self.hotspots["bunny"].x,
                self.hotspots["bunny"].y,
                self.hotspots["bunny"].z,
            ],
        })

    def _continue_run(self) -> None:
        """Resume the unfinished night saved at the last stable choice."""
        data = progress.load_run()
        if data is None:
            self._show_intro()
            return
        self.run_state = progress.run_from_dict(data.get("run", {}))
        if self.run_state.story_level >= 5:
            self.meta.player_level = max(1, min(20, int(data.get("hell_level", 1))))
            self.meta.xp = max(0, int(data.get("hell_xp", 0)))
        player = data.get("player", {})
        if self.run_state.story_level >= 5:
            self.meta.coins = int(player.get("coins", self.meta.coins))
        self.player = Contestant(
            "You",
            int(player.get("overload", 0)),
            STARTING_LIMIT,
            int(player.get("lives", 1)),
            int(player.get("coins", self.meta.coins)),
            [],
        )
        self.player.hand = [make_card(effect_id) for effect_id in player.get("hand", []) if effect_id in progress.CARD_INFO]
        femme = data.get("femme", {})
        self.femme = Contestant("Femme Soule", int(femme.get("overload", 0)), int(femme.get("limit", 6)), 1, 0, [])
        self.house_rules = [str(rule) for rule in data.get("house_rules", []) if rule in HOUSE_RULES]
        self.femme_drinks = int(data.get("femme_drinks", 0))
        self.next_rule_at = int(data.get("next_rule_at", 3))
        self.free_changes = int(data.get("free_changes", 0))
        self.limit_extra = int(data.get("limit_extra", 0))
        self.card_discount = int(data.get("card_discount", 0))
        self.coin_bonus = int(data.get("coin_bonus", 1))
        self.allowed_card = data.get("allowed_card")
        self.astaquila_abv = data.get("astaquila_abv")
        self.queued_card = data.get("queued_card")
        self.kiss_used = bool(data.get("kiss_used", False))
        self.doping_level = int(data.get("doping_level", 0))
        self.liver_bonus = int(data.get("liver_bonus", 0))
        self.liver_turns = int(data.get("liver_turns", 0))
        self.buzz_bonus = int(data.get("buzz_bonus", 0))
        self.buzz_turns = int(data.get("buzz_turns", 0))
        self.cards_closed = bool(data.get("cards_closed", False))
        self.half_fist = bool(data.get("half_fist", False))
        self.kiss_armed = bool(data.get("kiss_armed", False))
        self.kiss_level = int(data.get("kiss_level", 1))
        self.kiss_played_turn = bool(data.get("kiss_played_turn", False))
        self.changes_this_turn = int(data.get("changes_this_turn", 0))
        self.paid_changes_this_turn = int(data.get("paid_changes_this_turn", 0))
        self.pending_rules = [str(rule) for rule in data.get("pending_rules", []) if str(rule) in HOUSE_RULES]
        self.pending_rule = self.pending_rules[0] if self.pending_rules else None
        self.pending_cards = [make_card(effect_id) for effect_id in data.get("pending_cards", []) if effect_id in progress.CARD_INFO]
        pending_card = data.get("pending_card")
        self.pending_card = make_card(pending_card) if pending_card in progress.CARD_INFO else None
        self.result_player = [int(index) for index in data.get("result_player", [])]
        self.result_femme = [int(index) for index in data.get("result_femme", [])]
        self._sync_player()
        if self.run_state.cursed >= 3:
            self.player.lives = 0
        self.overlay.hide()
        self._clear_overlay_buttons()
        self._clear_explore()
        phase = data.get("phase")
        if phase == "explore":
            room = str(data.get("explore_room", "bar"))
            self._begin_explore(room)
            pos = data.get("explore_pos", [0.0, -3.8, 1.62])
            self.explore_pos = Vec3(float(pos[0]), float(pos[1]), float(pos[2]))
            self.explore_h = float(data.get("explore_h", 0.0))
            self.camera.setPos(self.explore_pos)
            self.camera.setHpr(self.explore_h, 0.0, 0.0)
            spot = data.get("bunny_spot")
            if isinstance(spot, list) and len(spot) == 3:
                self._show_bunny(Vec3(float(spot[0]), float(spot[1]), float(spot[2])))
            else:
                self.hotspots.pop("bunny", None)
                self._clear_bunny()
            self._checkpoint()
            return
        self.queue = []
        for item in data.get("queue", []):
            cup = Cup(str(item.get("name", "Hellmouth")), int(item.get("potency", 1)), bool(item.get("revealed", False)), int(item.get("tier", 1)))
            cup.mystery = bool(item.get("mystery", False))
            cup.deals_card = bool(item.get("deals_card", True))
            self.queue.append(cup)
        if len(self.queue) != CUPS_PER_DEAL:
            self._start_round()
            return
        if phase == "lineup":
            for cup in self.queue:
                cup.revealed = True
            self._enter_lineup()
            return
        self._spawn_cups(drop=False)
        if phase == "result":
            femme_index = self.result_femme[0] if self.result_femme else 0
            self.after_cards = self._after_cards_continue
            if self.pending_cards or self.pending_card is not None:
                self.phase = "result"
                self.busy = True
                self._offer_next_card()
            else:
                self._after_drinks(self.result_player, femme_index, self.result_femme or None)
            return
        if phase == "rule" and self.pending_rules:
            self._show_rule_screen()
            return
        if phase == "discard" and self.pending_card is not None:
            self._show_discard_overlay()
            return
        if phase == "bust":
            self._resume_bust_screen()
            return
        if phase == "draw":
            self._resume_draw_screen()
            return
        if phase == "round_win":
            self._begin_explore("bar")
            return
        self._enter_pick()

    def _set_status(self, text: str, subtitle: str = "") -> None:
        """Update the center-top status lines."""
        self.status.setText(text)
        self.subtitle.setText(subtitle)

    def _refresh_hud(self) -> None:
        """Refresh bars, stats, cards, and action buttons."""
        p_limit = max(1, self.player.limit)
        f_limit = max(1, self.femme.limit)
        self.player_bar["range"] = p_limit
        self.player_bar["value"] = min(p_limit, max(0, self.player.overload))
        self.femme_bar["range"] = f_limit
        self.femme_bar["value"] = min(f_limit, max(0, self.femme.overload))
        self.player_bar_label["text"] = f"YOU  {self.player.overload}/{self.player.limit}"
        self.femme_bar_label["text"] = f"FEMME  {self.femme.overload}/{self.femme.limit}"
        rule_name = ", ".join(HOUSE_RULES[rule_id][0] for rule_id in self.house_rules) or "none yet"
        rule_label = "Rules" if len(self.house_rules) > 1 else "Rule"
        story = f"Hell {self.run_state.hell_round}" if self.run_state.story_level >= 5 else f"Level {self.run_state.story_level}  Round {self.run_state.round_number}/3"
        self.stats["text"] = (
            f"{story}\n"
            f"LEVEL {self.meta.player_level}\n"
            f"{rule_label} {rule_name}\n"
            f"Coins {self.player.coins}\n"
            f"Candles {self.player.lives}"
        )
        self._refresh_scoreboard(story, rule_label, rule_name)
        self._place_femme_for_view()
        self._place_status_for_view()
        duel = self.phase != "explore"
        self.bar_panel.hide()
        self.player_bar.hide()
        self.femme_bar.hide()
        self.player_bar_label.hide()
        self.femme_bar_label.hide()
        self.stats.hide()
        self.scoreboard.show()
        if duel:
            self.rule_readout.show()
        else:
            self.rule_readout.hide()
        if duel and self.phase == "lineup" and not self.busy:
            base, type_bonus, special, total = progress.challenge_bonus(self.queue, self._coin_scale())
            self.bonus_body["text"] = (
                f"Base   {base}\nType   x{type_bonus:g}\nSpecial   {special}\n+{total} coins"
            )
            self.bonus_panel.show()
        else:
            self.bonus_panel.hide()
        self.bonus_text.hide()
        self._refresh_hud_controls()

    def _refresh_scoreboard(self, story: str, rule_label: str, rule_name: str) -> None:
        """Write intoxication, bars, and the small duel readout."""
        self.score_femme["text"] = f"{self.femme.overload} / {self.femme.limit}"
        self.score_you["text"] = f"{self.player.overload} / {self.player.limit}"
        femme_ratio = min(1.0, max(0.0, self.femme.overload / float(max(1, self.femme.limit))))
        you_ratio = min(1.0, max(0.0, self.player.overload / float(max(1, self.player.limit))))
        self.femme_fill["frameSize"] = (-0.038, 0.038, 0.0, max(0.03, 0.58 * femme_ratio))
        self.you_fill["frameSize"] = (-0.038, 0.038, 0.0, max(0.03, 0.58 * you_ratio))
        self.score_meta["text"] = (
            f"{story}\nLEVEL {self.meta.player_level}\nCoins {self.player.coins}   Candles {self.player.lives}"
        )
        self.rule_readout["text"] = f"Femme's rule\n{rule_label}: {rule_name}"

    def _refresh_hud_controls(self) -> None:
        modal = self.quit_open or (not self.overlay.isHidden()) or self.phase in {
            "round_win",
            "bust",
            "draw",
            "ending",
            "rule",
            "discard",
            "explore",
        }
        card_phase = (not self.busy) and self.phase == "player" and not modal
        for i, btn in enumerate(self.card_buttons):
            if (not modal) and i < len(self.player.hand):
                card = self.player.hand[i]
                unlocked_level = progress.card_level_for(card.effect_id, self.run_state.basic_level, self._sin_card_levels())
                overload = self.player.overload + self.card_discount
                playable = progress.play_level(
                    card.effect_id,
                    unlocked_level,
                    overload,
                    self.player.limit,
                    "fog" in self.house_rules,
                )
                need = progress.requirement_text(
                    card.effect_id,
                    unlocked_level,
                    overload,
                    self.player.limit,
                    "fog" in self.house_rules,
                )
                btn["text"] = card.name if playable else f"{card.name}\n({need})"
                btn["state"] = "normal" if card_phase and playable and not self.cards_closed else "disabled"
                btn.show()
            else:
                btn.hide()
        if modal:
            self.hand_panel.hide()
        else:
            self.hand_panel.show()

        lineup = (not self.busy) and self.phase == "lineup" and not modal
        self.lock_btn["state"] = "normal" if lineup else "disabled"
        self.change_btn["state"] = "normal" if lineup else "disabled"
        if lineup:
            self.lock_btn.show()
            self.change_btn.show()
            cost = self._change_cost()
            self.change_btn["text"] = "CHANGE" if cost == 0 else f"CHANGE {cost}"
        else:
            self.lock_btn.hide()
            self.change_btn.hide()

        pick_phase = (not self.busy) and self.phase in {
            "player",
            "check",
            "double_fist",
            "heaven",
            "blessing",
            "breakthrough",
        } and not modal
        for btn in self.glass_buttons:
            btn.hide()

        for i, view in enumerate(self.cup_views):
            active = pick_phase and (
                self.phase != "double_fist" or self.pick_first is None or self.pick_first == i
            )
            view.set_highlight(active)
            view.refresh()
        self._refresh_glass_labels()
        self._refresh_bottle_labels()
        self._refresh_hints()
        if self.phase == "explore" and self.overlay.isHidden() and not self.quit_open:
            self.crosshair.show()
        else:
            self.crosshair.hide()

    def _refresh_bottle_labels(self) -> None:
        """Put each lineup bottle's name and strength under the bottle, clear of Femme."""
        show = self.phase == "lineup" and self.overlay.isHidden() and not self.quit_open
        children = list(self.bottle_root.getChildren()) if hasattr(self, "bottle_root") else []
        if not show or not children:
            for label in getattr(self, "bottle_labels", []):
                label.hide()
            return
        aspect = self.getAspectRatio()
        for i, label in enumerate(self.bottle_labels):
            if i >= len(children) or i >= len(self.queue):
                label.hide()
                continue
            cup = self.queue[i]
            label.setText(f"{cup.name}  {abs(cup.potency)}")
            world = children[i].getPos(self.render) + Vec3(0.0, -0.12, -0.08)
            cam_point = self.cam.getRelativePoint(self.render, world)
            projected = Point2()
            if self.camLens.project(cam_point, projected):
                label.setPos(projected.x * aspect, projected.y - 0.02)
                label.show()
            else:
                label.hide()

    def _refresh_glass_labels(self) -> None:
        """Place each glass strength on the counter, clear of Femme."""
        modal = not self.overlay.isHidden()
        if modal or not self.cup_views:
            if not self._labels_hidden:
                for label in self.glass_labels:
                    label.hide()
                self._labels_hidden = True
            return
        self._labels_hidden = False
        aspect = self.getAspectRatio()
        for i, label in enumerate(self.glass_labels):
            if i >= len(self.cup_views):
                label.hide()
                continue
            cup = self.cup_views[i].cup
            if cup.revealed:
                sign = "+" if cup.potency > 0 else ""
                text = f"{sign}{cup.potency}"
            else:
                text = "?"
            if label.getText() != text:
                label.setText(text)
            world = self.cup_views[i].root.getPos(self.render) + Vec3(0.0, -0.42, -0.18)
            cam_point = self.cam.getRelativePoint(self.render, world)
            projected = Point2()
            if self.camLens.project(cam_point, projected):
                label.setPos(projected.x * aspect, projected.y - 0.035)
                label.show()
            else:
                label.hide()

    # -- Scene cups ---------------------------------------------------------

    def _clear_cups(self) -> None:
        """Remove every cup node from the scene."""
        for view in self.cup_views:
            view.destroy()
        self.cup_views.clear()
        for child in list(self.cup_root.getChildren()):
            child.removeNode()

    def _clear_bottles(self) -> None:
        """Remove the lineup bottles."""
        for child in list(self.bottle_root.getChildren()):
            child.removeNode()

    def _show_bottles(self) -> None:
        """Show the current combination as three bottles above the counter."""
        self._clear_cups()
        self._clear_bottles()
        count = len(self.queue)
        spacing = 1.05
        start = -spacing * (max(1, count) - 1) * 0.5
        for i, cup in enumerate(self.queue):
            root = self.bottle_root.attachNewNode(f"bottle-{i}")
            root.setPos(start + i * spacing, 5.05, 2.42)
            color = liquid_color(cup)
            body = make_cylinder(
                f"combo-bottle-{i}",
                0.13,
                0.40,
                Vec4(min(1.0, color.x + 0.12), min(1.0, color.y + 0.08), min(1.0, color.z + 0.10), 0.92),
                segments=16,
                radius_top=0.10,
            )
            body.reparentTo(root)
            body.setTransparency(TransparencyAttrib.MAlpha)
            body.setLightOff(1)
            body.setDepthWrite(False)
            body.setDepthTest(False)
            body.setBin("fixed", 46)
            neck = make_cylinder(f"combo-neck-{i}", 0.042, 0.16, Vec4(0.86, 0.90, 0.96, 0.7), segments=12)
            neck.reparentTo(root)
            neck.setZ(0.26)
            neck.setTransparency(TransparencyAttrib.MAlpha)
            neck.setLightOff(1)
            neck.setDepthWrite(False)
            neck.setDepthTest(False)
            neck.setBin("fixed", 46)
        self._refresh_hud()

    def _spawn_cups(self, drop: bool = True) -> None:
        """Create cup views for the current queue."""
        self._clear_cups()
        count = len(self.queue)
        mat = make_box("glass-mat", 2.35, 0.72, 0.02, Vec4(0.05, 0.03, 0.04, 1.0))
        mat.reparentTo(self.cup_root)
        mat.setPos(0.0, CUP_Y, COUNTER_Z + 0.01)
        for i, cup in enumerate(self.queue):
            view = CupView(self.cup_root, cup, self.glass_shader)
            pos = cup_slot_pos(i, count)
            if drop:
                view.root.setPos(pos.x, pos.y, pos.z + 1.6)
            else:
                view.root.setPos(pos)
            collider = view.root.attachNewNode(CollisionNode(f"cup-hit-{i}"))
            collider.node().addSolid(CollisionSphere(0.0, 0.0, 0.02, 0.20))
            collider.node().setIntoCollideMask(BitMask32.bit(1))
            collider.setPythonTag("cup-index", i)
            self.cup_views.append(view)
        self._refresh_hud()

    # -- Run / round flow ---------------------------------------------------

    def _coin_scale(self) -> int:
        """Return the coin multiplier from the active house rules."""
        scale = 1
        if "double" in self.house_rules:
            scale *= 2
        if "triple" in self.house_rules:
            scale *= 3
        return scale * self.coin_bonus

    def _sin_card_levels(self) -> dict[str, int]:
        """Return unlocked card levels for each sin family."""
        levels = {}
        for family in progress.SIN_FAMILIES:
            tier = self.run_state.sin_tier.get(family, 0)
            levels[family] = 1 if tier < 1 else min(4, tier)
        return levels

    def _drink_multiplier(self) -> int:
        """Return the strength multiplier from Double or Triple."""
        if "triple" in self.house_rules:
            return 3
        if "double" in self.house_rules:
            return 2
        return 1

    def _persist(self) -> None:
        """Save coins, player LEVEL, and endings. A Hell run leaves the story save alone."""
        if self.run_state.story_level >= 5 and self.run_state.story_coins >= 0:
            self.meta.coins = self.player.coins
            hell_coins = self.meta.coins
            hell_level = self.meta.player_level
            hell_xp = self.meta.xp
            self.meta.coins = self.run_state.story_coins
            self.meta.player_level = self.run_state.story_player_level
            self.meta.xp = self.run_state.story_xp
            progress.write_meta(self.meta)
            self.meta.coins = hell_coins
            self.meta.player_level = hell_level
            self.meta.xp = hell_xp
            return
        self.meta.coins = self.player.coins
        progress.write_meta(self.meta)

    def _request_quit(self) -> None:
        """Ask before leaving the bar."""
        if self.quit_open:
            self._cancel_quit()
            return
        self.quit_open = True
        self._quit_overlay_was_shown = not self.overlay.isHidden()
        self.overlay.hide()
        self.quit_overlay.show()
        self._refresh_hud()

    def _cancel_quit(self) -> None:
        """Close the leave prompt and keep playing."""
        self.quit_open = False
        self.quit_overlay.hide()
        if self._quit_overlay_was_shown:
            self.overlay.show()
        self._refresh_hud()

    def _quit(self) -> None:
        """Save persistent progress and close the game."""
        self._checkpoint()
        self._persist()
        sys.exit()

    def _toggle_fps(self) -> None:
        """Show or hide the frame-rate readout."""
        self.show_fps = not self.show_fps
        if self.show_fps:
            self.fps_text.show()
        else:
            self.fps_text.hide()

    def _sync_player(self) -> None:
        """Refresh Limit and hand size from LEVEL and swallowed souls."""
        self.player.limit = progress.run_limit(self.meta, self.run_state, self.limit_extra)
        self.player.hand_limit = progress.hand_size(self.meta, self.run_state)

    def _rule_gap(self) -> int:
        """Return how many Femme drinks bring the next house rule."""
        if "triple" in self.house_rules:
            return 1
        if "double" in self.house_rules:
            return 2
        return 3

    def _change_step(self) -> int:
        """Return the coin step for one paid Change."""
        if self.run_state.story_level >= 5:
            return 60 if self.run_state.hell_round > 10 else 50
        level = max(1, min(4, self.run_state.story_level))
        return CHANGE_COSTS[level]

    def _change_cost(self) -> int:
        """First Change each turn is free. Later paid Changes rise by one step."""
        if self.free_changes > 0 or self.changes_this_turn == 0:
            return 0
        return self._change_step() * (self.paid_changes_this_turn + 1) * self._coin_scale()

    def _rule_cost(self, rule_id: str) -> int:
        """Return the coin price to reject a proposed house rule."""
        return HOUSE_RULES[rule_id][1] * self._coin_scale()

    def _card_pool(self) -> list[str]:
        """Return the cards Chaos Trick and Resetting Shot may deal."""
        pool = ["check", "double_fist", "cool_off"]
        for family, (_title, _drink, effect) in progress.SIN_FAMILIES.items():
            if self.run_state.sin_tier.get(family, 0) >= 1:
                pool.append(effect)
        return pool

    def _unlock(self, achievement_id: str) -> None:
        """Unlock a local achievement and show a short notice."""
        title = progress.unlock_achievement(self.meta, achievement_id)
        if not title:
            return
        self._persist()
        self._play_sound("achieve")
        if self.achievement_notice is None:
            self.achievement_notice = OnscreenText(
                text="",
                pos=(0.0, 0.78),
                scale=0.055,
                fg=(1.0, 0.92, 0.72, 1.0),
                align=TextNode.ACenter,
                mayChange=True,
            )
        self.achievement_notice.setText(f"Achievement  {title}")
        self.taskMgr.remove("achievement-notice")
        self.taskMgr.doMethodLater(2.4, self._hide_achievement_notice, "achievement-notice")

    def _hide_achievement_notice(self, task: Task) -> int:
        """Clear the achievement notice."""
        if self.achievement_notice is not None:
            self.achievement_notice.setText("")
        return Task.done

    def _note_coins(self) -> None:
        """Unlock Flat Broke when a spend leaves exactly zero coins."""
        if self.player.coins == 0:
            self._unlock("flat_broke")

    def _show_rule_screen(self) -> None:
        """Show Femme's proposed rule, with View Hand, Accept, and Change."""
        self.phase = "rule"
        self.busy = True
        cost = self._pending_rule_cost()
        lines = []
        for rule_id in self.pending_rules:
            name, _rule_cost, detail = HOUSE_RULES[rule_id]
            lines.append(f"{name}: {detail}")
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "FEMME'S RULE"
        kept = ", ".join(HOUSE_RULES[rule_id][0] for rule_id in self.house_rules)
        extra = f"\nAlready in play: {kept}." if kept else ""
        names = ", ".join(HOUSE_RULES[rule_id][0] for rule_id in self.pending_rules)
        self.overlay_body["text"] = (
            dialogue.rule_line(names) + "\n" + "\n".join(lines) + extra
            + f"\nChange costs {cost} coins and draws another rule. It can land on the same one."
        )
        self._add_overlay_button("VIEW HAND", 0.0, -0.22, self._view_rule_hand)
        self._add_overlay_button("ACCEPT", -0.42, -0.46, self._accept_rule)
        self._add_overlay_button(f"CHANGE  ({cost})", 0.42, -0.46, self._change_rule)
        self.overlay.show()
        self._refresh_hud()

    def _view_rule_hand(self) -> None:
        """Show the current hand before the player accepts or changes a rule."""
        if self.phase != "rule":
            return
        self.phase = "view_hand"
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "YOUR HAND"
        if not self.player.hand:
            body = "Your hand is empty."
        else:
            body = "\n".join(f"{card.name}: {card.description}" for card in self.player.hand)
        self.overlay_body["text"] = body
        self._add_overlay_button("BACK", 0.0, -0.52, self._show_rule_screen)
        self.overlay.show()
        self._refresh_hud()

    def _start_heaven_coin(self, glass_index: int, hand_index: int, level: int) -> None:
        """Start the Heaven or Hell coin. Higher levels spin it slower."""
        self.heaven_glass = (glass_index, hand_index, level)
        self.heaven_level = level
        self.heaven_face = "Water"
        self.phase = "coin"
        self.busy = False
        self.target_card = None
        self._play_sound("coin")
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "HEAVEN OR HELL"
        self.overlay_body["text"] = self._heaven_coin_text()
        self._add_overlay_button("STOP", 0.0, -0.42, self._stop_heaven_coin)
        self.overlay.show()
        self._show_femme((40, 41, 42), hold=2.4)
        speed = (1.0, 0.5, 0.25, 0.10)[max(1, min(4, level)) - 1]
        delay = 0.16 / speed
        self.taskMgr.remove("heaven-coin")
        self.taskMgr.doMethodLater(delay, self._flip_heaven_coin, "heaven-coin")
        self._set_status("Heaven or Hell", "Water")
        self._refresh_hud()

    def _heaven_coin_text(self) -> str:
        """Describe the spinning coin and the face that is showing."""
        mark = "O" if self.heaven_face == "Water" else "X"
        return f"The coin is spinning.\n[ {mark} ]  {self.heaven_face}\nStop it on Water or Hellspirytus."

    def _flip_heaven_coin(self, task: Task) -> int:
        """Flip the spinning coin to the other face."""
        if self.phase != "coin":
            return Task.done
        self.heaven_face = "Hellspirytus" if self.heaven_face == "Water" else "Water"
        self.overlay_body["text"] = self._heaven_coin_text()
        self._set_status("Heaven or Hell", self.heaven_face)
        self._play_sound("coin")
        speed = (1.0, 0.5, 0.25, 0.10)[max(1, min(4, self.heaven_level)) - 1]
        task.delayTime = 0.16 / speed
        return Task.again

    def _stop_heaven_coin(self) -> None:
        """Apply the coin face that is showing when the player stops it."""
        if self.phase != "coin" or self.heaven_glass is None:
            return
        self.taskMgr.remove("heaven-coin")
        glass_index, hand_index, _level = self.heaven_glass
        self.heaven_glass = None
        if 0 <= hand_index < len(self.player.hand):
            self.player.hand.pop(hand_index)
        cup = self.queue[glass_index]
        if self.heaven_face == "Water":
            cup.name = "Water"
            cup.potency = -3
        else:
            cup.name = "Hellspirytus"
            cup.potency = 9 * self._drink_multiplier()
        cup.deals_card = False
        cup.revealed = True
        if cup.potency >= 99:
            self._unlock("ninety_nine")
        self.overlay.hide()
        self._clear_overlay_buttons()
        self._show_femme((40, 41, 42), hold=0.8)
        self._enter_pick("Heaven or Hell", f"Glass {glass_index + 1} is now {cup.name} ({cup.potency}).")

    def _show_achievements(self) -> None:
        """List every local achievement and whether this save has it."""
        self.phase = "achievements"
        self.busy = True
        self._clear_overlay_buttons()
        found = len(self.meta.achievements)
        entries = []
        for achievement_id, (title, _detail) in progress.ACHIEVEMENTS.items():
            mark = "found" if achievement_id in self.meta.achievements else "locked"
            entries.append(f"{title} ({mark})")
        split = (len(entries) + 1) // 2
        self.overlay_title["text"] = f"ACHIEVEMENTS   {found} / {len(progress.ACHIEVEMENTS)}"
        self.overlay_body["text"] = ""
        self.overlay_body["text_scale"] = 0.8
        self.achievement_left["text"] = "\n".join(entries[:split])
        self.achievement_right["text"] = "\n".join(entries[split:])
        self.achievement_left.show()
        self.achievement_right.show()
        self._add_overlay_button("BACK", 0.0, -0.68, self._restore_intro_scale)
        self.overlay.show()
        self._refresh_hud()

    def _choose_difficulty(self, hell: bool = False) -> None:
        """Ask for Straight or Strong before a new night."""
        self.pending_hell = bool(hell)
        self.phase = "difficulty"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "THE DOSE"
        self.overlay_body["text"] = "Straight keeps Femme's usual Limit.\nStrong raises her Limit and slows your LEVEL."
        self._add_overlay_button("STRAIGHT", -0.42, -0.42, self._start_chosen_run, [False])
        self._add_overlay_button("STRONG", 0.42, -0.42, self._start_chosen_run, [True])
        self.overlay.show()
        self._refresh_hud()

    def _start_chosen_run(self, strong: bool = False) -> None:
        """Start the night at the chosen dose."""
        self.pending_strong = bool(strong)
        self._new_run(hell=self.pending_hell)

    def _restore_story_progress(self) -> None:
        """Put story coins and LEVEL back after a 99 Showdowns run."""
        if self.run_state.story_coins < 0:
            return
        self.meta.coins = self.run_state.story_coins
        self.meta.player_level = self.run_state.story_player_level
        self.meta.xp = self.run_state.story_xp
        self.player.coins = self.meta.coins

    def _new_run(self, hell: bool = False) -> None:
        """Start a story run. Coins and player LEVEL stay."""
        if self.run_state.story_level >= 5:
            self._restore_story_progress()
        self.meta.coins = self.player.coins if self.phase not in {"intro", "difficulty", "ending"} else self.meta.coins
        self.run_state = progress.RunState()
        self.run_state.strong = bool(self.pending_strong)
        if hell:
            self.run_state.story_coins = self.meta.coins
            self.run_state.story_player_level = self.meta.player_level
            self.run_state.story_xp = self.meta.xp
            self.run_state.story_level = 5
            self.run_state.hell_round = 1
            self.meta.coins = 300
            self.meta.player_level = 1
            self.meta.xp = 0
        self.player = Contestant("You", 0, STARTING_LIMIT, progress.candles_for_level(self.meta.player_level), self.meta.coins, [])
        self._unlock("engagement" if hell else "first_toast")
        self.femme = Contestant("Femme Soule", 0, FEMME_LIMITS[0], 1, 0, [])
        self._sync_player()
        self.round_number = 1
        self.queue = []
        self.free_changes = 0
        self.player.hand = []
        self.limit_extra = 0
        self.card_discount = 0
        self.coin_bonus = 1
        self.overlay.hide()
        self._clear_overlay_buttons()
        self._clear_explore()
        self.femme_locked = False
        self._clear_femme_beats()
        self.taskMgr.remove("shop-beat")
        self.taskMgr.remove("ending-beat")
        self._show_femme(FEMME_OFFER, hold=1.0)
        progress.clear_run()
        self._persist()
        self._start_round()

    def _start_hell(self) -> None:
        """Begin 99 Showdowns in Hell."""
        self._new_run(hell=True)

    def _femme_limit_for_round(self) -> int:
        """Return Femme's Limit for the current story round."""
        return progress.femme_limit(
            self.run_state.story_level,
            self.run_state.round_number,
            self.run_state.hell_round,
            self.run_state.strong,
        )

    def _start_round(self) -> None:
        """Reset the showdown and pour the first combination."""
        self.overlay.hide()
        self._clear_overlay_buttons()
        self._clear_explore()
        self._clear_bottles()
        self.phase = "dealing"
        self._set_duel_light()
        self.camera.setPos(CAM_POS)
        self.camera.setHpr(CAM_HPR)
        self.camLens.setFov(CAM_FOV)
        self._set_bar_ambience(False)
        self.player.reset_round()
        self.femme.reset_round()
        self._apply_next_round_soul()
        self._sync_player()
        if self.run_state.cursed >= 3:
            self.player.lives = 0
        self.femme.limit = self._femme_limit_for_round()
        chatted = self.run_state.chat_boost
        if chatted:
            self.player.apply_overload(1)
            self.femme.apply_overload(1)
            self.run_state.chat_boost = False
        self.house_rules = []
        self.pending_rules = []
        self.femme_drinks = 1 if chatted else 0
        self.next_rule_at = 3
        self.pending_cards = []
        self.pending_card = None
        self.queued_card = None
        self.pick_first = None
        self.check_index = None
        self.allowed_card = None
        self.astaquila_abv = None
        self.kiss_armed = False
        self.kiss_used = False
        self.half_fist = False
        self.doping_level = 0
        self.liver_bonus = 0
        self.liver_turns = 0
        self.buzz_bonus = 0
        self.buzz_turns = 0
        self.femme_locked = False
        self.round_number = self.run_state.hell_round if self.run_state.story_level >= 5 else self.run_state.round_number
        self._clear_femme_beats()
        self.taskMgr.remove("shop-beat")
        self.taskMgr.remove("ending-beat")
        self._deal_starting_cards()
        self._show_femme((9, 2, 7), hold=1.2)
        label = f"Hell {self.run_state.hell_round}" if self.run_state.story_level >= 5 else f"Level {self.run_state.story_level}  Round {self.run_state.round_number}"
        self._set_status(label, f"Your Limit {self.player.limit}   Femme's Limit {self.femme.limit}   Candles {self.player.lives}")
        self._begin_turn()

    def _apply_next_round_soul(self) -> None:
        """Apply a one-round soul bought during the last exploration."""
        soul = self.run_state.next_round
        self.run_state.next_round = None
        self.limit_extra = 0
        self.card_discount = 0
        self.coin_bonus = 1
        cursed_changes = self.run_state.cursed
        self.free_changes = cursed_changes
        if soul == "blessed":
            self.card_discount = 3
        elif soul == "drunkard":
            self.limit_extra = 6
        elif soul == "miser":
            self.coin_bonus = 2
        elif soul == "intolerant":
            self.free_changes += 1
        self._pending_start_bonus = 1 if soul == "blessed" else 0

    def _deal_starting_cards(self) -> None:
        """Deal the opening hand granted by player LEVEL."""
        count = progress.LEVEL_START_CARDS[self.meta.player_level] + self._pending_start_bonus
        self._pending_start_bonus = 0
        for _ in range(count):
            self.player.add_card(weighted_card())

    def _begin_turn(self) -> None:
        """Show a fresh combination and wait for Lock In or Change."""
        self.changes_this_turn = 0
        self.paid_changes_this_turn = 0
        self.pick_first = None
        self._pour_combo(drop=True)

    def _pour_combo(self, drop: bool) -> None:
        """Pour three visible glasses for the current house rules."""
        drinks = self.run_state.unlocked_drinks(self.meta.lust_unlocked)
        boost = self.run_state.boost_drink
        self.run_state.boost_drink = None
        self.queue = self.deck.generate_combo(
            self.house_rules,
            drinks,
            boost,
            self.astaquila_abv,
            self._drink_multiplier(),
        )
        if any(cup.potency >= 99 for cup in self.queue):
            self._unlock("ninety_nine")
        self.phase = "dealing"
        self.busy = True
        self.cards_closed = False
        self.kiss_played_turn = False
        self._play_sound("pour")
        self._show_bottles()
        self._play_interval(Sequence(Wait(0.20), Func(self._enter_lineup)))

    def _challenge_line(self) -> str:
        """Describe the Challenge Bonus for the current combination."""
        base, type_bonus, special, total = progress.challenge_bonus(self.queue, self._coin_scale())
        shown = f"{type_bonus:g}"
        return f"Base {base}   Type x{shown}   House Special {special}   +{total} coins"

    def _enter_lineup(self) -> None:
        """Let the player accept or reroll the visible combination."""
        self.busy = False
        self.phase = "lineup"
        self._show_bottles()
        spoken = dialogue.lineup_line(self.run_state.story_level, self.run_state.strong)
        self._set_status("The bottles", self.deck.combination_text(self.queue) + "\n" + spoken)
        self._refresh_hud()
        self._checkpoint()
        if not self.femme_locked and self.femme_hold_left <= 0.0:
            self._set_femme_sprite(self._pick_femme(FEMME_OFFER), fade=FEMME_FADE_IDLE)

    def _on_change(self) -> None:
        """Reroll the visible combination."""
        if self.busy or self.phase != "lineup":
            return
        cost = self._change_cost()
        if cost and self.player.coins < cost:
            self._set_status("Change", f"Femme wants {cost} coins for another pour.")
            return
        if self.changes_this_turn == 0:
            pass
        elif self.free_changes > 0:
            self.free_changes -= 1
        elif cost:
            self.player.coins -= cost
            self.paid_changes_this_turn += 1
            self._note_coins()
        self.changes_this_turn += 1
        self._show_femme((15, 31, 46), hold=0.8)
        self._pour_combo(drop=False)

    def _on_lock_in(self) -> None:
        """Hide and shuffle the glasses, then open the card and pick phase."""
        if self.busy or self.phase != "lineup":
            return
        self.busy = True
        self.phase = "anim"
        _base, _type_bonus, _special, total = progress.challenge_bonus(self.queue, self._coin_scale())
        kept = self.player.add_coins(total)
        self.bonus_text.hide()
        self._clear_bottles()
        for cup in self.queue:
            cup.revealed = False
        random.shuffle(self.queue)
        self._spawn_cups(drop=False)
        self._show_femme((31, 46, 14), hold=0.9)
        self._set_status("Lock In", f"{dialogue.lock_line()} Challenge Bonus +{kept} coins.")
        self._refresh_hud()
        seq = Sequence(
            Wait(0.25),
            Func(self._enter_pick),
        )
        self._play_interval(seq)

    def _enter_pick(self, headline: str = "", detail: str = "") -> None:
        """Give control back for cards and a glass choice."""
        self.busy = False
        self.phase = "player"
        self.pick_first = None
        if self.player.limit <= 0:
            self._unlock("self")
            self._queue_ending("self")
            return
        if headline:
            self._set_status(headline, detail)
        else:
            self._set_status("Your glass", self.deck.summarize_hidden(self.queue))
        self._refresh_hud()
        self._checkpoint()
        if not self.femme_locked and self.femme_hold_left <= 0.0:
            self._set_femme_sprite(self._pick_femme(self._femme_rest_pool()), fade=FEMME_FADE_IDLE)

    def _play_interval(self, seq: Sequence) -> None:
        """Start an animation sequence, replacing any leftover interval."""
        if self.current_interval is not None:
            self.current_interval.pause()
        self.current_interval = seq
        seq.start()

    def _show_intro(self) -> None:
        """Show the opening overlay."""
        self.phase = "intro"
        self.busy = True
        self._clear_overlay_buttons()
        self.achievement_left.hide()
        self.achievement_right.hide()
        self.overlay_title["text"] = "DRINK ROULETTE"
        self.overlay_body["text_wordwrap"] = 36
        self.overlay_body["text_scale"] = 1
        self.overlay_body["text"] = (
            "Femme sets three glasses on the bar.\n"
            "You drink one. She drinks one of the others.\n"
            "Three showdowns open the next door.\n"
            f"LEVEL {self.meta.player_level}   Coins {self.meta.coins}"
        )
        self._add_overlay_button("SIT DOWN", -0.72, -0.28, self._choose_difficulty, [False])
        if progress.load_run() is not None:
            self._add_overlay_button("RETURN", 0.0, -0.28, self._continue_run)
        self._add_overlay_button("THE RULES", 0.72, -0.28, self._show_help)
        self._add_overlay_button("ENDINGS", -0.72, -0.56, self._show_endings)
        self._add_overlay_button("ACHIEVEMENTS", 0.0, -0.56, self._show_achievements)
        if self.meta.hell_mode:
            self._add_overlay_button("99 SHOWDOWNS", 0.72, -0.56, self._choose_difficulty, [True])
        else:
            self._add_overlay_button("LEAVE", 0.72, -0.56, self._request_quit)
        self.overlay.show()
        self.phase = "intro"
        self._set_duel_light()
        self._set_bar_ambience(False)
        self.femme_locked = False
        self.player.lives = progress.candles_for_level(self.meta.player_level)
        self.player.limit = progress.LEVEL_MAX[self.meta.player_level]
        self._show_femme((1, 30, 31), hold=0.4)
        self._refresh_hud()

    # -- Input --------------------------------------------------------------

    def _on_card(self, index: int) -> None:
        """Play a card from the hand if the turn allows it."""
        if self.busy or self.phase != "player":
            return
        if index < 0 or index >= len(self.player.hand):
            return
        card = self.player.hand[index]
        if self.cards_closed:
            self._set_status("Glass first", "That card ends the tricks. Choose a glass.")
            return
        if card.effect_id in progress.PASSIVE_CARDS:
            self._set_status(card.name, card.description)
            return
        if "limit" in self.house_rules and self.allowed_card and card.effect_id != self.allowed_card:
            self._set_status("Limit", "Femme allows only one kind of card.")
            return
        unlocked = progress.card_level_for(card.effect_id, self.run_state.basic_level, self._sin_card_levels())
        overload = self.player.overload + self.card_discount
        playable = progress.play_level(card.effect_id, unlocked, overload, self.player.limit, "fog" in self.house_rules)
        if not playable:
            need = progress.requirement_text(card.effect_id, unlocked, overload, self.player.limit, "fog" in self.house_rules)
            self._show_femme((43, 44, 45), hold=1.0)
            self._set_status("Not yet", f"{card.name} wakes at intoxication {need}.")
            return
        if "tax" in self.house_rules:
            cost = TRICK_TAX * self._coin_scale()
            if self.player.coins < cost:
                self._set_status("Trick Tax", f"Femme takes {cost} coins for a card.")
                return
            self.player.coins -= cost
            self._note_coins()
        self.played_level = playable
        self._play_sound("card")
        self._unlock("deception")
        if card.effect_id == "kiss":
            self._unlock("kiss")
        self._play_card(card, index)

    def _on_glass(self, index: int) -> None:
        """Resolve a glass click for Check, Double-Fist, or a normal pick."""
        if self.busy or index < 0 or index >= len(self.queue):
            return
        if self.phase == "check":
            self._finish_check(index)
            return
        if self.phase == "double_fist":
            self._pick_double_fist(index)
            return
        if self.phase in {"heaven", "blessing", "breakthrough"}:
            self._finish_target_card(index)
            return
        if self.phase == "player":
            if self.player.limit <= 0:
                self._unlock("self")
                self._queue_ending("self")
                return
            self._choose_glass(index)

    # -- Cards --------------------------------------------------------------

    def _play_card(self, card: Card, index: int) -> None:
        """Resolve one card. Some cards end the card phase."""
        level = self.played_level
        if card.effect_id == "check":
            if all(cup.revealed for cup in self.queue):
                self._set_status("Check", "Every glass is already face up.")
                return
            self.check_index = index
            self.phase = "check"
            self.busy = False
            self._set_status("Check", "Choose a glass to turn face up.")
            self._refresh_hud()
            return

        if card.effect_id == "double_fist":
            self.cards_closed = True
            self.player.hand.pop(index)
            chance = (0.0, 0.10, 0.25, 0.50)[level - 1]
            self.half_fist = random.random() < chance
            self.phase = "double_fist"
            self.pick_first = None
            self._show_femme((14, 17, 6), hold=1.0)
            if self.half_fist:
                self._set_status("Double-Fist", "Take two glasses. Both hits are halved. Femme drinks what remains.")
            else:
                self._set_status("Double-Fist", "Take two glasses. Femme drinks what remains.")
            self._refresh_hud()
            return

        if card.effect_id == "cool_off":
            self.player.hand.pop(index)
            drop = 10 if level >= 4 else 8
            loss = (3, 2, 1, 1)[level - 1]
            self.player.overload = max(0, self.player.overload - drop)
            self.run_state.limit_loss += loss
            self._sync_player()
            self._show_femme((11, 8, 32), hold=1.1)
            if self.player.limit <= 0:
                self._unlock("self")
                self._queue_ending("self")
                return
            self._set_status("Cool Off", f"Intoxication {self.player.overload}   Limit {self.player.limit}")
            self._refresh_hud()
            return

        if card.effect_id in {"heaven", "blessing", "breakthrough"}:
            if card.effect_id == "breakthrough":
                self.cards_closed = True
            self.target_card = (card.effect_id, index, level)
            self.phase = card.effect_id
            self._set_status(card.name, "Choose the glass it touches.")
            self._refresh_hud()
            return

        if card.effect_id == "bell":
            self.cards_closed = True
            self.player.hand.pop(index)
            fail = (0.50, 0.30, 0.10, 0.0)[level - 1]
            if random.random() < fail:
                self._set_status("Bell of Confusion", "The bell misses. Choose your glass.")
                self._refresh_hud()
                return
            femme_glasses = random.sample(range(3), 2)
            leftover = next(i for i in range(3) if i not in femme_glasses)
            self._resolve_drinks([leftover], femme_glasses[0], femme_glasses)
            return

        if card.effect_id == "kiss":
            self.cards_closed = True
            self.kiss_played_turn = True
            self.player.hand.pop(index)
            self.kiss_armed = True
            self.kiss_used = True
            self.kiss_level = level
            self._set_status("Pukey Kiss", "Choose a glass. Its intoxication goes to Femme.")
            self._refresh_hud()
            return

        if card.effect_id == "reset":
            self.player.hand.pop(index)
            pool = self._card_pool()
            held = [card for card in self.player.hand if card.effect_id not in progress.PASSIVE_CARDS]
            kept = [card for card in self.player.hand if card.effect_id in progress.PASSIVE_CARDS]
            self.player.hand = kept + [make_card(random.choice(pool)) for _ in held]
            if level >= 2 and random.random() < (0.0, 0.25, 0.50, 1.0)[level - 1]:
                if len(self.player.hand) < self.player.hand_limit:
                    self.player.hand.append(make_card("check"))
            self._set_status("Resetting Shot", "The old hand is gone. A new one is dealt.")
            self._refresh_hud()
            return

        if card.effect_id == "doping":
            self.player.hand.pop(index)
            self.doping_level = level
            self._set_status("Doping", "Each glass you drink leaves a Demon's Liver.")
            self._refresh_hud()

    def _finish_target_card(self, glass_index: int) -> None:
        """Finish Heaven or Hell, Demon's Blessing, or Breakthrough."""
        if self.target_card is None:
            self._enter_pick()
            return
        effect, hand_index, level = self.target_card
        if hand_index < 0 or hand_index >= len(self.player.hand):
            self._enter_pick()
            return
        cup = self.queue[glass_index]
        if effect == "heaven":
            self._start_heaven_coin(glass_index, hand_index, level)
            return
        self.player.hand.pop(hand_index)
        if effect == "blessing":
            cup.potency = clamp_potency(cup.potency * (level + 1))
            cup.revealed = True
            if cup.potency >= 99:
                self._unlock("ninety_nine")
            self._enter_pick("Demon's Blessing", f"Glass {glass_index + 1} is now {cup.potency}.")
            return
        self.cards_closed = True
        remaining = [i for i in range(len(self.queue)) if i != glass_index]
        femme_index = self._femme_pick(remaining)
        self.queue[glass_index].revealed = True
        self._resolve_drinks([], femme_index)
        if level == 2:
            bonus = 1 if random.random() < 0.5 else 0
        else:
            bonus = (0, 0, 1, 2)[level - 1]
        self.breakthrough_checks = bonus

    def _finish_check(self, glass_index: int) -> None:
        """Reveal the chosen glass and return to the pick phase."""
        cup = self.queue[glass_index]
        if cup.revealed:
            self._set_status("Check", "That glass is already face up.")
            return
        if self.check_index is None or self.check_index >= len(self.player.hand):
            self._enter_pick()
            return
        self.player.hand.pop(self.check_index)
        self.check_index = glass_index
        cup.revealed = True
        level = self.played_level
        extra_chance = (0.0, 0.30, 0.60, 0.90)[level - 1]
        hidden = [i for i, other in enumerate(self.queue) if not other.revealed]
        if hidden and random.random() < extra_chance:
            extra = random.choice(hidden)
            self.queue[extra].revealed = True
        self._show_femme((40, 41, 42), hold=0.7)
        self._animate_reveal(glass_index, f"Check: {cup.name} is {cup.potency}.")

    def _animate_reveal(self, index: int, message: str) -> None:
        """Pulse a glass while its liquid color updates."""
        self.busy = True
        self.phase = "anim"
        view = self.cup_views[index]
        view.refresh()
        origin = view.root.getPos(self.world)
        seq = Sequence(
            Func(self._spawn_motes, origin + Vec3(0, 0, 0.4), liquid_color(view.cup), 12),
            Parallel(
                LerpScaleInterval(view.root, 0.16, 1.12),
                LerpColorScaleInterval(view.liquid, 0.22, liquid_color(view.cup)),
            ),
            LerpScaleInterval(view.root, 0.16, 1.0),
            Func(self._femme_react_reveal),
            Func(self._enter_pick, "Revealed", message),
        )
        self._play_interval(seq)

    def _pick_double_fist(self, index: int) -> None:
        """Collect two glasses, then leave the last one for Femme."""
        if self.pick_first is None:
            self.pick_first = index
            self._warn_strong_glass([index])
            self._set_status("Double-Fist", f"Glass {index + 1} is yours. Choose one more.")
            self._refresh_hud()
            return
        if index == self.pick_first:
            return
        chosen = [self.pick_first, index]
        leftover = next(i for i in range(len(self.queue)) if i not in chosen)
        self.pick_first = None
        self._warn_strong_glass([index])
        self._resolve_drinks(chosen, leftover)

    def _choose_glass(self, index: int) -> None:
        """Player drinks one glass. Femme drinks one of the other two."""
        self._warn_strong_glass([index])
        remaining = [i for i in range(len(self.queue)) if i != index]
        femme_index = self._femme_pick(remaining)
        self._resolve_drinks([index], femme_index)

    def _warn_strong_glass(self, indices: list[int]) -> None:
        """Warn when a chosen glass is stronger than 5."""
        if any(self.queue[index].potency > 5 for index in indices):
            self._flash_warning()

    def _femme_pick(self, indices: list[int]) -> int:
        """Choose Femme's glass from the two she was left."""
        if all(self.queue[i].revealed for i in indices):
            safe = [
                i for i in indices
                if self.femme.overload + self.queue[i].potency < self.femme.limit
            ]
            pool = safe or indices
            return min(pool, key=lambda i: self.queue[i].potency)
        for i in indices:
            cup = self.queue[i]
            if cup.revealed and self.femme.overload + cup.potency >= self.femme.limit:
                others = [j for j in indices if j != i]
                return random.choice(others)
        return random.choice(indices)

    def _resolve_drinks(self, player_indices: list[int], femme_index: int, femme_indices: Optional[list[int]] = None) -> None:
        """Reveal the drunk glasses, apply both sips, and settle the turn."""
        self.busy = True
        self.phase = "anim"
        femme_list = femme_indices or [femme_index]
        self.result_player = list(player_indices)
        self.result_femme = list(femme_list)
        for i in player_indices + femme_list:
            self.queue[i].revealed = True
        for view in self.cup_views:
            view.refresh()
        self._femme_begin_drink()
        if player_indices:
            self._raise_hand_glass()
        self._play_sound("drink")
        self._refresh_hud()
        moves = [self._drink_glass_interval(index, True) for index in player_indices]
        moves.extend(self._drink_glass_interval(index, False) for index in femme_list)
        seq = Sequence(
            Parallel(*moves) if moves else Wait(0.2),
            Func(self._apply_drinks, player_indices, femme_index, femme_list),
            Wait(0.28),
            Func(self._after_drinks, player_indices, femme_index, femme_list),
        )
        self._play_interval(seq)

    def _drink_glass_interval(self, index: int, toward_player: bool) -> Sequence:
        """Lift, tilt, and drain one glass, then set it back on the counter."""
        view = self.cup_views[index]
        start = view.root.getPos()
        lift = start + Vec3(0.0, -0.42 if toward_player else 0.72, 0.58)
        tilt = 52.0 if toward_player else -38.0
        return Sequence(
            Parallel(
                LerpPosInterval(view.root, 0.26, lift, blendType="easeOut"),
                LerpHprInterval(view.root, 0.26, Vec3(0.0, tilt, 0.0)),
            ),
            LerpScaleInterval(view.liquid, 0.18, Vec3(1.0, 1.0, 0.08)),
            Parallel(
                LerpPosInterval(view.root, 0.22, start, blendType="easeInOut"),
                LerpHprInterval(view.root, 0.22, Vec3(0.0, 0.0, 0.0)),
                LerpScaleInterval(view.liquid, 0.12, Vec3(1.0, 1.0, liquid_fill(view.cup))),
            ),
        )

    def _maybe_shake_for_hit(self, potency: int, contestant: Contestant) -> None:
        """Shake and flash when a drink is strong or pushes someone to the Limit."""
        if abs(potency) >= 5 or contestant.is_busted():
            self._shake_camera(0.09 if contestant.is_busted() else 0.06)
            color = Vec4(0.95, 0.25, 0.35, 1.0) if potency >= 0 else Vec4(0.35, 0.7, 1.0, 1.0)
            self._spawn_motes(Vec3(0.0, 1.4, 1.9), color, 16)
        if contestant.is_busted():
            self._flash_overload()

    def _drink_gain(self, potency: int) -> int:
        """Adjust a drink by Demon's Liver and Bad Buzz."""
        if potency <= 0:
            return potency
        return max(0, potency - self.liver_bonus + self.buzz_bonus)

    def _apply_drinks(self, player_indices: list[int], femme_index: int, femme_indices: Optional[list[int]] = None) -> None:
        """Add each drunk glass to the drinker."""
        femme_list = femme_indices or [femme_index]
        player_gain = 0
        for i in player_indices:
            cup = self.queue[i]
            gain = self._drink_gain(cup.potency)
            if self.half_fist and len(player_indices) == 2:
                gain = gain // 2
            player_gain += gain
            drink_unlock = progress.DRINK_ACHIEVEMENTS.get(cup.name)
            if drink_unlock:
                self._unlock(drink_unlock)
            if cup.potency > 0:
                for level in progress.add_xp(
                    self.meta,
                    cup.potency,
                    self.run_state.strong,
                    self.run_state.story_level >= 5,
                ):
                    candles = progress.candles_for_level(level)
                    if self.run_state.cursed < 3 and candles > self.player.lives:
                        self.player.lives = candles
                self._sync_player()
            if self.doping_level and len(self.player.hand) < self.player.hand_limit:
                liver = make_card("liver")
                self.player.hand.append(liver)
                self.liver_bonus = self.doping_level
                self.liver_turns = 2
            self._maybe_shake_for_hit(gain, self.player)
        femme_before = self.femme.overload
        if self.kiss_armed:
            self.femme.apply_overload(max(0, player_gain))
            self.last_player_gain = 0
        else:
            self.player.apply_overload(player_gain)
            self.last_player_gain = player_gain
        for index in femme_list:
            femme_cup = self.queue[index]
            self.femme.apply_overload(femme_cup.potency)
            if "decree" in self.house_rules:
                self.femme.overload = max(0, self.femme.overload - max(0, femme_cup.potency))
            self.femme_drinks += 1
            self._maybe_shake_for_hit(femme_cup.potency, self.femme)
            self._femme_react_drink(femme_cup.potency, self.femme)
        self.last_femme_gain = self.femme.overload - femme_before
        if self.liver_turns > 0:
            self.liver_turns -= 1
            if self.liver_turns <= 0:
                self.liver_bonus = 0
        if self.buzz_turns > 0:
            self.buzz_turns -= 1
            if self.buzz_turns <= 0:
                self.buzz_bonus = 0
                self.player.hand = [card for card in self.player.hand if card.effect_id != "bad_buzz"]
        self._refresh_hud()

    def _after_drinks(self, player_indices: list[int], femme_index: int, femme_indices: Optional[list[int]] = None) -> None:
        """Show the turn result, then bust, draw, cards, or the next pour."""
        femme_list = femme_indices or [femme_index]
        leftover = [
            cup for i, cup in enumerate(self.queue)
            if i not in player_indices and i not in femme_list
        ]
        for cup in self.queue:
            cup.revealed = True
        for view in self.cup_views:
            view.refresh()
        femme_names = ", ".join(self.queue[i].name for i in femme_list)
        femme_line = self._femme_drink_line(self.queue[femme_list[0]].potency)
        left = ", ".join(cup.name for cup in leftover) if leftover else "Nothing"
        if self.kiss_armed and player_indices:
            drunk = ", ".join(self.queue[i].name for i in player_indices)
            headline = f"{drunk} goes to Femme"
        elif player_indices:
            drunk = ", ".join(self.queue[i].name for i in player_indices)
            headline = f"You drink {drunk}"
        else:
            headline = "The glass is gone"
        if self.half_fist and len(player_indices) == 2 and not self.kiss_armed:
            headline += ". Both hits are halved"
        self.half_fist = False
        self._set_status(
            headline,
            f"Femme drinks {femme_names}. \"{femme_line}\" {left} stays on the bar.",
        )
        self._refresh_hud()
        self.phase = "result"
        self._checkpoint()
        outcome = self._check_bust()
        if outcome:
            self._handle_outcome(outcome)
            self._checkpoint()
            return
        self.pending_cards = []
        if self.kiss_played_turn or self.kiss_armed:
            self.player.hand = []
            checks = max(0, self.kiss_level - 1)
            for _ in range(checks):
                self.pending_cards.append(make_card("check"))
            self.kiss_armed = False
            self.kiss_played_turn = False
        else:
            for i in player_indices:
                if not self.queue[i].deals_card:
                    continue
                card, self.queued_card = self.deck.card_for_drink(self.queue[i].name, self.queued_card)
                if card is not None:
                    self.pending_cards.append(card)
        for _ in range(self.breakthrough_checks):
            self.pending_cards.append(make_card("check"))
        self.breakthrough_checks = 0
        if "blessing_rule" in self.house_rules and player_indices:
            if self.last_player_gain <= self.last_femme_gain:
                self.run_state.limit_loss += 10
                self._sync_player()
        self.after_cards = self._after_cards_continue
        self.phase = "result"
        self.busy = True
        self._refresh_hud()
        self._checkpoint()
        self._play_interval(Sequence(Wait(RESULT_HOLD), Func(self._offer_next_card)))

    def _offer_next_card(self) -> None:
        """Deal the next earned card, or continue once the draw is done."""
        if not self.pending_cards:
            cont = self.after_cards
            self.after_cards = None
            if cont is not None:
                cont()
            return
        card = self.pending_cards.pop(0)
        if self.player.add_card(card):
            self._set_status("A card", f"{card.name} joins your hand.")
            self.phase = "result"
            self.busy = True
            self._refresh_hud()
            self._play_interval(Sequence(Wait(CARD_HOLD), Func(self._offer_next_card)))
            return
        self.pending_card = card
        self._show_discard_overlay()
        self._checkpoint()

    def _after_cards_continue(self) -> None:
        """After the card draw, offer a house rule or pour the next turn."""
        if self.femme_drinks >= self.next_rule_at:
            self.next_rule_at = self.femme_drinks + self._rule_gap()
            self._offer_rule()
            return
        self._begin_turn()

    def _offer_rule(self) -> None:
        """Femme proposes a house rule after every third glass she drinks."""
        proposed = self._propose_rules()
        first = proposed[0]
        self.pending_rules = proposed
        self.pending_rule = first
        cost = self._pending_rule_cost()
        lines = []
        for rule_id in proposed:
            name, _rule_cost, detail = HOUSE_RULES[rule_id]
            lines.append(f"{name}: {detail}")
        self.phase = "rule"
        self.busy = True
        self._play_sound("rule")
        self._show_femme(FEMME_SMUG, hold=1.2)
        self._show_rule_screen()
        self._checkpoint()

    def _pending_rule_cost(self) -> int:
        """Return the price to reject the proposed rules."""
        total = sum(HOUSE_RULES[rule_id][1] for rule_id in self.pending_rules)
        if len(self.pending_rules) > 1:
            total = int(total * 0.7)
        return total * self._coin_scale()

    def _accept_rule(self) -> None:
        """Keep the proposed house rule and pour the next turn."""
        if self.phase != "rule":
            return
        newly = [rule_id for rule_id in self.pending_rules if rule_id not in self.house_rules]
        self.house_rules.extend(newly)
        self.pending_rules = []
        self.pending_rule = None
        self._apply_accepted_rules(newly)
        self.overlay.hide()
        self._clear_overlay_buttons()
        names = ", ".join(HOUSE_RULES[rule_id][0] for rule_id in self.house_rules)
        self._set_status("Femme's rule", names)
        self._begin_turn()

    def _apply_accepted_rules(self, accepted: Optional[list[str]] = None) -> None:
        """Apply newly accepted house rules that change the hand or the next pour."""
        active = set(self.house_rules if accepted is None else accepted)
        if "chaos" in active:
            pool = self._card_pool()
            self.player.hand = [
                make_card(random.choice(pool)) if card.effect_id not in progress.PASSIVE_CARDS else card
                for card in self.player.hand
            ]
        if "hangover" in active and self.player.hand:
            index = random.randrange(len(self.player.hand))
            self.player.hand[index] = make_card("bad_buzz")
            self.buzz_bonus = random.randint(1, 4)
            self.buzz_turns = 2
            self._unlock("bad_buzz")
        if "limit" in active:
            options = ["check", "double_fist", "cool_off"]
            for family, (_title, _drink, effect) in progress.SIN_FAMILIES.items():
                if self.run_state.sin_tier.get(family, 0) >= 1:
                    options.append(effect)
            self.allowed_card = random.choice(options)
        if "astaquila" in active:
            self.femme.overload //= 2
            self.astaquila_abv = max(1, self.femme.overload)
        self.next_rule_at = self.femme_drinks + self._rule_gap()

    def _propose_rules(self) -> list[str]:
        """Draw one rule, or a pair later in the story. A changed rule may repeat."""
        specials = sum(1 for tier in self.run_state.sin_tier.values() if tier >= 1)
        ratio = self.femme.overload / max(1, self.femme.limit)
        choices = progress.rules_for_level(
            self.run_state.story_level, specials, ratio, self.run_state.fragment, self.run_state.strong
        )
        open_choices = [rule_id for rule_id in choices if rule_id not in self.house_rules] or choices
        first = random.choice(open_choices)
        proposed = [first]
        pair_chance = {2: 0.40, 3: 0.70, 4: 1.0, 5: 1.0}.get(self.run_state.story_level, 0.0)
        if random.random() < pair_chance:
            others = [rule_id for rule_id in open_choices if rule_id != first]
            if others:
                proposed.append(random.choice(others))
        return proposed

    def _change_rule(self) -> None:
        """Pay to draw another proposed rule, then offer Accept or Change again."""
        if self.phase != "rule" or self.pending_rule is None:
            return
        cost = self._pending_rule_cost()
        if self.player.coins < cost:
            self._set_status("Femme's rule", f"Changing the rule costs {cost} coins.")
            return
        self.player.coins -= cost
        self._note_coins()
        self.pending_rules = self._propose_rules()
        self.pending_rule = self.pending_rules[0]
        self._persist()
        self._show_femme((10, 12, 44), hold=1.0)
        self._show_rule_screen()
        self._checkpoint()

    def _show_discard_overlay(self) -> None:
        """Ask the player to discard or skip a new card when the hand is full."""
        self.phase = "discard"
        self.busy = True
        self._show_femme((15, 31, 43), hold=1.0)
        self._clear_overlay_buttons()
        card = self.pending_card
        name = card.name if card is not None else "card"
        self.overlay_title["text"] = "NO ROOM"
        self.overlay_body["text"] = f"{name} is waiting.\nDiscard a card, or let this one go."
        for i, held in enumerate(self.player.hand):
            x = -0.7 + (i % 3) * 0.7
            z = -0.18 - (i // 3) * 0.22
            self._add_overlay_button(held.name, x, z, self._discard_for_pending, [i])
        self._add_overlay_button("SKIP", 0.0, -0.55, self._skip_pending)
        self.overlay.show()
        self._refresh_hud()

    def _discard_for_pending(self, index: int) -> None:
        """Replace a held card with the pending card."""
        if self.pending_card is None:
            return
        if 0 <= index < len(self.player.hand):
            self.player.hand.pop(index)
            self.player.hand.append(self.pending_card)
        kept = self.player.add_coins(progress.DISCARD_COINS * self._coin_scale())
        self.pending_card = None
        self.overlay.hide()
        self._clear_overlay_buttons()
        if kept:
            self._set_status("Discard", f"The spare card is worth {kept} coins.")
        self._offer_next_card()

    def _skip_pending(self) -> None:
        """Discard the pending card and keep dealing."""
        kept = self.player.add_coins(progress.DISCARD_COINS * self._coin_scale())
        self.pending_card = None
        self.overlay.hide()
        self._clear_overlay_buttons()
        if kept:
            self._set_status("Discard", f"The spare card is worth {kept} coins.")
        self._offer_next_card()

    def _check_bust(self) -> Optional[str]:
        """Return the showdown result. Both at the Limit is a draw."""
        player_down = self.player.is_busted()
        femme_down = self.femme.is_busted()
        if femme_down and "last_call" in self.house_rules and self.femme.overload < self.femme.limit + OVERKILL:
            self.femme.overload = max(0, self.femme.limit - 6)
            femme_down = False
            self._set_status("Last Call", "Femme stays up unless the hit is an Overkill.")
        if player_down and femme_down:
            return "draw"
        if player_down:
            return "player_bust"
        if femme_down:
            return "femme_bust"
        return None

    def _handle_outcome(self, outcome: str) -> None:
        """Branch on a round-ending result."""
        if outcome == "draw":
            self._handle_draw()
            return
        if outcome == "player_bust":
            self._handle_player_bust()
            return
        if outcome == "femme_bust":
            self._handle_round_win()

    def _resume_draw_screen(self) -> None:
        """Show the draw overlay again without paying the draw a second time."""
        self.phase = "draw"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "BOTH AT THE LIMIT"
        self.overlay_body["text"] = (
            dialogue.outcome_line("draw") + "\n"
            "The candle stays.\n"
            "Femme pours the showdown again."
        )
        self._add_overlay_button("AGAIN", 0.0, -0.42, self._show_level_screen, [self._start_round])
        self.overlay.show()
        self._refresh_hud()

    def _resume_bust_screen(self) -> None:
        """Show the bust overlay again without spending another candle."""
        self.phase = "bust"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "YOUR LIMIT"
        self.overlay_body["text"] = (
            dialogue.outcome_line("player_bust") + "\n"
            f"Candles left: {self.player.lives}\n"
            "You wake by the restroom mirror."
        )
        self._add_overlay_button("RESTROOM", 0.0, -0.42, self._show_level_screen, [self._enter_restroom])
        self.overlay.show()
        self._refresh_hud()

    def _handle_draw(self) -> None:
        """Replay the showdown. Limit lost to Cool Off stays lost."""
        reward = progress.showdown_payout(self.player.overload, self.femme.overload, self.femme.limit, False)
        kept = self.player.add_coins(reward * self._coin_scale())
        self._shake_camera(0.08, 0.4)
        self._play_sound("puke")
        self._show_femme(FEMME_SHOCK, hold=1.2)
        self.phase = "draw"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "BOTH AT THE LIMIT"
        self.overlay_body["text"] = (
            dialogue.outcome_line("draw") + "\n"
            f"The candle stays. +{kept} coins.\n"
            "Femme pours the showdown again."
        )
        self._add_overlay_button("AGAIN", 0.0, -0.42, self._show_level_screen, [self._start_round])
        self.overlay.show()
        self._refresh_hud()

    def _handle_player_bust(self) -> None:
        """Spend a candle and wake in the restroom, or end the run."""
        self._shake_camera(0.11, 0.5)
        self._flash_overload()
        self._play_sound("puke")
        self._show_femme(FEMME_LAUGH, hold=1.6)
        overkill = self.player.overload >= self.player.limit + OVERKILL
        self._refresh_hud()
        if self.player.lives <= 0:
            self._persist()
            self._queue_ending("perdition")
            return
        self.player.lives -= 1
        self._unlock("cocyrus")
        self.run_state.overkill_loss = overkill
        self.phase = "bust"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "YOUR LIMIT"
        self.overlay_body["text"] = (
            dialogue.outcome_line("player_bust") + "\n"
            f"Candles left: {self.player.lives}\n"
            "You wake by the restroom mirror."
        )
        self._add_overlay_button("RESTROOM", 0.0, -0.42, self._show_level_screen, [self._enter_restroom])
        self.overlay.show()
        self._refresh_hud()

    def _handle_round_win(self) -> None:
        """Award coins, including Overkill, then open the bar."""
        overkill = self.femme.overload >= self.femme.limit + OVERKILL
        reward = progress.showdown_payout(self.player.overload, self.femme.overload, self.femme.limit, overkill)
        kept = self.player.add_coins(reward * self._coin_scale())
        self._unlock("pukey")
        self._persist()
        if self.kiss_used and self.run_state.story_level <= 4:
            self.run_state.fragment = True
            self._unlock("fragment")
        self.kiss_used = False
        if overkill and self.run_state.story_level in {3, 4}:
            self.run_state.room_ready = True
        if self.run_state.story_level >= 5:
            self.run_state.room_ready = False
            self.run_state.fragment = False
        self._play_sound("puke")
        self._femme_collapse()
        title = "Overkill" if overkill else "Femme is down"
        extra = "  She shuts herself in the back room." if self.run_state.room_ready and overkill else ""
        self._set_status(title, f"{dialogue.outcome_line('femme_bust', overkill)} +{kept} coins.{extra}")
        self.phase = "round_win"
        self.busy = True
        self._refresh_hud()
        self.taskMgr.remove("shop-beat")
        self.taskMgr.remove("ending-beat")
        if self.run_state.story_level >= 5 and self.run_state.hell_round >= 99:
            self.taskMgr.doMethodLater(2.15, self._finish_victory_beat, "ending-beat")
            return
        if self.run_state.story_level == 4 and self.run_state.round_number >= 3:
            self.taskMgr.doMethodLater(2.15, self._level_then_final, "ending-beat")
            return
        self.taskMgr.doMethodLater(2.15, self._open_explore_beat, "shop-beat")

    def _open_explore_beat(self, task: Task) -> int:
        """Show the LEVEL screen, then open the bar."""
        self._show_level_screen(lambda: self._begin_explore("bar"))
        return Task.done

    def _level_then_final(self, task: Task) -> int:
        """Show the LEVEL screen before the last glasses."""
        self._show_level_screen(self._final_glasses)
        return Task.done

    def _show_level_screen(self, then: Callable) -> None:
        """Show player LEVEL, hand size, and candles before the next room."""
        self.phase = "level"
        self.busy = True
        self._clear_overlay_buttons()
        level = self.meta.player_level
        table = progress.xp_table(self.run_state.strong, self.run_state.story_level >= 5)
        need = table[level] if level < 20 else 0
        xp_line = "LEVEL 20" if level >= 20 else f"XP {self.meta.xp} / {need}"
        self.overlay_title["text"] = f"LEVEL {level} / 20"
        self.overlay_body["text"] = (
            f"{xp_line}\n"
            f"Max Intoxication {self.player.limit}\n"
            f"Starting hand {progress.LEVEL_START_CARDS[level]}\n"
            f"Max hand {progress.hand_size(self.meta, self.run_state)}\n"
            f"Candles {self.player.lives}"
        )
        self._add_overlay_button("CONTINUE", 0.0, -0.52, then)
        self.overlay.show()
        self._refresh_hud()

    def _finish_victory_beat(self, task: Task) -> int:
        """Show the 99-showdown ending after the last collapse."""
        self._finish_ending("toast")
        return Task.done

    def _final_glasses(self) -> None:
        """Offer the last choice after Level 4."""
        self.phase = "ending"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "TWO GLASSES"
        self.overlay_body["text"] = dialogue.final_prompt()
        self._add_overlay_button("CLOSE HELL", -0.42, -0.42, self._finish_ending, ["goddess"])
        self._add_overlay_button("KEEP TOASTING", 0.42, -0.42, self._finish_ending, ["paradise"])
        self.overlay.show()
        self._refresh_hud()

    def _queue_ending(self, ending_id: str, delay: float = 1.35) -> None:
        """Hold the reaction pose briefly, then open the ending overlay."""
        self.phase = "ending"
        self.busy = True
        self.taskMgr.remove("ending-beat")
        self.taskMgr.doMethodLater(delay, self._finish_queued_ending, "ending-beat", extraArgs=[ending_id], appendTask=True)

    def _finish_queued_ending(self, ending_id: str, task: Task) -> int:
        """Finish a queued ending once its reaction beat has played."""
        self._finish_ending(ending_id)
        return Task.done

    def _enter_restroom(self) -> None:
        """Start restroom exploration after a survived loss."""
        self.overlay.hide()
        self._clear_overlay_buttons()
        self._begin_explore("restroom")

    def _begin_explore(self, room: str) -> None:
        """Leave the stool and walk the bar or the restroom."""
        if self.current_interval is not None:
            self.current_interval.pause()
            self.current_interval = None
        self._clear_cups()
        self._clear_bottles()
        self.queue = []
        self.phase = "explore"
        self.camLens.setFov(EXPLORE_FOV)
        self._set_room_light(room)
        self._set_bar_ambience(room == "bar")
        self.busy = False
        self.explore_room = room
        self.explore_keys.clear()
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.femme_locked = False
        self._clear_femme_beats()
        if room == "restroom":
            self.explore_pos = Vec3(18.0, -1.6, 1.55)
            self.explore_h = 0.0
            self.hotspots = {
                "mirror": Vec3(18.0, 2.2, 1.5),
                "painting": Vec3(19.6, 1.4, 1.5),
                "stairs": Vec3(16.5, -0.2, 1.5),
            }
            self.soul_offers = progress.choose_souls(self.run_state, self.meta, True)
            self._place_bunny("restroom")
        elif room == "chamber":
            self.explore_pos = Vec3(-18.0, -1.2, 1.55)
            self.explore_h = 0.0
            self.hotspots = {
                "painting": Vec3(-18.0, 1.8, 1.5),
                "leave": Vec3(-18.0, -1.8, 1.5),
            }
            self.soul_offers = []
            self._place_bunny("chamber")
        else:
            self._prepare_story_explore()
            self.explore_pos = Vec3(0.0, -3.8, 1.62)
            self.explore_h = 0.0
            self.hotspots = {
                "mirror": Vec3(0.0, 5.5, 1.6),
                "shelf": Vec3(-2.2, 5.1, 1.6),
                "bottle": Vec3(2.2, 5.1, 1.6),
                "notes": Vec3(-1.5, 0.15, 1.5),
                "cards": Vec3(1.35, 0.15, 1.5),
                "gramophone": Vec3(-3.6, 2.55, 1.5),
                "armor": Vec3(5.2, 1.6, 1.5),
                "door": Vec3(-5.6, 0.2, 1.5),
                "counter": Vec3(1.8, -0.1, 1.5),
                "stool": Vec3(0.0, -0.7, 1.4),
                "room": Vec3(4.6, 5.2, 1.5),
                "painting": Vec3(5.5, 3.3, 1.6),
                "left_painting": Vec3(-5.2, 3.0, 1.6),
            }
            self.soul_offers = progress.choose_souls(self.run_state, self.meta, False)
            self._place_bunny("bar")
        self._spawn_souls()
        self.camera.setPos(self.explore_pos)
        self.camera.setHpr(self.explore_h, 0.0, 0.0)
        place = "The restroom" if room == "restroom" else "Femme's room" if room == "chamber" else "The bar"
        self._set_status(place, dialogue.explore_line(room))
        self._refresh_hud()
        self._checkpoint()

    def _prepare_story_explore(self) -> None:
        """Mark key souls after the third win of Level 1 or 2."""
        if self.run_state.story_level >= 5:
            return
        if self.run_state.round_number >= 3 and self.run_state.story_level == 1 and not (self.run_state.keys & 1):
            self.run_state.pending_key = "silver"
        elif self.run_state.round_number >= 3 and self.run_state.story_level == 2 and not (self.run_state.keys & 2):
            self.run_state.pending_key = "golden"
        elif self.run_state.round_number >= 3 and self.run_state.story_level == 3:
            self.run_state.keys = 3

    def _spawn_souls(self) -> None:
        """Place a glow for each soul offered in this exploration."""
        for node in self.soul_nodes:
            node.removeNode()
        self.soul_nodes.clear()
        shared: dict[str, int] = {}
        for offer in self.soul_offers:
            pos = self.hotspots.get(offer.spot, Vec3(0.0, 2.0, 1.5))
            offset = shared.get(offer.spot, 0)
            shared[offer.spot] = offset + 1
            glow = make_sphere(f"soul-{offer.soul_id}", 0.07, Vec4(0.35, 0.65, 1.0, 0.72), slices=10, stacks=8)
            glow.reparentTo(self.world)
            glow.setPos(pos + Vec3(0.22 * offset, 0.0, 0.18 + 0.12 * offset))
            glow.setTransparency(TransparencyAttrib.MAlpha)
            glow.setPythonTag("soul-spot", offer.spot)
            price = "Free" if offer.price == 0 else f"{offer.price} coins"
            label = TextNode(f"soul-label-{offer.soul_id}")
            label.setText(f"{offer.name}\n{price}")
            label.setAlign(TextNode.ACenter)
            label.setTextColor(1.0, 0.95, 0.78, 1.0)
            if self.font_body is not None:
                label.setFont(self.font_body)
            label.setCardColor(0.04, 0.02, 0.04, 0.82)
            label.setCardAsMargin(0.10, 0.10, 0.05, 0.05)
            label_np = glow.attachNewNode(label)
            label_np.setScale(0.16)
            label_np.setPos(0.0, 0.0, 0.55)
            label_np.setBillboardPointEye()
            label_np.setLightOff(1)
            label_np.setDepthWrite(False)
            label_np.hide()
            self.soul_nodes.append(glow)

    def _clear_explore(self) -> None:
        """Remove exploration glows and return the camera to the stool."""
        for node in self.soul_nodes:
            node.removeNode()
        self.soul_nodes.clear()
        self._clear_bunny()
        self.soul_offers = []
        self.near_hotspot = None
        self.explore_keys.clear()
        self.camera.setPos(CAM_POS)
        self.camera.setHpr(CAM_HPR)
        self.camLens.setFov(CAM_FOV)

    def _explore_hold(self, key: str) -> None:
        if self.phase == "explore":
            self.explore_keys.add(key)

    def _explore_release(self, key: str) -> None:
        self.explore_keys.discard(key)

    def _on_key_w(self) -> None:
        if self.phase == "explore":
            self._explore_hold("forward")
            return
        self._on_glass(1)

    def _on_key_e(self) -> None:
        if self.phase == "explore":
            self._explore_interact()
            return
        self._on_glass(2)

    def _update_explore(self, dt: float) -> None:
        """Move through the current room and name the nearest hotspot."""
        turn = 0.0
        if "left" in self.explore_keys:
            turn += 90.0 * dt
        if "right" in self.explore_keys:
            turn -= 90.0 * dt
        if self.mouseWatcherNode.hasMouse() and self.overlay.isHidden() and not self.quit_open:
            mouse_x = self.mouseWatcherNode.getMouseX()
            if abs(mouse_x) > 0.12:
                turn -= mouse_x * 55.0 * dt
        self.explore_h = (self.explore_h + turn) % 360.0
        heading = math.radians(self.explore_h)
        forward = Vec3(-math.sin(heading), math.cos(heading), 0.0)
        right = Vec3(math.cos(heading), math.sin(heading), 0.0)
        move = Vec3(0.0, 0.0, 0.0)
        if "forward" in self.explore_keys:
            move += forward
        if "back" in self.explore_keys:
            move -= forward
        if "d" in self.explore_keys:
            move += right
        if "a" in self.explore_keys:
            move -= right
        if move.length() > 0.0:
            move.normalize()
            self.explore_pos += move * (3.1 * dt)
        self._clamp_explore()
        self.camera.setPos(self.explore_pos)
        self.camera.setHpr(self.explore_h, 0.0, 0.0)
        nearest = None
        best = 1.7
        for name, pos in self.hotspots.items():
            delta = pos - self.explore_pos
            delta.z = 0.0
            dist = delta.length()
            if dist < best:
                best = dist
                nearest = name
        if nearest != self.near_hotspot:
            self.near_hotspot = nearest
            if nearest:
                self._set_status(self._hotspot_label(nearest), "Look closer.")
            else:
                self._set_status("Walking", "The bar is quiet until you stop at something.")
        for glow in self.soul_nodes:
            label = glow.getChild(0) if glow.getNumChildren() else None
            if label is None:
                continue
            if glow.getPythonTag("soul-spot") == self.near_hotspot:
                label.show()
            else:
                label.hide()

    def _clamp_explore(self) -> None:
        """Keep the walker inside the current room."""
        if self.explore_room == "bar":
            self.explore_pos.x = max(-5.8, min(5.8, self.explore_pos.x))
            self.explore_pos.y = max(-4.6, min(5.6, self.explore_pos.y))
            if -4.4 < self.explore_pos.x < 4.4 and 0.35 < self.explore_pos.y < 2.9:
                self.explore_pos.y = 0.35 if self.explore_pos.y < 1.6 else 2.9
        else:
            origin = 18.0 if self.explore_room == "restroom" else -18.0
            self.explore_pos.x = max(origin - 2.2, min(origin + 2.2, self.explore_pos.x))
            self.explore_pos.y = max(-2.2, min(2.4, self.explore_pos.y))

    def _hotspot_label(self, name: str) -> str:
        labels = {
            "mirror": "Mirror",
            "shelf": "Shelf",
            "bottle": "Bottles",
            "note": "Note",
            "notes": "Notes book",
            "cards": "Card case",
            "gramophone": "Gramophone",
            "armor": "Armor",
            "door": "Restroom door",
            "counter": "Counter",
            "stool": "Stool",
            "room": "Back room",
            "painting": "Painting",
            "left_painting": "Left painting",
            "bunny": "Black bunny",
            "stairs": "Stairs",
            "leave": "Door",
        }
        souls = [offer for offer in self.soul_offers if offer.spot == name]
        if souls:
            if len(souls) == 1:
                price = "Free" if souls[0].price == 0 else f"{souls[0].price} coins"
                return f"{souls[0].name}  {price}"
            return f"{len(souls)} souls"
        return labels.get(name, name)

    def _explore_interact(self, hotspot: Optional[str] = None) -> None:
        """Use the hotspot under the crosshair, or a named one."""
        if self.phase != "explore":
            return
        name = hotspot or self.near_hotspot
        if not name:
            return
        souls = [offer for offer in self.soul_offers if offer.spot == name]
        if len(souls) == 1:
            self._offer_soul(souls[0])
            return
        if len(souls) > 1:
            self._choose_shared_soul(souls)
            return
        if name == "stool":
            self._stool_talk()
            return
        if name == "notes":
            self._show_notes_book()
            return
        if name == "cards":
            self._show_card_case()
            return
        if name in HOTSPOT_INSPECT and name != "door":
            soul_here = next((offer for offer in self.soul_offers if offer.spot == name), None)
            if soul_here is None:
                self._set_status(self._hotspot_label(name), HOTSPOT_INSPECT[name])
                return
        if name == "door":
            self._set_status("Restroom door", HOTSPOT_INSPECT["door"])
            return
        if name == "room":
            self._enter_room()
            return
        if name == "painting":
            self._see_painting()
            return
        if name == "bunny":
            kept = self.player.add_coins(50)
            self._unlock("bunny")
            self.hotspots.pop("bunny", None)
            self._clear_bunny()
            if self.run_state.story_level < 5:
                progress.remember_note(self.meta, "bunny")
                self._persist()
                self._set_status("Black bunny", f"It leaves {kept} coins and a note.")
            else:
                self._persist()
                self._set_status("Black bunny", f"It leaves {kept} coins and is gone.")
            return
        if name == "stairs":
            self._leave_restroom()
            return
        if name == "leave":
            self._begin_explore("bar")
            return
        if name == "note":
            self._set_status("Note", HOTSPOT_INSPECT["note"])
            return
        self._set_status(self._hotspot_label(name), HOTSPOT_INSPECT.get(name, "Nothing answers. The bar keeps its quiet."))

    def _place_bunny(self, room: str) -> None:
        """Hide the black bunny at one of eight spots, if it appears."""
        spots = {
            "bar": (
                Vec3(0.15, -1.85, 1.15),
                Vec3(3.8, -2.5, 1.15),
                Vec3(4.7, 2.6, 1.15),
                Vec3(0.0, 0.28, 1.15),
                Vec3(5.15, 0.55, 1.15),
            ),
            "restroom": (Vec3(19.15, -0.35, 1.15),),
            "chamber": (Vec3(-19.15, 0.75, 1.15), Vec3(-16.85, -0.55, 1.15)),
        }
        choices = spots.get(room, ())
        self._clear_bunny()
        if not choices or random.random() >= 0.45:
            return
        self._show_bunny(random.choice(choices))

    def _clear_bunny(self) -> None:
        """Remove the bunny model if it is in the room."""
        if self.bunny_node is not None and not self.bunny_node.isEmpty():
            self.bunny_node.removeNode()
        self.bunny_node = None

    def _show_bunny(self, spot: Vec3) -> None:
        """Place a small black bunny at one hiding spot."""
        self._clear_bunny()
        self.hotspots["bunny"] = spot
        root = self.world.attachNewNode("bunny")
        sit_z = 0.92
        if abs(spot.x - 3.8) < 0.2 and abs(spot.y + 2.5) < 0.2:
            sit_z = 0.72
        elif abs(spot.x - 4.7) < 0.2 and abs(spot.y - 2.6) < 0.2:
            sit_z = 0.74
        root.setPos(spot.x, spot.y, sit_z)
        fur = Vec4(0.28, 0.22, 0.24, 1.0)
        body = make_sphere("bunny-body", 0.14, fur, slices=10, stacks=8)
        body.reparentTo(root)
        body.setScale(1.15, 1.45, 0.9)
        body.setLightOff(1)
        head = make_sphere("bunny-head", 0.10, fur, slices=10, stacks=8)
        head.reparentTo(root)
        head.setPos(0.0, -0.16, 0.12)
        head.setLightOff(1)
        for side, sx in (("l", -0.055), ("r", 0.055)):
            ear = make_cylinder(f"bunny-ear-{side}", 0.022, 0.18, fur, segments=8, radius_top=0.014)
            ear.reparentTo(root)
            ear.setPos(sx, -0.16, 0.24)
            ear.setLightOff(1)
        eye = Vec4(0.95, 0.28, 0.32, 1.0)
        for side, sx in (("l", -0.045), ("r", 0.045)):
            pupil = make_sphere(f"bunny-eye-{side}", 0.024, eye, slices=6, stacks=4)
            pupil.reparentTo(root)
            pupil.setPos(sx, -0.26, 0.15)
            pupil.setLightOff(1)
        self.bunny_node = root

    def _choose_shared_soul(self, souls: list[progress.SoulOffer]) -> None:
        """Let the player pick one soul when two share a home spot."""
        self.phase = "soul"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "SOULS"
        self.overlay_body["text"] = "More than one soul waits in the same place."
        start = -0.08
        columns = 2 if len(souls) > 4 else 1
        for index, soul in enumerate(souls):
            price = "Free" if soul.price == 0 else f"{soul.price}"
            column = index % columns
            row = index // columns
            x = 0.0 if columns == 1 else (-0.42 if column == 0 else 0.42)
            self._add_overlay_button(f"{soul.name}  {price}", x, start - row * 0.14, self._offer_soul, [soul])
        rows = (len(souls) + columns - 1) // columns
        self._add_overlay_button("LEAVE IT", 0.0, start - rows * 0.14 - 0.04, self._leave_soul)
        self.overlay.show()
        self._refresh_hud()

    def _offer_soul(self, soul: progress.SoulOffer) -> None:
        """Ask whether to swallow the soul in front of the player."""
        self.pending_soul = soul
        self.phase = "soul"
        self.busy = True
        self._clear_overlay_buttons()
        price = "Free" if soul.price == 0 else f"{soul.price} coins"
        self.overlay_title["text"] = soul.name
        self.overlay_body["text"] = f"{soul.detail}\nCost: {price}"
        self._add_overlay_button("SWALLOW", -0.42, -0.42, self._swallow_pending)
        self._add_overlay_button("LEAVE IT", 0.42, -0.42, self._leave_soul)
        self.overlay.show()
        self._refresh_hud()

    def _swallow_pending(self) -> None:
        soul = self.pending_soul
        if soul is None:
            return
        if self.player.coins < soul.price:
            self._set_status(soul.name, f"The soul wants {soul.price} coins.")
            self._leave_soul()
            return
        self.player.coins -= soul.price
        self._note_coins()
        self._play_sound("soul")
        message = progress.swallow_soul(self.run_state, self.meta, soul.soul_id)
        if soul.soul_id == "silver":
            self._unlock("silver")
        elif soul.soul_id == "golden":
            self._unlock("golden")
        if self.run_state.cursed >= 3:
            self.player.lives = 0
            message += " The third cursed soul takes your candles."
        self.soul_offers = [offer for offer in self.soul_offers if offer.soul_id != soul.soul_id]
        self._sync_player()
        self._persist()
        self.pending_soul = None
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.phase = "explore"
        self.busy = False
        self._spawn_souls()
        self._set_status(soul.name, message)
        self._refresh_hud()

    def _leave_soul(self) -> None:
        self.pending_soul = None
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.phase = "explore"
        self.busy = False
        self._refresh_hud()

    def _see_painting(self) -> None:
        """Advance the three paintings in order."""
        if self.run_state.story_level >= 5:
            self._set_status("Painting", "The paintings stay covered in 99 Showdowns.")
            return
        step = self.meta.paintings
        room = self.explore_room
        if step == 0 and room != "chamber":
            self._set_status("Painting", "Cloth still covers this one. Another room comes first.")
            return
        if step == 1 and room != "restroom":
            self._set_status("Painting", "The next painting is not in this room.")
            return
        if step == 2 and room != "bar":
            self._set_status("Painting", "The last painting hangs in the bar.")
            return
        if step >= 3:
            self._set_status("Painting", "All three paintings have already opened.")
            return
        self.meta.paintings = step + 1
        progress.remember_note(self.meta, f"panel{self.meta.paintings}")
        self._persist()
        if self.meta.paintings >= 3 and self.run_state.story_level in {3, 4}:
            self._finish_ending("pandora")
            return
        self._set_status("Painting", f"The painting opens. {self.meta.paintings} of 3. A note goes in the book.")

    def _enter_room(self) -> None:
        """Visit Femme's room after an Overkill on Level 3 or 4."""
        if self.run_state.story_level >= 5 or not self.run_state.room_ready:
            self._set_status("Back room", "The door stays shut. Femme is not waiting.")
            return
        self.meta.lust_unlocked = True
        self.meta.nights += 1
        self._unlock("one_night")
        self.run_state.room_ready = False
        self.run_state.room_visited = True
        self._persist()
        if self.meta.nights >= 3:
            self._finish_ending("lussuria")
            return
        self._begin_explore("chamber")
        self._set_status("Back room", "Femme lets you wait, then sends you back to the bar.")

    def _leave_restroom(self) -> None:
        """Climb back to the bar. An Overkill loss can end on the stairs."""
        if self.run_state.overkill_loss:
            chance = 0.05 if "darling" in self.meta.endings else 0.50
            if random.random() < chance:
                self.run_state.overkill_loss = False
                self._finish_ending("darling")
                return
        self.run_state.overkill_loss = False
        self._begin_explore("bar")

    def _stool_talk(self) -> None:
        """Sit down and let Femme offer the next showdown."""
        if self.run_state.story_level == 3 and self.run_state.round_number >= 3:
            self._level_three_choice()
            return
        if self.run_state.story_level == 1 and self.run_state.round_number >= 3 and not (self.run_state.keys & 1):
            self._set_status("The stool", dialogue.blocked_stool("silver"))
            return
        if self.run_state.story_level == 2 and self.run_state.round_number >= 3 and not (self.run_state.keys & 2):
            self._set_status("The stool", dialogue.blocked_stool("golden"))
            return
        if self.run_state.story_level == 4 and self.run_state.round_number >= 3:
            self._set_status("The stool", dialogue.blocked_stool("ending"))
            return
        self.phase = "choice"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "THE STOOL"
        self.overlay_body["text"] = dialogue.stool_prompt(self.run_state.story_level, self.run_state.hell_round)
        challenge = self._add_overlay_button("CHALLENGE FEMME", 0.0, -0.12, self._challenge_femme)
        chat = self._add_overlay_button("ONE DRINK, ONE CHAT", 0.0, -0.28, self._one_drink_chat)
        stay = self._add_overlay_button("CONTINUE EXPLORING", 0.0, -0.44, self._continue_exploring)
        buttons = [challenge, chat, stay]
        if self.run_state.story_level >= 5:
            upcoming = self.run_state.hell_round + 1
            if upcoming < 95:
                buttons.append(self._add_overlay_button("SKIP 5  400", -0.42, -0.62, self._skip_hell, [5]))
            if upcoming < 90:
                buttons.append(self._add_overlay_button("SKIP 10  800", 0.42, -0.62, self._skip_hell, [10]))
        for btn in buttons:
            btn["frameSize"] = (-5.2, 5.2, -0.75, 0.95)
        self.overlay.show()
        self._refresh_hud()

    def _skip_hell(self, rounds: int) -> None:
        """Spend coins to skip Hell showdowns without paying the missed wins."""
        cost = progress.SKIP_FIVE_COST if rounds == 5 else progress.SKIP_TEN_COST
        if self.run_state.story_level < 5:
            return
        if self.player.coins < cost:
            self._set_status("The stool", f"Femme wants {cost} coins to skip ahead.")
            return
        upcoming = self.run_state.hell_round + 1
        if rounds == 5 and upcoming >= 95:
            self._set_status("The stool", "The five-round skip is closed.")
            return
        if rounds == 10 and upcoming >= 90:
            self._set_status("The stool", "The ten-round skip is closed.")
            return
        landing = upcoming + rounds
        if landing > 99:
            self._set_status("The stool", "That skip would pass the last showdown.")
            return
        self.player.coins -= cost
        self._note_coins()
        self.run_state.hell_round = landing
        self.overlay.hide()
        self._clear_overlay_buttons()
        self._persist()
        self._start_round()

    def _show_notes_book(self) -> None:
        """Open the notes collected on this save."""
        self.phase = "notes"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "NOTES"
        if not self.meta.notes:
            body = "The book is blank."
        else:
            lines = []
            for note_id in self.meta.notes:
                title, text = progress.NOTES.get(note_id, (note_id, ""))
                lines.append(f"{title}\n{text}")
            body = "\n\n".join(lines)
        self.overlay_body["text"] = body
        self.overlay_body["text_scale"] = 0.72
        self._add_overlay_button("CLOSE", 0.0, -0.62, self._close_bar_overlay)
        self.overlay.show()
        self._refresh_hud()

    def _show_card_case(self) -> None:
        """Show the hand and which cards swallowed souls have unlocked."""
        self.phase = "cards"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "CARDS"
        hand = ", ".join(card.name for card in self.player.hand) or "empty"
        lines = [f"Hand: {hand}", f"Check, Double-Fist, Cool Off  Lv {self.run_state.basic_level}"]
        sin_levels = self._sin_card_levels()
        for family, (title, _drink, effect) in progress.SIN_FAMILIES.items():
            tier = self.run_state.sin_tier.get(family, 0)
            if tier < 1:
                lines.append(f"{title}: locked")
            else:
                name = progress.CARD_INFO[effect][0]
                lines.append(f"{title}: {name}  Lv {sin_levels.get(family, 1)}")
        self.overlay_body["text"] = "\n".join(lines)
        self.overlay_body["text_scale"] = 0.78
        self._add_overlay_button("CLOSE", 0.0, -0.62, self._close_bar_overlay)
        self.overlay.show()
        self._refresh_hud()

    def _close_bar_overlay(self) -> None:
        """Close a bar overlay and keep walking."""
        self.overlay_body["text_scale"] = 1
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.phase = "explore"
        self.busy = False
        self._set_status("The bar", "The room is yours to walk.")
        self._refresh_hud()

    def _continue_exploring(self) -> None:
        """Leave the stool and keep walking the bar."""
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.phase = "explore"
        self.busy = False
        self._set_status("The bar", "The room is yours to walk.")
        self._refresh_hud()

    def _one_drink_chat(self) -> None:
        """Let Femme talk over one drink before the next showdown."""
        self.phase = "chat"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "FEMME"
        self.overlay_body["text"] = dialogue.chat_script(
            self.run_state.story_level,
            self.run_state.round_number,
            self.run_state.hell_round,
            self._femme_ratio(self.player),
            self._femme_ratio(self.femme),
            self.run_state.keys,
            self.run_state.fragment,
            self.run_state.room_ready,
            self.meta.nights,
        )
        self.overlay_body["text_scale"] = 0.86
        self._show_femme(FEMME_OFFER, hold=1.2)
        self._add_overlay_button("DRINK", 0.0, -0.46, self._finish_chat)
        self.overlay.show()
        self._refresh_hud()

    def _finish_chat(self) -> None:
        """Take the chat drink, then start the next showdown with +1 intoxication."""
        if self.phase != "chat":
            return
        self.overlay_body["text_scale"] = 1
        self.run_state.chat_boost = True
        self._challenge_femme()

    def _challenge_femme(self) -> None:
        """Start the next showdown, or open the next story Level."""
        self.overlay.hide()
        self._clear_overlay_buttons()
        if self.run_state.story_level >= 5:
            self.run_state.hell_round += 1
            self._start_round()
            return
        if self.run_state.round_number < 3:
            self.run_state.round_number += 1
            self._start_round()
            return
        if self.run_state.story_level == 1:
            if not (self.run_state.keys & 1):
                self._set_status("The stool", dialogue.blocked_stool("silver"))
                return
            self.run_state.story_level = 2
            self.run_state.round_number = 1
            self._start_round()
            return
        if self.run_state.story_level == 2:
            if not (self.run_state.keys & 2):
                self._set_status("The stool", dialogue.blocked_stool("golden"))
                return
            self.run_state.story_level = 3
            self.run_state.round_number = 1
            self.run_state.keys = 0
            self._start_round()
            return
        self._set_status("The stool", dialogue.blocked_stool("ending"))

    def _level_three_choice(self) -> None:
        """Offer the Level 3 door choices after both keys return."""
        self.phase = "choice"
        self.busy = True
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "THE STOOL"
        close_ready = "riveder" in self.meta.endings
        self.overlay_body["text"] = dialogue.door_prompt(self.run_state.fragment, close_ready)
        self._add_overlay_button("KEEP GOING", 0.0, -0.08, self._keep_going_level_three)
        if close_ready:
            self._add_overlay_button("CLOSE HELL", 0.0, -0.24, self._close_hell_choice)
        else:
            self._add_overlay_button("OPEN THE DOOR", 0.0, -0.24, self._open_story_door)
        self._add_overlay_button("ONE DRINK, ONE CHAT", 0.0, -0.40, self._one_drink_chat)
        self._add_overlay_button("CONTINUE EXPLORING", 0.0, -0.56, self._continue_exploring)
        self.overlay.show()
        self._refresh_hud()

    def _keep_going_level_three(self) -> None:
        """Play another Level 3 showdown after the third win."""
        if self.run_state.story_level != 3:
            return
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.run_state.round_number = 3
        self._start_round()

    def _leave_choice(self) -> None:
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.phase = "explore"
        self.busy = False
        self._refresh_hud()

    def _open_story_door(self) -> None:
        if self.run_state.cursed >= 3:
            self._finish_ending("cocyrus")
            return
        self._finish_ending("riveder")

    def _close_hell_choice(self) -> None:
        if not self.run_state.fragment:
            self._finish_ending("behold")
            return
        self.phase = "choice"
        self._clear_overlay_buttons()
        self.overlay_title["text"] = "THE MEMORY"
        self.overlay_body["text"] = "Swallow the pain of reality, or fear it."
        self._add_overlay_button("SWALLOW", -0.42, -0.42, self._begin_level_four)
        self._add_overlay_button("FEAR IT", 0.42, -0.42, self._finish_ending, ["behold"])
        self.overlay.show()

    def _begin_level_four(self) -> None:
        self.overlay.hide()
        self._clear_overlay_buttons()
        self.run_state.story_level = 4
        self.run_state.round_number = 1
        self._unlock("delirium")
        self._start_round()

    def _finish_ending(self, ending_id: str) -> None:
        """Show an ending overlay with rematch controls."""
        self.phase = "ending"
        self.busy = True
        progress.clear_run()
        self._clear_explore()
        self._clear_cups()
        self.queue = []
        if ending_id not in self.meta.endings:
            self.meta.endings.append(ending_id)
        ending_unlock = progress.ENDING_ACHIEVEMENTS.get(ending_id)
        if ending_unlock:
            self._unlock(ending_unlock)
        if ending_id == "paradise":
            self.meta.hell_mode = True
        if self.run_state.story_coins >= 0:
            self._restore_story_progress()
        else:
            self.meta.coins = self.player.coins
        self._persist()
        title, body = progress.ENDINGS.get(ending_id, ("ENDING", "The bar goes quiet."))
        pose = FEMME_DOWN if ending_id in {"goddess", "paradise", "toast", "riveder"} else (3, 4, 17, 62, 15)
        self._clear_femme_beats()
        self._show_femme(pose, lock=True)
        self._clear_overlay_buttons()
        self.overlay_title["text"] = title
        self.overlay_body["text"] = body
        self._add_overlay_button("SIT DOWN", -0.42, -0.42, self._choose_difficulty, [False])
        self._add_overlay_button("LEAVE", 0.42, -0.42, self._request_quit)
        self.overlay.show()
        self._set_status(title, "")
        self._refresh_hud()
