"""Glass presentation helpers and the tumbler scene graph."""

from __future__ import annotations

import math
import random
from typing import Optional

from panda3d.core import (
    NodePath,
    Shader,
    TextNode,
    TransparencyAttrib,
    Vec3,
    Vec4,
)

from reflux_geom import (
    apply_material,
    make_cylinder,
    make_disk,
    make_soft_disk,
    make_sphere,
    make_tube,
)
from reflux_rules import Cup

COUNTER_Z = 1.18
CUP_Y = 1.38
CUP_SPACING = 0.56


def cup_category(cup: "Cup") -> str:
    """Map a glass to a short public label. Doubled drinks keep their name."""
    if cup.name == "Water" or cup.potency < 0:
        return "Water"
    if cup.name in {"Hellspirytus", "Astaquila"}:
        return "Spirit"
    if cup.name in {"Hellquila", "Satavodka", "Mammotreau", "Leviavit", "Beelzebourbon"}:
        return "Strong"
    if cup.name in {"Hellmouth", "Lucifabsinthe", "Belphemead", "Asmoretto"}:
        return "Weak"
    if cup.potency >= 9:
        return "Spirit"
    if cup.potency >= 5:
        return "Strong"
    return "Weak"


def liquid_color(cup: "Cup") -> Vec4:
    """Return the inner-liquid color for a glass's current reveal state."""
    if not cup.revealed:
        return Vec4(0.18, 0.08, 0.22, 0.92)
    category = cup_category(cup)
    if category == "Water":
        return Vec4(0.35, 0.72, 1.00, 0.90)
    if category == "Weak":
        return Vec4(0.92, 0.62, 0.22, 0.95)
    if category == "Strong":
        return Vec4(0.95, 0.18, 0.28, 0.95)
    return Vec4(0.62, 0.16, 0.78, 0.95)


def liquid_fill(cup: "Cup") -> float:
    """Return a 0..1 fill amount used to scale the liquid mesh."""
    if not cup.revealed:
        return 0.62
    magnitude = min(12.0, float(abs(cup.potency)))
    if abs(cup.potency) > 12:
        return 0.92
    return 0.34 + 0.52 * (magnitude / 12.0)


def cup_slot_pos(index: int, count: int) -> Vec3:
    """Return the counter position for a cup index in the current queue."""
    start = -CUP_SPACING * (max(1, count) - 1) * 0.5
    return Vec3(start + index * CUP_SPACING - 0.16, CUP_Y, COUNTER_Z + 0.17)


