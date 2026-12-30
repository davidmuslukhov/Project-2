"""Procedural Panda3D geometry, textures, materials, and the glass shader."""

from __future__ import annotations

import math
from typing import Callable, Optional

from panda3d.core import (
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    Material,
    NodePath,
    PNMImage,
    Shader,
    Texture,
    Vec3,
    Vec4,
)


def apply_material(
    node: NodePath,
    shininess: float,
    specular: Vec4,
    emission: Optional[Vec4] = None,
) -> None:
    """Attach a simple lit material so auto-shader highlights read clearly."""
    material = Material()
    material.setShininess(shininess)
    material.setSpecular(specular)
    if emission is not None:
        material.setEmission(emission)
    node.setMaterial(material, 1)


GLASS_VERT = """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat3 p3d_NormalMatrix;
attribute vec4 p3d_Vertex;
attribute vec3 p3d_Normal;
attribute vec4 p3d_Color;
varying vec3 v_normal;
varying vec3 v_view;
varying vec4 v_color;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    v_normal = normalize(p3d_NormalMatrix * p3d_Normal);
    vec4 view_pos = p3d_ModelViewMatrix * p3d_Vertex;
    v_view = normalize(-view_pos.xyz);
    v_color = p3d_Color;
}
"""

GLASS_FRAG = """
#version 120
varying vec3 v_normal;
varying vec3 v_view;
varying vec4 v_color;
void main() {
    vec3 n = normalize(v_normal);
    vec3 v = normalize(v_view);
    vec3 light = normalize(vec3(0.22, 0.18, 0.96));
    float ndotv = abs(dot(n, v));
    float fresnel = pow(1.0 - ndotv, 3.2);
    vec3 half_v = normalize(light + v);
    float spec = pow(max(dot(n, half_v), 0.0), 92.0);
    float broad = pow(max(dot(n, half_v), 0.0), 18.0);
    float thickness = 0.18 + 0.55 * (1.0 - ndotv);
    vec3 tint = mix(v_color.rgb, vec3(0.72, 0.84, 0.92), 0.18);
    vec3 rgb = tint * (0.16 + 0.34 * thickness)
        + vec3(0.78, 0.88, 1.0) * fresnel * 0.72
        + vec3(1.0, 0.96, 0.88) * spec * 0.95
        + vec3(0.85, 0.90, 1.0) * broad * 0.12;
    float alpha = mix(0.035, 0.58, fresnel) + thickness * 0.08 + spec * 0.22;
    gl_FragColor = vec4(rgb, clamp(alpha, 0.04, 0.82));
}
"""


def make_glass_shader() -> Optional[Shader]:
    """Compile the in-file glass shader, or return None if the driver rejects it."""
    try:
        shader = Shader.make(Shader.SL_GLSL, GLASS_VERT, GLASS_FRAG)
        if shader is None:
            return None
        return shader
    except Exception:
        return None


def _finish_texture(name: str, image: PNMImage) -> Texture:
    """Wrap a generated image in a repeating filtered texture."""
    texture = Texture(name)
    texture.load(image)
    texture.setWrapU(Texture.WM_repeat)
    texture.setWrapV(Texture.WM_repeat)
    texture.setMinfilter(Texture.FT_linear_mipmap_linear)
    texture.setMagfilter(Texture.FT_linear)
    texture.setAnisotropicDegree(8)
    return texture