class CupView:
    """Scene graph for one hollow tumbler, liquid, bubbles, and shadow."""

    def __init__(self, parent: NodePath, cup: Cup, glass_shader: Optional[Shader] = None) -> None:
        self.cup = cup
        self.root = parent.attachNewNode("cup-view")
        self.highlight = False
        glass_color = Vec4(0.82, 0.90, 0.96, 0.18)

        self.shadow = make_soft_disk("shadow", 0.22, Vec4(0.01, 0.005, 0.01, 0.62), segments=24)
        self.shadow.reparentTo(self.root)
        self.shadow.setZ(-0.155)
        self.shadow.setTransparency(TransparencyAttrib.MAlpha)
        self.shadow.setDepthWrite(False)
        self.shadow.setBin("transparent", 10)

        self.base = make_cylinder("base", 0.142, 0.036, Vec4(0.74, 0.82, 0.88, 0.42), segments=28)
        self.base.reparentTo(self.root)
        self.base.setZ(-0.148)
        self.base.setTransparency(TransparencyAttrib.MAlpha)
        apply_material(self.base, 80, Vec4(0.95, 0.98, 1.0, 1))

        self.glass = make_tube("glass", 0.128, 0.26, glass_color, segments=32, radius_top=0.150)
        self.glass.reparentTo(self.root)
        self.glass.setTransparency(TransparencyAttrib.MAlpha)
        self.glass.setTwoSided(True)
        self.glass.setDepthWrite(False)
        self.glass.setBin("transparent", 30)
        apply_material(self.glass, 110, Vec4(1.0, 1.0, 1.0, 1))
        if glass_shader is not None:
            self.glass.setShaderAuto(False)
            self.glass.setShader(glass_shader, 1)

        self.inner = make_tube("inner", 0.110, 0.22, Vec4(0.86, 0.92, 0.97, 0.10), segments=28, radius_top=0.130)
        self.inner.reparentTo(self.root)
        self.inner.setTransparency(TransparencyAttrib.MAlpha)
        self.inner.setTwoSided(True)
        self.inner.setDepthWrite(False)
        self.inner.setBin("transparent", 28)
        if glass_shader is not None:
            self.inner.setShaderAuto(False)
            self.inner.setShader(glass_shader, 1)

        self.rim = make_cylinder("rim", 0.158, 0.018, Vec4(0.78, 0.84, 0.90, 0.55), segments=28)
        self.rim.reparentTo(self.root)
        self.rim.setZ(0.128)
        self.rim.setTransparency(TransparencyAttrib.MAlpha)
        apply_material(self.rim, 120, Vec4(1.0, 1.0, 1.0, 1))

        self.liquid = make_cylinder("liquid", 0.102, 0.18, Vec4(1.0, 1.0, 1.0, 1.0), segments=24, radius_top=0.116)
        self.liquid.reparentTo(self.root)
        self.liquid.setTransparency(TransparencyAttrib.MAlpha)
        self.liquid.setBin("transparent", 20)

        self.meniscus = make_disk("meniscus", 0.108, Vec4(1.0, 1.0, 1.0, 0.72), segments=24)
        self.meniscus.reparentTo(self.root)
        self.meniscus.setTransparency(TransparencyAttrib.MAlpha)
        self.meniscus.setBin("transparent", 22)
        apply_material(self.meniscus, 90, Vec4(1.0, 1.0, 1.0, 1))

        self.glow = make_disk("glow", 0.24, Vec4(1.0, 1.0, 1.0, 1.0), segments=22)
        self.glow.reparentTo(self.root)
        self.glow.setZ(-0.148)
        self.glow.setTransparency(TransparencyAttrib.MAlpha)
        self.glow.setDepthWrite(False)
        self.glow.setBin("transparent", 12)

        self.bubbles: list[NodePath] = []
        self.bubble_phase: list[float] = []
        for i in range(6):
            bubble = make_sphere(f"bubble-{i}", 0.014 + 0.004 * (i % 3), Vec4(1, 1, 1, 0.55), slices=8, stacks=6)
            bubble.reparentTo(self.root)
            bubble.setTransparency(TransparencyAttrib.MAlpha)
            bubble.setDepthWrite(False)
            bubble.setBin("transparent", 24)
            self.bubbles.append(bubble)
            self.bubble_phase.append(random.random())

        self.label = TextNode("cup-label")
        self.label.setAlign(TextNode.ACenter)
        self.label.setTextColor(1.0, 0.93, 0.75, 1.0)
        body_font = TextNode.getDefaultFont()
        if body_font is not None:
            self.label.setFont(body_font)
        self.label_np = self.root.attachNewNode(self.label)
        self.label_np.setScale(0.14)
        self.label_np.setPos(0.0, -0.04, 0.20)
        self.label_np.setBillboardPointEye()
        self.label_np.hide()
        self.refresh()

    def liquid_top(self) -> float:
        """Return the local Z of the liquid surface."""
        return -0.12 + 0.18 * liquid_fill(self.cup)

    def refresh(self) -> None:
        """Update liquid color, fill height, meniscus, and the potency label."""
        color = liquid_color(self.cup)
        fill = liquid_fill(self.cup)
        self.liquid.setScale(1.0, 1.0, fill)
        self.liquid.setZ(-0.12 + 0.09 * fill)
        self.liquid.setColorScale(color)
        if self.cup.revealed:
            emission = Vec4(color.x * 0.35, color.y * 0.35, color.z * 0.35, 1.0)
            apply_material(self.liquid, 28, Vec4(0.6, 0.6, 0.6, 1), emission)
            sign = "+" if self.cup.potency > 0 else ""
            self.label.setText(f"{sign}{self.cup.potency}")
        else:
            apply_material(self.liquid, 12, Vec4(0.2, 0.15, 0.25, 1))
            self.label.setText("?")
        surface = self.liquid_top()
        self.meniscus.setZ(surface)
        self.meniscus.setColorScale(color.x, color.y, color.z, 0.8)
        for bubble in self.bubbles:
            bubble.setColorScale(1.0, 1.0, 1.0, 0.35 if not self.cup.revealed else 0.7)

    def set_highlight(self, active: bool) -> None:
        """Mark whether this cup should pulse as the next active cup."""
        self.highlight = active
        if not active:
            self.glow.setColorScale(1.0, 1.0, 1.0, 0.0)

    def update_fx(self, t: float, dt: float) -> None:
        """Animate bubbles and the active-cup glow."""
        top = self.liquid_top()
        bottom = -0.10
        for i, bubble in enumerate(self.bubbles):
            self.bubble_phase[i] = (self.bubble_phase[i] + dt * (0.35 + 0.08 * i)) % 1.0
            phase = self.bubble_phase[i]
            ang = t * 1.4 + i
            radius = 0.04 + 0.02 * (i % 3)
            bubble.setPos(math.cos(ang) * radius, math.sin(ang) * radius, bottom + (top - bottom) * phase)
        if self.highlight:
            pulse = 0.38 + 0.22 * (0.5 + 0.5 * math.sin(t * 5.2))
            self.glow.setColorScale(1.0, 0.84, 0.28, pulse)

    def destroy(self) -> None:
        """Remove this cup from the scene graph."""
        if not self.root.isEmpty():
            self.root.removeNode()