def _hash01(x: int, y: int, seed: int) -> float:
    """Return a stable 0..1 hash for procedural texture noise."""
    n = (x * 374761393 + y * 668265263 + seed * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777215.0


def _smooth_noise(x: float, y: float, seed: int) -> float:
    """Bilinear value noise used by the bar surface textures."""
    x0 = int(math.floor(x))
    y0 = int(math.floor(y))
    fx = x - x0
    fy = y - y0
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    n00 = _hash01(x0, y0, seed)
    n10 = _hash01(x0 + 1, y0, seed)
    n01 = _hash01(x0, y0 + 1, seed)
    n11 = _hash01(x0 + 1, y0 + 1, seed)
    nx0 = n00 + (n10 - n00) * fx
    nx1 = n01 + (n11 - n01) * fx
    return nx0 + (nx1 - nx0) * fy


def make_wood_texture(name: str, base: tuple[float, float, float], seed: float = 0.0) -> Texture:
    """Generate stained wood with plank seams, grain, pores, and a few knots."""
    width, height = 384, 384
    image = PNMImage(width, height)
    sin = math.sin
    base_r, base_g, base_b = base
    seed_i = int(seed * 100.0) + 17
    plank_h = 48
    set_xel = image.setXel
    for y in range(height):
        plank = y // plank_h
        local_y = y - plank * plank_h
        offset = int(_hash01(plank, 3, seed_i) * width)
        tone = 0.90 + 0.16 * _hash01(plank, 9, seed_i)
        seam = local_y < 2 or local_y > plank_h - 3
        warp = sin((y * 0.031) + seed) * 6.0 + sin((y * 0.011) + seed * 1.7) * 9.0
        for x in range(width):
            gx = x + offset
            grain = sin((gx + warp) * 0.072)
            fine = sin((gx + warp) * 0.39 + y * 0.04) * 0.07
            pore = (_hash01(gx, y, seed_i) - 0.5) * 0.05
            ring = sin(gx * 0.017 + sin(y * 0.05 + seed) * 2.0) * 0.045
            shade = tone * (0.80 + 0.16 * grain + fine + pore + ring)
            if seam:
                shade *= 0.70
            knot = _hash01(plank, gx // 70, seed_i + 4)
            if knot > 0.93:
                dx = (gx % 70) - 28
                dy = local_y - 22
                dist = math.sqrt(dx * dx + dy * dy * 1.6)
                if dist < 11.0:
                    shade *= 0.62 + 0.03 * dist
            set_xel(
                x,
                y,
                min(1.0, base_r * shade),
                min(1.0, base_g * shade * 0.98),
                min(1.0, base_b * shade * 0.94),
            )
    return _finish_texture(name, image)


def make_polished_wood_texture(name: str, base: tuple[float, float, float], seed: float = 0.0) -> Texture:
    """Generate a varnished bar-top with long grain and almost no board gaps."""
    width, height = 384, 192
    image = PNMImage(width, height)
    sin = math.sin
    base_r, base_g, base_b = base
    seed_i = int(seed * 100.0) + 63
    set_xel = image.setXel
    for y in range(height):
        warp = sin(y * 0.04 + seed) * 5.0 + sin(y * 0.013 + seed) * 8.0
        for x in range(width):
            grain = sin((x + warp) * 0.045)
            fine = sin((x + warp) * 0.28 + y * 0.03) * 0.05
            pore = (_hash01(x, y, seed_i) - 0.5) * 0.035
            shade = 0.86 + 0.12 * grain + fine + pore
            set_xel(
                x,
                y,
                min(1.0, base_r * shade),
                min(1.0, base_g * shade),
                min(1.0, base_b * shade * 0.97),
            )
    return _finish_texture(name, image)


def make_floor_texture(name: str, base: tuple[float, float, float], seed: float = 0.0) -> Texture:
    """Generate worn floorboards with gaps, end joints, and scuffed varnish."""
    width, height = 384, 384
    image = PNMImage(width, height)
    sin = math.sin
    base_r, base_g, base_b = base
    seed_i = int(seed * 100.0) + 41
    board_w = 32
    set_xel = image.setXel
    for y in range(height):
        for x in range(width):
            board = x // board_w
            local_x = x - board * board_w
            joint = ((y + int(_hash01(board, 2, seed_i) * 90.0)) % 118) < 2
            gap = local_x < 2
            warp = sin(y * 0.028 + board) * 4.0
            grain = sin((y + warp + board * 13) * 0.11)
            fine = sin((y + board * 7) * 0.47) * 0.05
            wear = _smooth_noise(x * 0.035, y * 0.035, seed_i) * 0.10
            shade = 0.78 + 0.16 * grain + fine + wear
            shade *= 0.92 + 0.12 * _hash01(board, 5, seed_i)
            if gap or joint:
                shade *= 0.28
            set_xel(
                x,
                y,
                min(1.0, base_r * shade),
                min(1.0, base_g * shade),
                min(1.0, base_b * shade * 0.96),
            )
    return _finish_texture(name, image)


def make_plaster_texture(name: str, base: tuple[float, float, float]) -> Texture:
    """Generate dark damask wallpaper over mottled plaster."""
    width, height = 256, 256
    image = PNMImage(width, height)
    base_r, base_g, base_b = base
    set_xel = image.setXel
    for y in range(height):
        for x in range(width):
            plaster = (
                _smooth_noise(x * 0.045, y * 0.045, 3) * 0.07
                + _smooth_noise(x * 0.16, y * 0.16, 8) * 0.03
            )
            stain = max(0.0, _smooth_noise(x * 0.02, y * 0.02, 19) - 0.64) * 0.12
            shade = 0.96 + plaster - stain
            set_xel(
                x,
                y,
                min(1.0, base_r * shade),
                min(1.0, base_g * shade),
                min(1.0, base_b * shade),
            )
    return _finish_texture(name, image)


def make_cloth_texture(name: str, base: tuple[float, float, float]) -> Texture:
    """Generate a tight velvet weave with a soft nap."""
    width, height = 128, 128
    image = PNMImage(width, height)
    sin = math.sin
    base_r, base_g, base_b = base
    set_xel = image.setXel
    for y in range(height):
        for x in range(width):
            weave = 0.86 + 0.07 * sin(x * 1.15) * sin(y * 1.15)
            nap = 0.04 * sin((x + y) * 0.35) + 0.03 * _hash01(x, y, 11)
            shade = weave + nap
            set_xel(x, y, min(1.0, base_r * shade), min(1.0, base_g * shade), min(1.0, base_b * shade))
    return _finish_texture(name, image)


def make_leather_texture(name: str, base: tuple[float, float, float]) -> Texture:
    """Generate cracked bar-stool leather with a dull highlight grain."""
    width, height = 128, 128
    image = PNMImage(width, height)
    base_r, base_g, base_b = base
    set_xel = image.setXel
    for y in range(height):
        for x in range(width):
            grain = _smooth_noise(x * 0.22, y * 0.22, 23)
            pore = _hash01(x, y, 29)
            crack = 0.18 if _smooth_noise(x * 0.09, y * 0.31, 31) > 0.78 else 0.0
            shade = 0.78 + grain * 0.22 + pore * 0.05 - crack
            set_xel(x, y, min(1.0, base_r * shade), min(1.0, base_g * shade), min(1.0, base_b * shade))
    return _finish_texture(name, image)


def make_brass_texture(name: str) -> Texture:
    """Generate brushed brass with fine scratches and warm oxidation."""
    width, height = 128, 128
    image = PNMImage(width, height)
    sin = math.sin
    set_xel = image.setXel
    for y in range(height):
        for x in range(width):
            brush = 0.86 + 0.10 * sin(y * 1.7 + sin(x * 0.08) * 2.0)
            scratch = 0.08 if _hash01(x, y // 3, 7) > 0.985 else 0.0
            oxide = _smooth_noise(x * 0.05, y * 0.05, 13) * 0.08
            shade = brush - scratch - oxide
            set_xel(x, y, min(1.0, 0.72 * shade), min(1.0, 0.52 * shade), min(1.0, 0.22 * shade))
    return _finish_texture(name, image)


def make_tile_texture(name: str, base: tuple[float, float, float]) -> Texture:
    """Generate glazed ceramic tile with grout lines and slight shade shifts."""
    width, height = 256, 256
    image = PNMImage(width, height)
    base_r, base_g, base_b = base
    tile = 32
    set_xel = image.setXel
    for y in range(height):
        for x in range(width):
            local_x = x % tile
            local_y = y % tile
            grout = local_x < 2 or local_y < 2
            chip = _hash01(x // tile, y // tile, 5)
            glaze = 0.92 + 0.06 * _smooth_noise(x * 0.2, y * 0.2, 15) + (chip - 0.5) * 0.06
            if local_x > tile - 5 or local_y > tile - 5:
                glaze *= 0.96
            if grout:
                set_xel(x, y, 0.28, 0.27, 0.26)
            else:
                set_xel(
                    x,
                    y,
                    min(1.0, base_r * glaze),
                    min(1.0, base_g * glaze),
                    min(1.0, base_b * glaze),
                )
    return _finish_texture(name, image)


def make_painting_texture(name: str, mood: str) -> Texture:
    """Generate a small oil-painting canvas for the bar walls."""
    width, height = 160, 200
    image = PNMImage(width, height)
    set_xel = image.setXel
    for y in range(height):
        v = y / float(height - 1)
        for x in range(width):
            u = x / float(width - 1)
            weave = 0.94 + 0.04 * ((x + y) % 3 == 0)
            if mood == "portrait":
                sky = (0.18 + 0.10 * (1.0 - v), 0.08, 0.10)
                face = max(0.0, 1.0 - ((u - 0.5) ** 2) / 0.045 - ((v - 0.42) ** 2) / 0.07)
                hair = max(0.0, 1.0 - ((u - 0.5) ** 2) / 0.07 - ((v - 0.28) ** 2) / 0.04)
                rgb = (
                    sky[0] + face * 0.42 + hair * 0.28,
                    sky[1] + face * 0.28 + hair * 0.08,
                    sky[2] + face * 0.22 + hair * 0.16,
                )
            elif mood == "landscape":
                hill = 0.55 + 0.08 * math.sin(u * 9.0)
                if v < 0.42:
                    rgb = (0.22 + 0.18 * (1.0 - v), 0.10, 0.14)
                elif v < hill:
                    rgb = (0.28, 0.12, 0.10)
                else:
                    rgb = (0.10, 0.12, 0.08)
                if 0.62 < u < 0.70 and 0.30 < v < 0.62:
                    rgb = (0.16, 0.10, 0.08)
            else:
                bottle = 1.0 if 0.42 < u < 0.58 and 0.28 < v < 0.78 else 0.0
                rgb = (0.16 + bottle * 0.28, 0.08 + bottle * 0.06, 0.07 + bottle * 0.04)
                if 0.30 < v < 0.36:
                    rgb = (0.34, 0.22, 0.10)
            stroke = (_smooth_noise(x * 0.18, y * 0.18, 44) - 0.5) * 0.06
            set_xel(
                x,
                y,
                min(1.0, max(0.0, rgb[0] * weave + stroke)),
                min(1.0, max(0.0, rgb[1] * weave + stroke)),
                min(1.0, max(0.0, rgb[2] * weave + stroke * 0.8)),
            )
    texture = _finish_texture(name, image)
    texture.setWrapU(Texture.WM_clamp)
    texture.setWrapV(Texture.WM_clamp)
    return texture


def _geom_node(name: str, vdata: GeomVertexData, tris: GeomTriangles) -> NodePath:
    """Wrap vertex data and triangles in a NodePath."""
    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return NodePath(node)


_MESH_CACHE: dict[tuple, NodePath] = {}
_MESH_CACHE_ROOT: Optional[NodePath] = None


def _mesh_cache_root() -> NodePath:
    """Return the off-scene parent that holds cached procedural meshes."""
    global _MESH_CACHE_ROOT
    if _MESH_CACHE_ROOT is None:
        _MESH_CACHE_ROOT = NodePath("mesh-cache")
    return _MESH_CACHE_ROOT


def _color_key(color: Vec4) -> tuple[float, float, float, float]:
    """Return a hashable color tuple for mesh-cache keys."""
    return (float(color.x), float(color.y), float(color.z), float(color.w))


def _mesh_clone(key: tuple, name: str) -> Optional[NodePath]:
    """Return a fresh copy of a cached mesh, or None on a miss."""
    proto = _MESH_CACHE.get(key)
    if proto is None or proto.isEmpty():
        return None
    inst = proto.copyTo(_mesh_cache_root())
    inst.detachNode()
    inst.setName(name)
    inst.show()
    return inst


def _mesh_store(key: tuple, node: NodePath) -> NodePath:
    """Keep a hidden prototype of a newly built mesh and return the original."""
    proto = node.copyTo(_mesh_cache_root())
    proto.hide()
    _MESH_CACHE[key] = proto
    return node


def _mesh_cached(key_builder: Callable):
    """Reuse identical procedural meshes instead of rebuilding their vertices."""

    def decorator(factory: Callable) -> Callable:
        def wrapped(*args, **kwargs):
            key = key_builder(*args, **kwargs)
            name = args[0] if args else str(kwargs.get("name", "mesh"))
            cached = _mesh_clone(key, name)
            if cached is not None:
                return cached
            return _mesh_store(key, factory(*args, **kwargs))

        wrapped.__name__ = factory.__name__
        wrapped.__doc__ = factory.__doc__
        return wrapped

    return decorator


def _writers(name: str) -> tuple[GeomVertexData, GeomVertexWriter, GeomVertexWriter, GeomVertexWriter]:
    """Create a V3N3C4 vertex data block and its writers."""
    fmt = GeomVertexFormat.getV3n3c4()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    vdata.setNumRows(0)
    return (
        vdata,
        GeomVertexWriter(vdata, "vertex"),
        GeomVertexWriter(vdata, "normal"),
        GeomVertexWriter(vdata, "color"),
    )


def _box_key(name: str, sx: float, sy: float, sz: float, color: Vec4) -> tuple:
    del name
    return ("box", float(sx), float(sy), float(sz), *_color_key(color))


@_mesh_cached(_box_key)
def make_box(name: str, sx: float, sy: float, sz: float, color: Vec4) -> NodePath:
    """Create an axis-aligned box centered on the origin."""
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = (
        ((0, 0, 1), ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz))),
        ((0, 0, -1), ((-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz))),
        ((0, 1, 0), ((-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz))),
        ((0, -1, 0), ((hx, -hy, hz), (-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz))),
        ((1, 0, 0), ((hx, -hy, hz), (hx, hy, hz), (hx, hy, -hz), (hx, -hy, -hz))),
        ((-1, 0, 0), ((-hx, hy, hz), (-hx, -hy, hz), (-hx, -hy, -hz), (-hx, hy, -hz))),
    )
    index = 0
    for nrm, corners in faces:
        for corner in corners:
            vertex.addData3(*corner)
            normal.addData3(*nrm)
            col.addData4(color)
        tris.addVertices(index, index + 1, index + 2)
        tris.addVertices(index, index + 2, index + 3)
        index += 4
    return _geom_node(name, vdata, tris)


def _cylinder_key(
    name: str,
    radius: float,
    height: float,
    color: Vec4,
    segments: int = 18,
    radius_top: Optional[float] = None,
) -> tuple:
    del name
    top = radius if radius_top is None else radius_top
    return ("cyl", float(radius), float(height), *_color_key(color), int(segments), float(top))


@_mesh_cached(_cylinder_key)
def make_cylinder(
    name: str,
    radius: float,
    height: float,
    color: Vec4,
    segments: int = 18,
    radius_top: Optional[float] = None,
) -> NodePath:
    """Create a vertical cylinder or truncated cone centered on the origin."""
    top_r = radius if radius_top is None else radius_top
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    hz = height * 0.5
    index = 0
    for i in range(segments):
        a0 = (2.0 * math.pi * i) / segments
        a1 = (2.0 * math.pi * (i + 1)) / segments
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (radius * c0, radius * s0, -hz)
        p1 = (radius * c1, radius * s1, -hz)
        p2 = (top_r * c1, top_r * s1, hz)
        p3 = (top_r * c0, top_r * s0, hz)
        n0 = Vec3(c0, s0, 0.15)
        n1 = Vec3(c1, s1, 0.15)
        n0.normalize()
        n1.normalize()
        for point, nrm in ((p0, n0), (p1, n1), (p2, n1), (p3, n0)):
            vertex.addData3(*point)
            normal.addData3(nrm)
            col.addData4(color)
        tris.addVertices(index, index + 1, index + 2)
        tris.addVertices(index, index + 2, index + 3)
        index += 4
    # Caps
    for z, nz, rad, reverse in ((hz, 1.0, top_r, False), (-hz, -1.0, radius, True)):
        center = index
        vertex.addData3(0.0, 0.0, z)
        normal.addData3(0.0, 0.0, nz)
        col.addData4(color)
        index += 1
        ring_start = index
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            vertex.addData3(rad * math.cos(ang), rad * math.sin(ang), z)
            normal.addData3(0.0, 0.0, nz)
            col.addData4(color)
            index += 1
        for i in range(segments):
            a = ring_start + i
            b = ring_start + ((i + 1) % segments)
            if reverse:
                tris.addVertices(center, b, a)
            else:
                tris.addVertices(center, a, b)
    return _geom_node(name, vdata, tris)


def _sphere_key(
    name: str,
    radius: float,
    color: Vec4,
    slices: int = 14,
    stacks: int = 10,
) -> tuple:
    del name
    return ("sph", float(radius), *_color_key(color), int(slices), int(stacks))


@_mesh_cached(_sphere_key)
def make_sphere(
    name: str,
    radius: float,
    color: Vec4,
    slices: int = 14,
    stacks: int = 10,
) -> NodePath:
    """Create a UV sphere centered on the origin."""
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    rows: list[list[int]] = []
    index = 0
    for stack in range(stacks + 1):
        v = stack / stacks
        phi = math.pi * v
        row: list[int] = []
        for sl in range(slices + 1):
            u = sl / slices
            theta = 2.0 * math.pi * u
            x = math.sin(phi) * math.cos(theta)
            y = math.sin(phi) * math.sin(theta)
            z = math.cos(phi)
            vertex.addData3(radius * x, radius * y, radius * z)
            normal.addData3(x, y, z)
            col.addData4(color)
            row.append(index)
            index += 1
        rows.append(row)
    for stack in range(stacks):
        for sl in range(slices):
            a = rows[stack][sl]
            b = rows[stack][sl + 1]
            c = rows[stack + 1][sl]
            d = rows[stack + 1][sl + 1]
            tris.addVertices(a, c, b)
            tris.addVertices(b, c, d)
    return _geom_node(name, vdata, tris)


def _tube_key(
    name: str,
    radius: float,
    height: float,
    color: Vec4,
    segments: int = 22,
    radius_top: Optional[float] = None,
) -> tuple:
    del name
    top = radius if radius_top is None else radius_top
    return ("tube", float(radius), float(height), *_color_key(color), int(segments), float(top))


@_mesh_cached(_tube_key)
def make_tube(
    name: str,
    radius: float,
    height: float,
    color: Vec4,
    segments: int = 22,
    radius_top: Optional[float] = None,
) -> NodePath:
    """Create an open cylinder wall with no end caps."""
    top_r = radius if radius_top is None else radius_top
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    hz = height * 0.5
    index = 0
    for i in range(segments):
        a0 = (2.0 * math.pi * i) / segments
        a1 = (2.0 * math.pi * (i + 1)) / segments
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        points = (
            ((radius * c0, radius * s0, -hz), Vec3(c0, s0, 0.12)),
            ((radius * c1, radius * s1, -hz), Vec3(c1, s1, 0.12)),
            ((top_r * c1, top_r * s1, hz), Vec3(c1, s1, 0.12)),
            ((top_r * c0, top_r * s0, hz), Vec3(c0, s0, 0.12)),
        )
        for point, nrm in points:
            nrm.normalize()
            vertex.addData3(*point)
            normal.addData3(nrm)
            col.addData4(color)
        tris.addVertices(index, index + 1, index + 2)
        tris.addVertices(index, index + 2, index + 3)
        index += 4
    return _geom_node(name, vdata, tris)


def _quad_key(name: str, sx: float, sz: float, color: Vec4) -> tuple:
    del name
    return ("quad", float(sx), float(sz), *_color_key(color))


@_mesh_cached(_quad_key)
def make_quad(name: str, sx: float, sz: float, color: Vec4) -> NodePath:
    """Create a vertical quad in the XZ plane, facing -Y."""
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    hx, hz = sx * 0.5, sz * 0.5
    corners = ((-hx, 0.0, -hz), (hx, 0.0, -hz), (hx, 0.0, hz), (-hx, 0.0, hz))
    for corner in corners:
        vertex.addData3(*corner)
        normal.addData3(0.0, -1.0, 0.0)
        col.addData4(color)
    tris.addVertices(0, 1, 2)
    tris.addVertices(0, 2, 3)
    return _geom_node(name, vdata, tris)


def _uv_writers(name: str) -> tuple:
    """Create a V3N3C4T2 vertex data block and its writers."""
    fmt = GeomVertexFormat.getV3n3c4t2()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    vdata.setNumRows(0)
    return (
        vdata,
        GeomVertexWriter(vdata, "vertex"),
        GeomVertexWriter(vdata, "normal"),
        GeomVertexWriter(vdata, "color"),
        GeomVertexWriter(vdata, "texcoord"),
    )


def _box_uv_key(
    name: str,
    sx: float,
    sy: float,
    sz: float,
    color: Vec4,
    u_tile: float = 1.0,
    v_tile: float = 1.0,
) -> tuple:
    del name
    return ("boxuv", float(sx), float(sy), float(sz), *_color_key(color), float(u_tile), float(v_tile))


@_mesh_cached(_box_uv_key)
def make_box_uv(
    name: str,
    sx: float,
    sy: float,
    sz: float,
    color: Vec4,
    u_tile: float = 1.0,
    v_tile: float = 1.0,
) -> NodePath:
    """Create a textured box with per-face UVs."""
    vdata, vertex, normal, col, uv = _uv_writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = (
        ((0, 0, 1), ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz))),
        ((0, 0, -1), ((-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz))),
        ((0, 1, 0), ((-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz))),
        ((0, -1, 0), ((hx, -hy, hz), (-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz))),
        ((1, 0, 0), ((hx, -hy, hz), (hx, hy, hz), (hx, hy, -hz), (hx, -hy, -hz))),
        ((-1, 0, 0), ((-hx, hy, hz), (-hx, -hy, hz), (-hx, -hy, -hz), (-hx, hy, -hz))),
    )
    face_uvs = ((0, 0), (u_tile, 0), (u_tile, v_tile), (0, v_tile))
    index = 0
    for nrm, corners in faces:
        for corner, tex in zip(corners, face_uvs):
            vertex.addData3(*corner)
            normal.addData3(*nrm)
            col.addData4(color)
            uv.addData2(*tex)
        tris.addVertices(index, index + 1, index + 2)
        tris.addVertices(index, index + 2, index + 3)
        index += 4
    return _geom_node(name, vdata, tris)


def _cylinder_uv_key(
    name: str,
    radius: float,
    height: float,
    color: Vec4,
    segments: int = 24,
    radius_top: Optional[float] = None,
) -> tuple:
    del name
    top = radius if radius_top is None else radius_top
    return ("cyluv", float(radius), float(height), *_color_key(color), int(segments), float(top))


@_mesh_cached(_cylinder_uv_key)
def make_cylinder_uv(
    name: str,
    radius: float,
    height: float,
    color: Vec4,
    segments: int = 24,
    radius_top: Optional[float] = None,
) -> NodePath:
    """Create a textured cylinder or truncated cone."""
    top_r = radius if radius_top is None else radius_top
    vdata, vertex, normal, col, uv = _uv_writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    hz = height * 0.5
    index = 0
    for i in range(segments):
        a0 = (2.0 * math.pi * i) / segments
        a1 = (2.0 * math.pi * (i + 1)) / segments
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        u0, u1 = i / segments, (i + 1) / segments
        pts = (
            ((radius * c0, radius * s0, -hz), Vec3(c0, s0, 0.12), (u0, 0.0)),
            ((radius * c1, radius * s1, -hz), Vec3(c1, s1, 0.12), (u1, 0.0)),
            ((top_r * c1, top_r * s1, hz), Vec3(c1, s1, 0.12), (u1, 1.0)),
            ((top_r * c0, top_r * s0, hz), Vec3(c0, s0, 0.12), (u0, 1.0)),
        )
        for point, nrm, tex in pts:
            nrm.normalize()
            vertex.addData3(*point)
            normal.addData3(nrm)
            col.addData4(color)
            uv.addData2(*tex)
        tris.addVertices(index, index + 1, index + 2)
        tris.addVertices(index, index + 2, index + 3)
        index += 4
    for z, nz, rad, reverse in ((hz, 1.0, top_r, False), (-hz, -1.0, radius, True)):
        center = index
        vertex.addData3(0.0, 0.0, z)
        normal.addData3(0.0, 0.0, nz)
        col.addData4(color)
        uv.addData2(0.5, 0.5)
        index += 1
        ring_start = index
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            vertex.addData3(rad * math.cos(ang), rad * math.sin(ang), z)
            normal.addData3(0.0, 0.0, nz)
            col.addData4(color)
            uv.addData2(0.5 + 0.5 * math.cos(ang), 0.5 + 0.5 * math.sin(ang))
            index += 1
        for i in range(segments):
            a = ring_start + i
            b = ring_start + ((i + 1) % segments)
            if reverse:
                tris.addVertices(center, b, a)
            else:
                tris.addVertices(center, a, b)
    return _geom_node(name, vdata, tris)


def _soft_disk_key(name: str, radius: float, color: Vec4, segments: int = 24) -> tuple:
    del name
    return ("softdisk", float(radius), *_color_key(color), int(segments))


@_mesh_cached(_soft_disk_key)
def make_soft_disk(name: str, radius: float, color: Vec4, segments: int = 24) -> NodePath:
    """Create a contact-shadow disk that fades toward the rim."""
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    vertex.addData3(0.0, 0.0, 0.0)
    normal.addData3(0.0, 0.0, 1.0)
    col.addData4(color)
    edge = Vec4(color.x, color.y, color.z, 0.0)
    for i in range(segments):
        ang = (2.0 * math.pi * i) / segments
        vertex.addData3(radius * math.cos(ang), radius * math.sin(ang), 0.0)
        normal.addData3(0.0, 0.0, 1.0)
        col.addData4(edge)
    for i in range(segments):
        a = 1 + i
        b = 1 + ((i + 1) % segments)
        tris.addVertices(0, a, b)
    return _geom_node(name, vdata, tris)


def apply_texture(node: NodePath, texture: Texture) -> None:
    """Bind a generated texture to a node."""
    node.setTexture(texture, 1)


def _disk_key(name: str, radius: float, color: Vec4, segments: int = 20) -> tuple:
    del name
    return ("disk", float(radius), *_color_key(color), int(segments))


@_mesh_cached(_disk_key)
def make_disk(name: str, radius: float, color: Vec4, segments: int = 20) -> NodePath:
    """Create a flat disk in the XY plane."""
    vdata, vertex, normal, col = _writers(name)
    tris = GeomTriangles(Geom.UHStatic)
    vertex.addData3(0.0, 0.0, 0.0)
    normal.addData3(0.0, 0.0, 1.0)
    col.addData4(color)
    for i in range(segments):
        ang = (2.0 * math.pi * i) / segments
        vertex.addData3(radius * math.cos(ang), radius * math.sin(ang), 0.0)
        normal.addData3(0.0, 0.0, 1.0)
        col.addData4(color)
    for i in range(segments):
        a = 1 + i
        b = 1 + ((i + 1) % segments)
        tris.addVertices(0, a, b)
    return _geom_node(name, vdata, tris)

