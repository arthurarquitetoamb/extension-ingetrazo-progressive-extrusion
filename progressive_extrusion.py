#!/usr/bin/env python
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Progressive Extrusion - IngeTrazo plugin.

Select one or more faces, or groups containing faces, then build a stepped
extrusion. Each row defines one loop: its incremental height, its taper
and its rotation. The taper is an edge offset by default: every boundary
edge moves parallel to itself by the same signed distance, negative
insetting and positive outsetting, so an L-shaped footprint tapers like
a roof instead of shrinking about a centroid. The offset entered for a
step is incremental, measured from the previous loop, so step offsets
accumulate on top of the initial offset, which controls the starting
reference loop: steps of -2 and -0.725 reach a cumulative offset of
-2.725, never back outward. A centroid scale taper, measured from the
original selection, remains available as an option. Each step is entered
either by its incremental height or by its wall angle, the slope of the
step walls to the footprint plane: at 45 degrees the height equals the
step offset magnitude, and a negative angle extrudes downward.
"""
from __future__ import annotations

import copy
import math
import traceback
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QSpinBox,
)

try:
    from core.group import Group, iter_placements
    from core.history import SnapshotImport
    from core.mesh import Edge, Face, Mesh
    CORE_OK = True
    CORE_ERROR: Optional[BaseException] = None
except ImportError as exc:  # Outside IngeTrazo.
    CORE_OK = False
    CORE_ERROR = exc


PLUGIN_NAME = "Progressive Extrusion"
EPSILON = 1e-9
POINT_DIGITS = 6


@dataclass
class _FaceData:
    outer: List[QVector3D]
    holes: List[List[QVector3D]]
    attrs: dict
    normal: QVector3D


@dataclass
class _BoundaryEdge:
    face_index: int
    start: QVector3D
    end: QVector3D


def _unit(vector: QVector3D) -> Optional[QVector3D]:
    length = float(vector.length())
    if length < EPSILON:
        return None
    return QVector3D(vector) / length


def _newell(points: Sequence[QVector3D]) -> QVector3D:
    x = y = z = 0.0
    for index, point in enumerate(points):
        following = points[(index + 1) % len(points)]
        x += (point.y() - following.y()) * (point.z() + following.z())
        y += (point.z() - following.z()) * (point.x() + following.x())
        z += (point.x() - following.x()) * (point.y() + following.y())
    return QVector3D(x, y, z)


def _point_key(point: QVector3D) -> Tuple[float, float, float]:
    return (round(float(point.x()), POINT_DIGITS),
            round(float(point.y()), POINT_DIGITS),
            round(float(point.z()), POINT_DIGITS))


def _edge_key(start: QVector3D, end: QVector3D):
    a, b = _point_key(start), _point_key(end)
    return (a, b) if a <= b else (b, a)


def _map_point(point, matrix) -> QVector3D:
    mapped = matrix.map(point) if matrix is not None else point
    return QVector3D(float(mapped.x()), float(mapped.y()), float(mapped.z()))


def _face_data(face, matrix=None) -> Optional[_FaceData]:
    if getattr(face, "interior", False):
        return None
    outer = [_map_point(point, matrix)
             for point in (getattr(face, "vertices", ()) or ())]
    if len(outer) < 3:
        return None
    normal = _unit(_newell(outer))
    if normal is None:
        return None
    holes = []
    for loop in getattr(face, "holes", ()) or ():
        points = [_map_point(point, matrix) for point in loop]
        if len(points) >= 3 and _unit(_newell(points)) is not None:
            holes.append(points)
    attrs = copy.deepcopy(dict(getattr(face, "attrs", {}) or {}))
    return _FaceData(outer, holes, attrs, normal)


def _face_key(face: _FaceData):
    return tuple(sorted(_point_key(point) for point in face.outer))


def _collect_selection(scene):
    faces: List[_FaceData] = []
    selected_edges = []
    seen_faces = set()

    def add_face(face, matrix=None):
        data = _face_data(face, matrix)
        if data is None:
            return
        key = _face_key(data)
        if key not in seen_faces:
            seen_faces.add(key)
            faces.append(data)

    for item in list(getattr(scene, "selection", None) or ()):
        if isinstance(item, Face):
            add_face(item)
        elif isinstance(item, Edge):
            selected_edges.append(item)
        elif isinstance(item, Group):
            for placement, matrix in iter_placements(item):
                mesh = getattr(placement, "mesh", None)
                for face in getattr(mesh, "faces", ()) or ():
                    add_face(face, matrix)
    return faces, selected_edges


def _direction(faces: Sequence[_FaceData], edges, mode: str):
    if mode == "line":
        if len(edges) != 1:
            raise ValueError(
                "Select exactly one loose edge to use as the extrusion line.")
        edge = edges[0]
        start = QVector3D(edge.v0.position)
        end = QVector3D(edge.v1.position)
        direction = _unit(end - start)
        if direction is None:
            raise ValueError("The selected line has zero length.")
        return direction
    if mode in ("x", "y", "z"):
        axis = {"x": (1.0, 0.0, 0.0),
                "y": (0.0, 1.0, 0.0),
                "z": (0.0, 0.0, 1.0)}[mode]
        return QVector3D(*axis)

    total = QVector3D()
    for face in faces:
        total += _newell(face.outer)
    normal = _unit(total)
    if normal is None:
        raise ValueError(
            "The selected faces do not have a single usable average normal. "
            "Choose X, Y, Z, or a selected line instead.")
    return normal


def _pivot(faces: Sequence[_FaceData]) -> QVector3D:
    unique = {}
    for face in faces:
        for point in face.outer:
            unique.setdefault(_point_key(point), point)
    if not unique:
        raise ValueError("The selection contains no usable face vertices.")
    points = list(unique.values())
    return QVector3D(
        sum(point.x() for point in points) / len(points),
        sum(point.y() for point in points) / len(points),
        sum(point.z() for point in points) / len(points),
    )


def _boundary_edges(faces: Sequence[_FaceData],
                    oriented_faces) -> List[_BoundaryEdge]:
    incidents: Dict[tuple, list] = {}
    for face_index, face in enumerate(faces):
        outer, holes = oriented_faces[face_index]
        face_loops = [outer] + holes
        for loop in face_loops:
            for index, start in enumerate(loop):
                end = loop[(index + 1) % len(loop)]
                incidents.setdefault(_edge_key(start, end), []).append(
                    (face_index, start, end))

    boundary = []
    for entries in incidents.values():
        if len(entries) == 1:
            boundary.append(_BoundaryEdge(*entries[0]))
            continue
        normals = [faces[entry[0]].normal for entry in entries]
        coplanar = all(
            abs(float(QVector3D.dotProduct(normals[0], normal))) > 0.99999
            for normal in normals[1:])
        if not coplanar:
            boundary.extend(_BoundaryEdge(*entry) for entry in entries)
    return boundary


def _rotate(vector: QVector3D, axis: QVector3D, degrees: float):
    radians = math.radians(degrees)
    cosine, sine = math.cos(radians), math.sin(radians)
    return (vector * cosine
            + QVector3D.crossProduct(axis, vector) * sine
            + axis * (QVector3D.dotProduct(axis, vector) * (1.0 - cosine)))


def _transform_point(point: QVector3D, centre: QVector3D,
                     direction: QVector3D, distance: float,
                     scale: float, rotation: float) -> QVector3D:
    relative = (point - centre) * scale
    relative = _rotate(relative, direction, rotation)
    return centre + relative + direction * distance


def _add_mesh_face(mesh, points, attrs=None, holes=None):
    face = mesh.add_face(points, holes or None)
    if attrs:
        face.attrs.update(copy.deepcopy(attrs))
    return face


def _add_wall(mesh, points, attrs):
    clean = []
    for point in points:
        if not clean or (point - clean[-1]).length() > EPSILON:
            clean.append(point)
    if len(clean) > 1 and (clean[0] - clean[-1]).length() <= EPSILON:
        clean.pop()
    # A quad whose opposite corners coincide is a triangle, never a
    # duplicate-vertex face.
    if len(clean) == 4:
        if (clean[0] - clean[2]).length() <= EPSILON:
            clean = clean[1:]
        elif (clean[1] - clean[3]).length() <= EPSILON:
            clean = [clean[0], clean[1], clean[3]]
    if len(clean) < 3:
        return
    if len(clean) == 3:
        if _unit(_newell(clean)) is not None:
            _add_mesh_face(mesh, clean, attrs)
        return

    normal = _unit(_newell(clean))
    if normal is None:
        return
    extent = max((clean[index] - clean[(index + 1) % len(clean)]).length()
                 for index in range(len(clean)))
    tolerance = max(1e-8, extent * 1e-6)
    planar = all(
        abs(float(QVector3D.dotProduct(point - clean[0], normal))) <= tolerance
        for point in clean[1:])
    if planar:
        _add_mesh_face(mesh, clean, attrs)
        return

    a, b, c, d = clean
    first = [a, b, c]
    second = [a, c, d]
    if _unit(_newell(first)) is not None:
        _add_mesh_face(mesh, first, attrs)
    if _unit(_newell(second)) is not None:
        _add_mesh_face(mesh, second, attrs)


# ---------------------------------------------------------------------------
# Edge-offset taper
#
# A scale about the centroid moves every edge by a different distance, so a
# footprint such as an L cannot taper like a roof.  The offset mode instead
# shifts every boundary edge line parallel to itself by the same signed
# distance (negative insets, positive outsets) and intersects neighbouring
# shifted lines at the corners, reflex corners included.  The shifted lines
# form an arrangement; the faces of that arrangement whose signed distance
# to the original region does not exceed the offset are the offset region.
# That single rule also merges outsets that meet, splits insets whose
# corridor closes, shrinks holes on outset and grows them on inset.  At a
# collapse the surviving island keeps its flat cap, a collapsed arm ends
# on its straight-skeleton ridge, and no wall is forced across an edge
# that no longer exists.
# ---------------------------------------------------------------------------

Point2 = Tuple[float, float]


def _sub2(a: Point2, b: Point2) -> Point2:
    return (a[0] - b[0], a[1] - b[1])


def _cross2(a: Point2, b: Point2) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _dot2(a: Point2, b: Point2) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _area2(points: Sequence[Point2]) -> float:
    total = 0.0
    for index, point in enumerate(points):
        following = points[(index + 1) % len(points)]
        total += point[0] * following[1] - following[0] * point[1]
    return total / 2.0


def _clean_loop2(points: Sequence[Point2]) -> List[Point2]:
    clean: List[Point2] = []
    for point in points:
        point = (float(point[0]), float(point[1]))
        if not clean or math.hypot(point[0] - clean[-1][0],
                                   point[1] - clean[-1][1]) > 1e-12:
            clean.append(point)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0],
                                     clean[0][1] - clean[-1][1]) <= 1e-12:
        clean.pop()
    return clean


def _point_on_segment2(point: Point2, a: Point2, b: Point2,
                       tolerance: float = 1e-9) -> bool:
    edge = _sub2(b, a)
    length = math.hypot(*edge)
    if length <= EPSILON:
        return math.hypot(point[0] - a[0], point[1] - a[1]) <= tolerance
    if abs(_cross2(edge, _sub2(point, a))) / length > tolerance:
        return False
    along = _dot2(_sub2(point, a), edge) / length
    return -tolerance <= along <= length + tolerance


def _point_in_polygon2(point: Point2, polygon: Sequence[Point2]) -> bool:
    inside = False
    for index, a in enumerate(polygon):
        b = polygon[(index + 1) % len(polygon)]
        if _point_on_segment2(point, a, b):
            return True
        if (a[1] > point[1]) != (b[1] > point[1]):
            crossing_x = a[0] + (point[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if point[0] < crossing_x:
                inside = not inside
    return inside


def _loop_depths(loops: Sequence[Sequence[Point2]]) -> List[int]:
    depths = []
    for index, loop in enumerate(loops):
        sample = loop[0]
        depth = 0
        for other_index, other in enumerate(loops):
            if other_index == index:
                continue
            # A vertex lying on the other loop says nothing; use the
            # midpoint of the first edge that is clear of it instead.
            probe = sample
            for edge_index, a in enumerate(loop):
                b = loop[(edge_index + 1) % len(loop)]
                midpoint = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
                if not any(_point_on_segment2(midpoint, other[j],
                                              other[(j + 1) % len(other)])
                           for j in range(len(other))):
                    probe = midpoint
                    break
            if _point_in_polygon2(probe, other):
                depth += 1
        depths.append(depth)
    return depths


def _region_contains(point: Point2, loops, depths) -> bool:
    inside_outer = False
    for loop, depth in zip(loops, depths):
        if _point_in_polygon2(point, loop):
            if depth % 2 == 1:
                return False
            inside_outer = True
    return inside_outer


def _distance_point_segment2(point: Point2, a: Point2, b: Point2) -> float:
    edge = _sub2(b, a)
    length_squared = _dot2(edge, edge)
    if length_squared <= EPSILON:
        return math.hypot(point[0] - a[0], point[1] - a[1])
    fraction = max(0.0, min(1.0, _dot2(_sub2(point, a), edge) / length_squared))
    closest = (a[0] + edge[0] * fraction, a[1] + edge[1] * fraction)
    return math.hypot(point[0] - closest[0], point[1] - closest[1])


def _signed_distance_region(point: Point2, loops, depths) -> float:
    distance = min(
        _distance_point_segment2(point, loop[index],
                                 loop[(index + 1) % len(loop)])
        for loop in loops for index in range(len(loop)))
    return -distance if _region_contains(point, loops, depths) else distance


def _prepare_loops(loops):
    prepared = []
    for loop in loops:
        clean = _clean_loop2(loop)
        if len(clean) >= 3 and abs(_area2(clean)) > EPSILON:
            prepared.append(clean)
    depths = _loop_depths(prepared)
    oriented = []
    for loop, depth in zip(prepared, depths):
        # Region on the left of every directed edge: outer loops counter
        # clockwise, hole loops clockwise.
        want_positive = depth % 2 == 0
        if (_area2(loop) > 0.0) != want_positive:
            loop = list(reversed(loop))
        oriented.append(loop)
    return oriented, depths


def _offset_raw_segments(loops, offset: float):
    """Shifted edge lines, one segment per original edge, mitred corners."""
    segments = []
    source_edges = []
    source = 0
    for loop in loops:
        lines = []
        for index, a in enumerate(loop):
            b = loop[(index + 1) % len(loop)]
            edge = _sub2(b, a)
            length = math.hypot(*edge)
            if length <= EPSILON:
                lines.append(None)
                continue
            # Region is on the left, so the outward normal is on the right.
            normal = (edge[1] / length, -edge[0] / length)
            shifted = (a[0] + normal[0] * offset,
                       a[1] + normal[1] * offset)
            lines.append((shifted, (edge[0] / length, edge[1] / length)))
            source_edges.append((a, b))
        for index, a in enumerate(loop):
            b = loop[(index + 1) % len(loop)]
            previous = lines[index - 1]
            current = lines[index]
            following = lines[(index + 1) % len(loop)]
            if current is None:
                continue
            start = _line_meet(previous, current, a, offset)
            end = _line_meet(current, following, b, offset)
            if math.hypot(end[0] - start[0], end[1] - start[1]) > 1e-12:
                segments.append((start, end, source))
            source += 1
    return segments, source_edges


def _line_meet(first, second, corner: Point2, offset: float) -> Point2:
    if first is None or second is None:
        line = second or first
        point, direction = line
        along = _dot2(_sub2(corner, point), direction)
        return (point[0] + direction[0] * along,
                point[1] + direction[1] * along)
    (p, r), (q, s) = first, second
    denominator = _cross2(r, s)
    if abs(denominator) < 1e-14:
        along = _dot2(_sub2(corner, p), r)
        return (p[0] + r[0] * along, p[1] + r[1] * along)
    fraction = _cross2(_sub2(q, p), s) / denominator
    return (p[0] + r[0] * fraction, p[1] + r[1] * fraction)


def _split_parameters(a: Point2, b: Point2, c: Point2, d: Point2):
    """Parameters where segment cd meets ab, on ab and on cd."""
    r = _sub2(b, a)
    s = _sub2(d, c)
    denominator = _cross2(r, s)
    on_ab: List[float] = []
    on_cd: List[float] = []
    if abs(denominator) > 1e-14:
        t = _cross2(_sub2(c, a), s) / denominator
        u = _cross2(_sub2(c, a), r) / denominator
        if -1e-10 <= t <= 1.0 + 1e-10 and -1e-10 <= u <= 1.0 + 1e-10:
            on_ab.append(max(0.0, min(1.0, t)))
            on_cd.append(max(0.0, min(1.0, u)))
        return on_ab, on_cd
    if abs(_cross2(r, _sub2(c, a))) > 1e-10 * max(1.0, math.hypot(*r)):
        return on_ab, on_cd
    length_squared = _dot2(r, r)
    if length_squared <= EPSILON:
        return on_ab, on_cd
    for point in (c, d):
        t = _dot2(_sub2(point, a), r) / length_squared
        if -1e-10 <= t <= 1.0 + 1e-10:
            on_ab.append(max(0.0, min(1.0, t)))
    other_squared = _dot2(s, s)
    if other_squared > EPSILON:
        for point in (a, b):
            u = _dot2(_sub2(point, c), s) / other_squared
            if -1e-10 <= u <= 1.0 + 1e-10:
                on_cd.append(max(0.0, min(1.0, u)))
    return on_ab, on_cd


def _arrangement(segments):
    """Split segments at every meeting; return nodes and atomic segments."""
    splits: List[List[float]] = [[0.0, 1.0] for _ in segments]
    for i in range(len(segments)):
        a, b, _source = segments[i]
        for j in range(i + 1, len(segments)):
            c, d, _other = segments[j]
            on_ab, on_cd = _split_parameters(a, b, c, d)
            splits[i].extend(on_ab)
            splits[j].extend(on_cd)

    nodes: List[Point2] = []

    def node_id(point: Point2) -> int:
        for index, existing in enumerate(nodes):
            if math.hypot(point[0] - existing[0],
                          point[1] - existing[1]) <= 1e-9:
                return index
        nodes.append(point)
        return len(nodes) - 1

    atomic = []
    seen = set()
    for (a, b, source), parameters in zip(segments, splits):
        ordered = sorted(parameters)
        unique = []
        for value in ordered:
            if not unique or value - unique[-1] > 1e-10:
                unique.append(value)
        for start_t, end_t in zip(unique, unique[1:]):
            start = (a[0] + (b[0] - a[0]) * start_t,
                     a[1] + (b[1] - a[1]) * start_t)
            end = (a[0] + (b[0] - a[0]) * end_t,
                   a[1] + (b[1] - a[1]) * end_t)
            if math.hypot(end[0] - start[0], end[1] - start[1]) <= 1e-12:
                continue
            u, v = node_id(start), node_id(end)
            if u == v or (min(u, v), max(u, v)) in seen:
                continue
            seen.add((min(u, v), max(u, v)))
            atomic.append((u, v, source))
    return nodes, atomic


def _face_samples(points: Sequence[Point2]) -> List[Point2]:
    """Ear centroids, used as deep interior samples for face selection."""
    samples = []
    count = len(points)
    for index in range(count):
        a = points[index - 1]
        b = points[index]
        c = points[(index + 1) % count]
        if _cross2(_sub2(b, a), _sub2(c, b)) > EPSILON:
            samples.append(((a[0] + b[0] + c[0]) / 3.0,
                            (a[1] + b[1] + c[1]) / 3.0))
    return samples


def _arrangement_faces(nodes, atomic):
    """All faces of the arrangement; positive area keeps the face on the left."""
    outgoing: Dict[int, list] = {}
    for u, v, source in atomic:
        outgoing.setdefault(u, []).append((v, source))
        outgoing.setdefault(v, []).append((u, source))
    for node, entries in outgoing.items():
        entries.sort(key=lambda entry: math.atan2(
            nodes[entry[0]][1] - nodes[node][1],
            nodes[entry[0]][0] - nodes[node][0]))

    def next_edge(u: int, v: int):
        entries = outgoing[v]
        twin = next(index for index, entry in enumerate(entries)
                    if entry[0] == u)
        return entries[twin - 1][0]

    faces = []
    face_of: Dict[Tuple[int, int], int] = {}
    visited = set()
    for u, v, _source in atomic:
        for start in ((u, v), (v, u)):
            if start in visited:
                continue
            walk = [start]
            visited.add(start)
            current = start
            for _guard in range(len(atomic) * 2 + 4):
                following = (current[1], next_edge(*current))
                if following == start:
                    break
                if following in visited:
                    walk = []
                    break
                visited.add(following)
                walk.append(following)
                current = following
            if not walk or walk[-1][1] != start[0]:
                continue
            points = [nodes[edge[0]] for edge in walk]
            face_index = len(faces)
            faces.append({"edges": walk, "points": points,
                          "area": _area2(points)})
            for edge in walk:
                face_of[edge] = face_index
    return faces, face_of


def _chain_boundary(boundary, nodes):
    """Chain directed boundary segments into loops, splitting at touches."""
    outgoing: Dict[int, list] = {}
    for index, (u, _v, _source) in enumerate(boundary):
        outgoing.setdefault(u, []).append(index)
    for node, indices in outgoing.items():
        indices.sort(key=lambda index: math.atan2(
            nodes[boundary[index][1]][1] - nodes[node][1],
            nodes[boundary[index][1]][0] - nodes[node][0]))

    visited = set()
    loops = []
    for first in range(len(boundary)):
        if first in visited:
            continue
        chain = [first]
        visited.add(first)
        current = first
        while boundary[current][1] != boundary[first][0]:
            node = boundary[current][1]
            candidates = [index for index in outgoing.get(node, [])
                          if index not in visited]
            if not candidates:
                chain = []
                break
            reverse_angle = math.atan2(
                nodes[boundary[current][0]][1] - nodes[node][1],
                nodes[boundary[current][0]][0] - nodes[node][0])
            ordered = sorted(
                candidates,
                key=lambda index: math.atan2(
                    nodes[boundary[index][1]][1] - nodes[node][1],
                    nodes[boundary[index][1]][0] - nodes[node][0]))
            chosen = ordered[-1]
            for index in ordered:
                angle = math.atan2(
                    nodes[boundary[index][1]][1] - nodes[node][1],
                    nodes[boundary[index][1]][0] - nodes[node][0])
                if angle < reverse_angle - 1e-12:
                    chosen = index
            chain.append(chosen)
            visited.add(chosen)
            current = chosen
        if not chain:
            continue
        segments = [(nodes[boundary[index][0]], nodes[boundary[index][1]],
                     boundary[index][2]) for index in chain]
        points = [segment[0] for segment in segments]
        loops.append({"points": points, "segments": segments,
                      "area": _area2(points)})
    return loops


def _ridge_sources(segment, source_edges, offset, tolerance):
    """Original edges whose shifted line carries this ridge segment."""
    a, b = segment
    direction = _sub2(b, a)
    length = math.hypot(*direction)
    if length <= EPSILON:
        return []
    direction = (direction[0] / length, direction[1] / length)
    midpoint = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    sources = []
    for source, (start, end) in enumerate(source_edges):
        edge = _sub2(end, start)
        edge_length = math.hypot(*edge)
        if edge_length <= EPSILON:
            continue
        edge_direction = (edge[0] / edge_length, edge[1] / edge_length)
        if abs(_cross2(direction, edge_direction)) > 1e-9:
            continue
        # Region is on the left of a prepared edge; outward is on the right.
        outward = (edge_direction[1], -edge_direction[0])
        if abs(_dot2(_sub2(midpoint, start), outward) - offset) > tolerance:
            continue
        # A reflex corner lets the skeleton face reach past the end of
        # its edge, by at most the offset distance.
        reach = abs(offset) + tolerance
        along = _dot2(_sub2(midpoint, start), edge_direction)
        if -reach <= along <= edge_length + reach:
            sources.append(source)
    return sources


def _ridge_loops(nodes, atomic, boundary, prepared, depths, source_edges,
                 offset, extent):
    """Straight-skeleton ridge segments at this offset.

    These are arrangement segments that are not the boundary of a
    surviving island, yet lie exactly one offset from the original
    region: the spur of a collapsed arm, the ridge where a corridor
    closes, or the whole ridge when nothing survives as an island.
    """
    tolerance = 1e-9 * extent
    boundary_keys = {(min(u, v), max(u, v)) for u, v, _source in boundary}
    pieces = []
    for u, v, _source in atomic:
        if (min(u, v), max(u, v)) in boundary_keys:
            continue
        a, b = nodes[u], nodes[v]
        if math.hypot(b[0] - a[0], b[1] - a[1]) <= tolerance:
            continue
        midpoint = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        if abs(_signed_distance_region(midpoint, prepared, depths)
               - offset) <= tolerance:
            pieces.append((a, b))
    if not pieces:
        return []

    def key(point):
        return (round(point[0], 9), round(point[1], 9))

    adjacency: Dict[tuple, list] = {}
    points_by_key = {}
    for index, (a, b) in enumerate(pieces):
        for point in (a, b):
            points_by_key[key(point)] = point
            adjacency.setdefault(key(point), []).append(index)
    used = set()
    loops = []

    def walk(start_index, start_key):
        chain = []
        current = start_index
        at = start_key
        while current not in used:
            used.add(current)
            a, b = pieces[current]
            if key(a) == at:
                chain.append((a, b))
                at = key(b)
            else:
                chain.append((b, a))
                at = key(a)
            following = [index for index in adjacency.get(at, [])
                         if index not in used]
            if len(adjacency.get(at, [])) != 2 or not following:
                break
            current = following[0]
        return chain

    starts = []
    for index, (a, b) in enumerate(pieces):
        for point in (a, b):
            if len(adjacency[key(point)]) != 2:
                starts.append((index, key(point)))
    for index, start_key in starts:
        if index in used:
            continue
        chain = walk(index, start_key)
        if chain:
            loops.append(chain)
    for index in range(len(pieces)):
        if index not in used:
            chain = walk(index, key(pieces[index][0]))
            if chain:
                loops.append(chain)

    result = []
    for chain in loops:
        points = [chain[0][0]] + [segment[1] for segment in chain]
        segments = []
        for a, b in chain:
            sources = _ridge_sources((a, b), source_edges, offset,
                                     max(tolerance, 1e-6 * extent))
            if sources:
                segments.extend((a, b, source) for source in sources)
            else:
                segments.append((a, b, -1))
        result.append({"points": points, "segments": segments,
                       "area": 0.0, "ridge": True})
    return result


def _collapse_points(nodes, raw, prepared, depths, offset, extent):
    tolerance = 1e-9 * extent
    candidates = list(nodes)
    for a, b, _source in raw:
        candidates.extend([a, b])
    # When every segment shrinks to the collapse point, no raw segment
    # survives to carry it; the shifted edge lines still meet there.
    lines = []
    for loop in prepared:
        for index, a in enumerate(loop):
            b = loop[(index + 1) % len(loop)]
            edge = _sub2(b, a)
            length = math.hypot(*edge)
            if length <= EPSILON:
                continue
            direction = (edge[0] / length, edge[1] / length)
            outward = (direction[1], -direction[0])
            lines.append(((a[0] + outward[0] * offset,
                           a[1] + outward[1] * offset), direction))
    for index, (point, direction) in enumerate(lines):
        for other_point, other_direction in lines[index + 1:]:
            denominator = _cross2(direction, other_direction)
            if abs(denominator) < 1e-14:
                continue
            fraction = _cross2(_sub2(other_point, point),
                               other_direction) / denominator
            candidates.append((point[0] + direction[0] * fraction,
                               point[1] + direction[1] * fraction))
    points = []
    for point in candidates:
        if abs(_signed_distance_region(point, prepared, depths)
               - offset) > tolerance:
            continue
        if not any(math.hypot(point[0] - other[0],
                              point[1] - other[1]) <= tolerance
                   for other in points):
            points.append(point)
    return [{"points": [point], "segments": [], "area": 0.0,
             "ridge": True} for point in points]



def _offset_region(loops, offset: float, _clamp: bool = True,
                   _validate: bool = True):
    """Offset loops of one planar region.

    Returns loops with points, boundary segments carrying the index of the
    original edge each came from, and signed area.  A collapsed region is a
    two-point loop (ridge) or a one-point loop, with no segments.
    """
    prepared, depths = _prepare_loops(loops)
    if not prepared:
        return [], []
    raw, source_edges = _offset_raw_segments(prepared, offset)
    nodes, atomic = _arrangement(raw)
    faces, face_of = _arrangement_faces(nodes, atomic)
    extent = max(1.0, max(max(abs(p[0]), abs(p[1])) for p in nodes)) if nodes else 1.0
    tolerance = 1e-7 * extent
    selected = set()
    for index, face in enumerate(faces):
        if face["area"] <= EPSILON:
            continue
        # Vote by boundary length: a face that is only valid in a sliver
        # at one end, like the closed corridor between two split parts,
        # must not be selected whole, while a frame-shaped face whose
        # centre falls in its hole still votes valid on every edge.
        valid_length = 0.0
        total_length = 0.0
        points = face["points"]
        for edge_index, a in enumerate(points):
            b = points[(edge_index + 1) % len(points)]
            edge = _sub2(b, a)
            length = math.hypot(*edge)
            if length <= EPSILON:
                continue
            total_length += length
            step = min(1e-7 * extent, length * 0.001)
            sample = ((a[0] + b[0]) / 2.0 - edge[1] / length * step,
                      (a[1] + b[1]) / 2.0 + edge[0] / length * step)
            if _signed_distance_region(
                    sample, prepared, depths) <= offset + tolerance:
                valid_length += length
        deep_valid = any(
            _point_in_polygon2(sample, points) and
            _signed_distance_region(sample, prepared, depths)
            <= offset + tolerance
            for sample in _face_samples(points))
        has_hole_walk = any(
            other["area"] < -EPSILON and
            _point_in_polygon2(other["points"][0], points) and not any(
                _point_on_segment2(
                    other["points"][0], points[k],
                    points[(k + 1) % len(points)])
                for k in range(len(points)))
            for other in faces)
        if (total_length > 0.0 and valid_length > total_length / 2.0
                and (deep_valid or has_hole_walk)):
            selected.add(index)

    boundary = []
    result = []
    if selected:
        source_of = {}
        for u, v, source in atomic:
            source_of[(u, v)] = source
            source_of[(v, u)] = source
        for index in selected:
            for edge in faces[index]["edges"]:
                twin_face = face_of.get((edge[1], edge[0]))
                if twin_face not in selected:
                    boundary.append((edge[0], edge[1], source_of[edge]))
        # A hole in the offset region is a clockwise walk whose left side
        # is the region; the unbounded outside walk fails the same test
        # because its left side lies just beyond the offset distance.
        for face in faces:
            if face["area"] >= -EPSILON:
                continue
            longest = max(face["edges"], key=lambda edge: math.hypot(
                nodes[edge[1]][0] - nodes[edge[0]][0],
                nodes[edge[1]][1] - nodes[edge[0]][1]))
            a, b = nodes[longest[0]], nodes[longest[1]]
            edge = _sub2(b, a)
            length = math.hypot(*edge)
            if length <= EPSILON:
                continue
            step = min(1e-7 * extent, length * 0.01)
            sample = ((a[0] + b[0]) / 2.0 - edge[1] / length * step,
                      (a[1] + b[1]) / 2.0 + edge[0] / length * step)
            midpoint = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            inside_selected = any(
                _point_in_polygon2(midpoint, faces[index]["points"])
                and not any(
                    _point_on_segment2(
                        midpoint, faces[index]["points"][k],
                        faces[index]["points"][
                            (k + 1) % len(faces[index]["points"])])
                    for k in range(len(faces[index]["points"])))
                for index in selected)
            if (inside_selected and _signed_distance_region(
                    sample, prepared, depths) <= offset - step / 2.0):
                for edge in face["edges"]:
                    boundary.append((edge[0], edge[1], source_of[edge]))
        result = [loop for loop in _chain_boundary(boundary, nodes)
                  if abs(loop["area"]) > EPSILON]

    ridge = _ridge_loops(nodes, atomic, boundary, prepared, depths,
                         source_edges, offset, extent)
    points = []
    if not result and not ridge:
        points = _collapse_points(nodes, raw, prepared, depths, offset,
                                  extent)
    if not result and (ridge or points) and _validate and offset != 0.0:
        # Signed distance alone also matches medial points past the
        # straight-offset collapse, where a disk still fits in a corner
        # but every arm has closed.  A real ridge is the limit of the
        # island just before collapse, so check against that island.
        delta = 1e-4 * extent
        probe, _edges = _offset_region(
            prepared, offset - math.copysign(delta, offset), False, False)
        islands = [loop for loop in probe if loop["area"] > EPSILON]
        def near_island(point):
            return any(
                _point_in_polygon2(point, island["points"]) or min(
                    _distance_point_segment2(
                        point, island["points"][index],
                        island["points"][(index + 1) % len(island["points"])])
                    for index in range(len(island["points"]))) <= 3.0 * delta
                for island in islands)
        ridge = [loop for loop in ridge if any(
            near_island(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
            for a, b, _source in loop["segments"])]
        points = [loop for loop in points
                  if near_island(loop["points"][0])]
    if ridge and sum(loop["area"] for loop in result
                     if loop["area"] > 0.0) <= 1e-6 * extent * extent:
        # Just past collapse the arrangement still selects a hairline
        # ring around the ridge; the ridge alone is the clean result.
        result = []
    if result or ridge:
        return result + ridge, source_edges
    if points:
        return points, source_edges
    if offset < 0.0 and _clamp:
        # Past the collapse point: clamp to the ridge or point where the
        # region disappears, never invert it and never replace the ridge
        # polyline by a diagonal between its farthest points.
        low, high = 0.0, -offset
        for _round in range(48):
            middle = (low + high) / 2.0
            probe, _edges = _offset_region(prepared, -middle, False, False)
            if any(loop["area"] > EPSILON for loop in probe):
                low = middle
            else:
                high = middle
        if low <= 1e-9:
            points = [point for loop in prepared for point in loop]
            centre = (sum(p[0] for p in points) / len(points),
                      sum(p[1] for p in points) / len(points))
            return [{"points": [centre], "segments": [], "area": 0.0,
                     "ridge": True}], source_edges
        # Evaluate at the collapse offset itself, so the ridge keeps its
        # full length instead of shrinking to a point just past it.  The
        # exact collapse offset is one of the topology-change candidates.
        collapse = high
        for candidate in _offset_event_candidates(prepared):
            if candidate < 0.0 and abs(-candidate - high) <= 1e-3 * extent:
                collapse = -candidate
                break
        near, _edges = _offset_region(prepared, -collapse, False)
        for loop in near:
            loop["offset"] = -collapse
        return near, source_edges
    return [], source_edges


def _offset_event_candidates(loops):
    """Offsets where the offset topology can change.

    A corner travels along its bisector as the offset changes.  Topology
    changes when a travelling corner meets another shifted edge line, or
    when an edge segment shrinks to nothing.
    """
    prepared, _depths = _prepare_loops(loops)
    edges = []
    for loop in prepared:
        for index, a in enumerate(loop):
            b = loop[(index + 1) % len(loop)]
            edge = _sub2(b, a)
            length = math.hypot(*edge)
            if length <= EPSILON:
                edges.append(None)
                continue
            direction = (edge[0] / length, edge[1] / length)
            outward = (direction[1], -direction[0])
            edges.append((a, b, outward, _dot2(outward, a)))
    trajectories = []
    source = 0
    for loop in prepared:
        loop_trajectories = []
        for index, vertex in enumerate(loop):
            previous = edges[source + index - 1]
            current = edges[source + index]
            if previous is None or current is None:
                loop_trajectories.append(None)
                continue
            (na, nb), (nc, nd) = previous[2], current[2]
            determinant = na * nd - nb * nc
            if abs(determinant) < 1e-14:
                loop_trajectories.append(None)
                continue
            velocity = ((nd - nb) / determinant,
                        (na - nc) / determinant)
            loop_trajectories.append((vertex, velocity))
        trajectories.append(loop_trajectories)
        source += len(loop)

    candidates = set()
    flat = [item for loop in trajectories for item in loop if item]
    for point, velocity in flat:
        for edge in edges:
            if edge is None:
                continue
            _a, _b, outward, constant = edge
            coefficient = _dot2(outward, velocity) - 1.0
            if abs(coefficient) < 1e-14:
                continue
            value = -( _dot2(outward, point) - constant) / coefficient
            if math.isfinite(value):
                candidates.add(value)
    source = 0
    for loop, loop_trajectories in zip(prepared, trajectories):
        for index in range(len(loop)):
            first = loop_trajectories[index]
            second = loop_trajectories[(index + 1) % len(loop)]
            if first is None or second is None:
                continue
            difference = _sub2(first[0], second[0])
            velocity = _sub2(first[1], second[1])
            axis = 0 if abs(velocity[0]) >= abs(velocity[1]) else 1
            if abs(velocity[axis]) < 1e-14:
                continue
            value = -difference[axis] / velocity[axis]
            if math.isfinite(value):
                candidates.add(value)
        source += len(loop)
    return sorted(candidates)


def _offset_signature(loops):
    return tuple(sorted(
        (loop["area"] > EPSILON, bool(loop.get("ridge")),
         tuple(sorted(segment[2] for segment in loop["segments"])),
         len(loop["points"]) if loop.get("ridge") else 0)
        for loop in loops))


def _offset_event_offsets(region, start, end):
    """Topology-change offsets strictly between start and end."""
    if abs(end - start) <= EPSILON:
        return []
    low, high = min(start, end), max(start, end)
    events = []
    for candidate in _offset_event_candidates(region.loops):
        if not low + 1e-10 < candidate < high - 1e-10:
            continue
        if any(abs(candidate - event) <= 1e-9 for event in events):
            continue
        epsilon = min(1e-4, (candidate - low) / 3.0,
                      (high - candidate) / 3.0)
        if epsilon <= 1e-12:
            continue
        before, _edges = _offset_region(region.loops,
                                        candidate - epsilon, False)
        after, _edges = _offset_region(region.loops,
                                       candidate + epsilon, False)
        if _offset_signature(before) != _offset_signature(after):
            events.append(candidate)
    events.sort(reverse=end < start)
    return events



@dataclass
class _OffsetRegion:
    origin: QVector3D
    axis_u: QVector3D
    axis_v: QVector3D
    loops: List[List[Point2]]
    attrs: dict


def _plane_basis(normal: QVector3D):
    helper = QVector3D(0.0, 0.0, 1.0)
    if abs(float(QVector3D.dotProduct(normal, helper))) > 0.9:
        helper = QVector3D(1.0, 0.0, 0.0)
    axis_u = _unit(QVector3D.crossProduct(helper, normal))
    axis_v = QVector3D.crossProduct(normal, axis_u)
    return axis_u, axis_v


def _region_from_loops3(loops3, normal, attrs) -> _OffsetRegion:
    origin = loops3[0][0]
    axis_u, axis_v = _plane_basis(normal)
    loops2 = []
    for loop in loops3:
        loops2.append([
            (float(QVector3D.dotProduct(point - origin, axis_u)),
             float(QVector3D.dotProduct(point - origin, axis_v)))
            for point in loop])
    return _OffsetRegion(origin, axis_u, axis_v, loops2, attrs)


def _offset_regions(faces, oriented_faces, travel) -> List[_OffsetRegion]:
    boundary = _boundary_edges(faces, oriented_faces)
    groups: Dict[tuple, list] = {}
    for edge in boundary:
        normal = faces[edge.face_index].normal
        if float(QVector3D.dotProduct(normal, travel)) < 0.0:
            normal = -normal
        key = (round(float(normal.x()), 6), round(float(normal.y()), 6),
               round(float(normal.z()), 6),
               round(float(QVector3D.dotProduct(normal, edge.start)), 6))
        groups.setdefault(key, []).append((edge, normal))

    regions = []
    for entries in groups.values():
        normal = entries[0][1]
        axis_u, axis_v = _plane_basis(normal)
        outgoing: Dict[tuple, list] = {}
        for edge, _normal in entries:
            outgoing.setdefault(_point_key(edge.start), []).append(edge)
        used = set()
        loops3 = []
        closed = True
        for edge, _normal in entries:
            if id(edge) in used:
                continue
            chain = [edge]
            used.add(id(edge))
            current = edge
            while _point_key(current.end) != _point_key(chain[0].start):
                candidates = [candidate for candidate in
                              outgoing.get(_point_key(current.end), [])
                              if id(candidate) not in used]
                if not candidates:
                    closed = False
                    break
                reverse = current.start - current.end
                reverse_angle = math.atan2(
                    float(QVector3D.dotProduct(reverse, axis_v)),
                    float(QVector3D.dotProduct(reverse, axis_u)))
                def angle_of(candidate):
                    direction = candidate.end - candidate.start
                    return math.atan2(
                        float(QVector3D.dotProduct(direction, axis_v)),
                        float(QVector3D.dotProduct(direction, axis_u)))
                ordered = sorted(candidates, key=angle_of)
                chosen = ordered[-1]
                for candidate in ordered:
                    if angle_of(candidate) < reverse_angle - 1e-12:
                        chosen = candidate
                chain.append(chosen)
                used.add(id(chosen))
                current = chosen
            if not closed:
                break
            loops3.append([item.start for item in chain])
        if not closed or not loops3:
            # Boundary does not chain inside one plane; offset each face
            # on its own plane instead of guessing a shared footprint.
            regions = []
            for face, (outer, holes) in zip(faces, oriented_faces):
                normal = face.normal
                if float(QVector3D.dotProduct(normal, travel)) < 0.0:
                    normal = -normal
                regions.append(_region_from_loops3(
                    [outer] + holes, normal, face.attrs))
            return regions
        attrs = faces[entries[0][0].face_index].attrs
        regions.append(_region_from_loops3(loops3, normal, attrs))
    return regions


def _region_point(region: _OffsetRegion, point: Point2) -> QVector3D:
    return (region.origin + region.axis_u * point[0]
            + region.axis_v * point[1])


def _region_level(region: _OffsetRegion, offset: float):
    loops, source_edges = _offset_region(region.loops, offset)
    level_loops = []
    for loop in loops:
        level_loops.append({
            "points2": loop["points"],
            "points3": [_region_point(region, point)
                        for point in loop["points"]],
            "segments": [(a, b, source) for a, b, source in loop["segments"]],
            "area": loop["area"],
            "ridge": bool(loop.get("ridge")),
        })
    effective = offset
    for loop in loops:
        if "offset" in loop:
            effective = loop["offset"]
    return {"loops": level_loops, "source_edges": source_edges,
            "effective_offset": effective}


def _segment_at(segment, parameter: float, origin: Point2,
                direction: Point2) -> Point2:
    a, b, _source = segment
    start = _dot2(_sub2(a, origin), direction)
    end = _dot2(_sub2(b, origin), direction)
    if abs(end - start) <= EPSILON:
        return a
    fraction = (parameter - start) / (end - start)
    return (a[0] + (b[0] - a[0]) * fraction,
            a[1] + (b[1] - a[1]) * fraction)


def _clip_segment_to_level(segment, level):
    """Parts of a segment lying in the closure of a level.

    The closure is the surviving islands plus their ridge spurs.  A
    collapsed edge terminates where its own trajectory meets that
    closure, as a segment or a point, never at an arbitrary nearest
    point of some other edge.
    """
    a, b = segment
    direction = _sub2(b, a)
    length = math.hypot(*direction)
    if length <= EPSILON:
        return [(a, a)]
    parameters = [0.0, 1.0]
    for loop in level["loops"]:
        points = loop["points2"]
        for point in points:
            if _point_on_segment2(point, a, b, 1e-9):
                parameters.append(
                    _dot2(_sub2(point, a), direction) / (length * length))
        edges = []
        if len(points) >= 3 and not loop.get("ridge"):
            edges = [(points[index], points[(index + 1) % len(points)])
                     for index in range(len(points))]
        elif len(points) >= 2:
            edges = [(points[index], points[index + 1])
                     for index in range(len(points) - 1)]
        for c, d in edges:
            on_ab, _on_cd = _split_parameters(a, b, c, d)
            parameters.extend(on_ab)
    ordered = []
    for value in sorted(parameters):
        if not ordered or value - ordered[-1] > 1e-10:
            ordered.append(value)

    def point_at(value):
        return (a[0] + direction[0] * value, a[1] + direction[1] * value)

    def in_closure(point, allow_point=True):
        for loop in level["loops"]:
            points = loop["points2"]
            if len(points) == 1:
                if allow_point and math.hypot(point[0] - points[0][0],
                              point[1] - points[0][1]) <= 1e-9:
                    return True
            elif loop.get("ridge"):
                if any(_point_on_segment2(point, points[index],
                                          points[index + 1], 1e-9)
                       for index in range(len(points) - 1)):
                    return True
            elif _point_in_polygon2(point, points):
                return True
        return False

    pieces = []
    covered = [False] * (len(ordered) - 1)
    for index, (start_t, end_t) in enumerate(zip(ordered, ordered[1:])):
        if end_t - start_t <= 1e-12:
            continue
        if in_closure(point_at((start_t + end_t) / 2.0), False):
            covered[index] = True
            pieces.append((point_at(start_t), point_at(end_t)))
    for index, value in enumerate(ordered):
        point = point_at(value)
        touches = ((index > 0 and covered[index - 1])
                   or (index < len(covered) and covered[index]))
        if not touches and in_closure(point):
            pieces.append((point, point))
    return pieces


def _offset_walls(region, lower, upper, lower_offset=0.0, upper_offset=0.0):
    """Walls between two offset levels, as 2D point lists with level flags.

    Only edges that survive, or terminate on the ridge of their own
    collapse, get a wall.  A ridge with nothing beyond it gets none, so
    a collapsed arm is never forced into arbitrary connections and the
    surviving island keeps its flat cap.
    """
    def by_source(level):
        grouped: Dict[int, list] = {}
        for loop in level["loops"]:
            for segment in loop["segments"]:
                grouped.setdefault(segment[2], []).append(
                    (segment, bool(loop.get("ridge"))))
        return grouped

    lower_by = by_source(lower)
    upper_by = by_source(upper)
    source_edges = lower["source_edges"] or upper["source_edges"]
    walls = []
    seen = set()

    def add(points):
        clean = []
        for point, on_upper in points:
            if (not clean or on_upper != clean[-1][1]
                    or math.hypot(point[0] - clean[-1][0][0],
                                  point[1] - clean[-1][0][1]) > 1e-12):
                clean.append((point, on_upper))
        if len(clean) > 1 and clean[0][1] == clean[-1][1] and math.hypot(
                clean[0][0][0] - clean[-1][0][0],
                clean[0][0][1] - clean[-1][0][1]) <= 1e-12:
            clean.pop()
        if len(clean) == 4:
            same = lambda i, j: (clean[i][1] == clean[j][1] and math.hypot(
                clean[i][0][0] - clean[j][0][0],
                clean[i][0][1] - clean[j][0][1]) <= 1e-12)
            if same(0, 2):
                clean = clean[1:]
            elif same(1, 3):
                clean = [clean[0], clean[1], clean[3]]
        # Remove collinear points along one level, so a wall that meets
        # an island and its ridge spur is one face, not a tiled strip.
        changed = True
        while changed and len(clean) > 3:
            changed = False
            for index in range(len(clean)):
                previous = clean[index - 1]
                current = clean[index]
                following = clean[(index + 1) % len(clean)]
                if not (previous[1] == current[1] == following[1]):
                    continue
                first = _sub2(current[0], previous[0])
                second = _sub2(following[0], current[0])
                if (abs(_cross2(first, second)) <= 1e-12
                        and _dot2(first, second) > 0.0):
                    del clean[index]
                    changed = True
                    break
        if len(clean) < 3:
            return
        # Zero-area walls are collapsed faces; drop them.
        area = 0.0
        for index, (point, _flag) in enumerate(clean):
            following = clean[(index + 1) % len(clean)][0]
            area += point[0] * following[1] - following[0] * point[1]
        # The 2D projection of a vertical wall has no area, so only a
        # wall lying in one level can be judged this way.
        if len({flag for _point, flag in clean}) == 1 and abs(area) <= 1e-14:
            return
        key = tuple((round(p[0], 9), round(p[1], 9), flag)
                    for p, flag in clean)
        reverse = tuple(reversed(key))
        if key not in seen and reverse not in seen:
            seen.add(key)
            walls.append(clean)

    def shifted(segment, source, delta):
        start, end = source_edges[source]
        edge = _sub2(end, start)
        length = math.hypot(*edge)
        outward = (edge[1] / length, -edge[0] / length)
        return tuple((point[0] + outward[0] * delta,
                      point[1] + outward[1] * delta)
                     for point in segment[:2])

    def terminate(present, source, present_is_lower):
        """Wall from a present segment to its own trajectory closure."""
        other = upper if present_is_lower else lower
        delta = (upper_offset - lower_offset if present_is_lower
                 else lower_offset - upper_offset)
        target = shifted(present, source, delta)
        for c, d in _clip_segment_to_level(target, other):
            a, b = present[0], present[1]
            if present_is_lower:
                if c == d:
                    add([(a, False), (b, False), (c, True)])
                else:
                    add([(a, False), (b, False), (d, True), (c, True)])
            else:
                if c == d:
                    add([(b, True), (a, True), (c, False)])
                else:
                    add([(b, True), (a, True), (c, False), (d, False)])

    for source in sorted(set(lower_by) | set(upper_by)):
        if source < 0 or source >= len(source_edges):
            continue
        lower_entries = lower_by.get(source, [])
        upper_entries = upper_by.get(source, [])
        lower_segments = [segment for segment, _ridge in lower_entries]
        upper_segments = [segment for segment, _ridge in upper_entries]
        lower_ridge = bool(lower_entries) and all(
            ridge for _segment, ridge in lower_entries)
        upper_ridge = bool(upper_entries) and all(
            ridge for _segment, ridge in upper_entries)
        # A ridge spur in the lower level has already terminated when
        # the same edge also bounds the surviving island there; only the
        # island segment continues.  A spur appearing in the upper level
        # is the termination of the collapsed part and does take a wall.
        if (any(not ridge for _segment, ridge in lower_entries)
                and any(not ridge for _segment, ridge in upper_entries)):
            lower_segments = [segment for segment, ridge in lower_entries
                              if not ridge]
            lower_ridge = False
        if lower_ridge and upper_ridge:
            continue
        if not lower_segments or not upper_segments:
            # A ridge that disappears has already terminated; a boundary
            # edge that disappears terminates on its own trajectory.
            if lower_segments and not lower_ridge:
                for segment in lower_segments:
                    terminate(segment, source, True)
            if upper_segments and not upper_ridge:
                for segment in upper_segments:
                    terminate(segment, source, False)
            continue
        if len(lower_segments) == 1 and len(upper_segments) == 1:
            a, b, _s = lower_segments[0]
            c, d, _s = upper_segments[0]
            # A ridge segment may run opposite to its source edge; orient
            # it by correspondence or the quad folds into a bowtie.
            if _dot2(_sub2(b, a), _sub2(d, c)) < 0.0:
                c, d = d, c
            add([(a, False), (b, False), (d, True), (c, True)])
            continue
        # One segment facing a continuous chain (island edge plus ridge
        # spur) is one wall face, not a tiled strip.
        origin0, edge_end0 = source_edges[source]
        direction0 = _sub2(edge_end0, origin0)
        length0 = math.hypot(*direction0)
        direction0 = (direction0[0] / length0, direction0[1] / length0)
        def chain_points(segments):
            intervals = []
            points = []
            for segment in segments:
                values = sorted(_dot2(_sub2(point, origin0), direction0)
                                for point in segment[:2])
                intervals.append(values)
                points.extend(segment[:2])
            intervals.sort()
            covered_until = intervals[0][1]
            for start_value, end_value in intervals[1:]:
                if start_value > covered_until + 1e-9:
                    return None
                covered_until = max(covered_until, end_value)
            unique = []
            for point in sorted(points, key=lambda point: _dot2(
                    _sub2(point, origin0), direction0)):
                if not unique or math.hypot(
                        point[0] - unique[-1][0],
                        point[1] - unique[-1][1]) > 1e-12:
                    unique.append(point)
            return unique
        if len(lower_segments) == 1 and len(upper_segments) > 1:
            chain = chain_points(upper_segments)
            if chain is not None:
                a, b, _s = lower_segments[0]
                # Chain is in span order; the wall runs back along it.
                if _dot2(_sub2(b, a), direction0) < 0.0:
                    chain = list(reversed(chain))
                add([(a, False), (b, False)]
                    + [(point, True) for point in reversed(chain)])
                continue
        if len(upper_segments) == 1 and len(lower_segments) > 1:
            chain = chain_points(lower_segments)
            if chain is not None:
                c, d, _s = upper_segments[0]
                if _dot2(_sub2(d, c), direction0) < 0.0:
                    c, d = d, c
                add([(point, False) for point in chain]
                    + [(d, True), (c, True)])
                continue
        # Split or merged: match the parts that still face each other by
        # their span along the original edge.  Uncovered parts terminate
        # on their own trajectory, not on a nearest point.
        origin, edge_end = source_edges[source]
        direction = _sub2(edge_end, origin)
        length = math.hypot(*direction)
        direction = (direction[0] / length, direction[1] / length)

        def span(segment):
            values = [_dot2(_sub2(segment[0], origin), direction),
                      _dot2(_sub2(segment[1], origin), direction)]
            return min(values), max(values)

        covered_lower = []
        covered_upper = []
        for lower_segment in lower_segments:
            lower_span = span(lower_segment)
            for upper_segment in upper_segments:
                upper_span = span(upper_segment)
                start = max(lower_span[0], upper_span[0])
                end = min(lower_span[1], upper_span[1])
                if end - start <= 1e-12:
                    continue
                covered_lower.append((start, end))
                covered_upper.append((start, end))
                add([(_segment_at(lower_segment, start, origin, direction), False),
                     (_segment_at(lower_segment, end, origin, direction), False),
                     (_segment_at(upper_segment, end, origin, direction), True),
                     (_segment_at(upper_segment, start, origin, direction), True)])

        def uncovered(segments, covered):
            pieces = []
            for segment in segments:
                start, end = span(segment)
                cuts = sorted([start, end] + [
                    value for interval in covered for value in interval
                    if start < value < end])
                for piece_start, piece_end in zip(cuts, cuts[1:]):
                    if piece_end - piece_start <= 1e-12:
                        continue
                    middle = (piece_start + piece_end) / 2.0
                    if any(low - 1e-12 <= middle <= high + 1e-12
                           for low, high in covered):
                        continue
                    pieces.append((
                        _segment_at(segment, piece_start, origin, direction),
                        _segment_at(segment, piece_end, origin, direction),
                        source))
            return pieces

        if not lower_ridge:
            for piece in uncovered(lower_segments, covered_lower):
                terminate(piece, source, True)
        if not upper_ridge:
            for piece in uncovered(upper_segments, covered_upper):
                terminate(piece, source, False)
    return walls


def _add_offset_cap(mesh, region, level, transform, reverse: bool):
    outers = [loop for loop in level["loops"] if loop["area"] > EPSILON]
    holes = [loop for loop in level["loops"] if loop["area"] < -EPSILON]
    for outer in outers:
        owned = []
        for hole in holes:
            containers = [candidate for candidate in outers
                          if _point_in_polygon2(hole["points2"][0],
                                                candidate["points2"])]
            if containers and min(containers,
                                  key=lambda item: item["area"]) is outer:
                owned.append(hole)
        outer_points = [transform(point) for point in outer["points3"]]
        hole_points = [[transform(point) for point in hole["points3"]]
                       for hole in owned]
        if reverse:
            outer_points.reverse()
            hole_points = [list(reversed(loop)) for loop in hole_points]
        _add_mesh_face(mesh, outer_points, region.attrs, hole_points)


def _build_mesh_offset(faces, direction, steps, rotation_subdivisions=0,
                       initial_offset: float = 0.0) -> Mesh:
    centre = _pivot(faces)
    mesh = Mesh()
    total_height = sum(height for height, _offset, _rotation in steps)
    travel_height = total_height
    if abs(travel_height) <= EPSILON:
        travel_height = next(
            (height for height, _offset, _rotation in steps
             if abs(height) > EPSILON), 1.0)
    travel = direction if travel_height > 0.0 else -direction
    oriented_faces = []
    for face in faces:
        outer = list(face.outer)
        holes = [list(loop) for loop in face.holes]
        if float(QVector3D.dotProduct(face.normal, travel)) < -EPSILON:
            outer.reverse()
            holes = [list(reversed(loop)) for loop in holes]
        oriented_faces.append((outer, holes))
    regions = _offset_regions(faces, oriented_faces, travel)
    if not regions:
        raise ValueError("The selection has no boundary loop to offset.")

    def transform(point, distance, rotation):
        relative = _rotate(point - centre, direction, rotation)
        return centre + relative + direction * distance

    cache: Dict[Tuple[int, float], dict] = {}

    def level_for(index, region, offset):
        key = (index, round(offset, 10))
        if key not in cache:
            cache[key] = _region_level(region, offset)
        return cache[key]

    previous_distance = 0.0
    previous_offset = float(initial_offset)
    previous_rotation = 0.0
    previous_levels = [level_for(index, region, previous_offset)
                       for index, region in enumerate(regions)]
    for region, level in zip(regions, previous_levels):
        _add_offset_cap(mesh, region, level,
                        lambda point: transform(point, 0.0, 0.0), True)

    for height, offset, rotation in steps:
        target_distance = previous_distance + height
        start_distance = previous_distance
        start_offset = previous_offset
        start_rotation = previous_rotation
        transitions = (max(0, int(rotation_subdivisions)) + 1
                       if abs(rotation - start_rotation) > EPSILON else 1)
        for transition_index in range(1, transitions + 1):
            fraction = transition_index / transitions
            target_offset = start_offset + (offset - start_offset) * fraction
            # Subdivide where an arm collapses or a corridor splits, so
            # the collapsed part ends on its ridge at that height and a
            # surviving island continues to its flat cap.  When nothing
            # survives as an island, the ridge is the top itself.
            fractions = [fraction]
            event_fractions = []
            for region in regions:
                for event in _offset_event_offsets(
                        region, previous_offset, target_offset):
                    event_fraction = (
                        (transition_index - 1)
                        + (event - previous_offset)
                        / (target_offset - previous_offset)) / transitions
                    if not any(abs(event_fraction - other) <= 1e-10
                               for other in event_fractions):
                        event_fractions.append(event_fraction)
            fractions = sorted(event_fractions) + [fraction]
            for sub_fraction in fractions:
                current_distance = start_distance + (
                    target_distance - start_distance) * sub_fraction
                current_offset = start_offset + (
                    offset - start_offset) * sub_fraction
                current_rotation = start_rotation + (
                    rotation - start_rotation) * sub_fraction
                current_levels = [level_for(index, region, current_offset)
                                  for index, region in enumerate(regions)]
                for region, lower, upper in zip(regions, previous_levels,
                                                current_levels):
                    for wall2 in _offset_walls(
                            region, lower, upper,
                            lower.get("effective_offset", previous_offset),
                            upper.get("effective_offset", current_offset)):
                        points = []
                        for point2, on_upper in wall2:
                            point3 = _region_point(region, point2)
                            if on_upper:
                                points.append(transform(
                                    point3, current_distance,
                                    current_rotation))
                            else:
                                points.append(transform(
                                    point3, previous_distance,
                                    previous_rotation))
                        _add_wall(mesh, points, region.attrs)
                previous_distance = current_distance
                previous_offset = current_offset
                previous_rotation = current_rotation
                previous_levels = current_levels

    for region, level in zip(regions, previous_levels):
        _add_offset_cap(
            mesh, region, level,
            lambda point, d=previous_distance, r=previous_rotation:
            transform(point, d, r), False)
    return mesh


def _build_mesh(faces: Sequence[_FaceData], direction: QVector3D,
               steps: Sequence[Tuple[float, float, float]],
               rotation_subdivisions: int = 0,
               initial_reference_scale_percent: float = 100.0) -> Mesh:
    centre = _pivot(faces)
    mesh = Mesh()
    cumulative_height = 0.0
    previous_distance = 0.0
    previous_scale = initial_reference_scale_percent / 100.0
    previous_rotation = 0.0

    total_height = sum(height for height, _scale, _rotation in steps)
    travel_height = total_height
    if abs(travel_height) <= EPSILON:
        travel_height = next(
            (height for height, _scale, _rotation in steps
             if abs(height) > EPSILON), 1.0)
    travel = direction if travel_height > 0.0 else -direction
    oriented_faces = []
    for face in faces:
        outer = list(face.outer)
        holes = [list(loop) for loop in face.holes]
        if float(QVector3D.dotProduct(face.normal, travel)) < -EPSILON:
            outer.reverse()
            holes = [list(reversed(loop)) for loop in holes]
        oriented_faces.append((outer, holes))
    boundary = _boundary_edges(faces, oriented_faces)

    # The base cap closes the starting end unless it is collapsed to a point.
    if previous_scale > EPSILON:
        for face, (outer, holes) in zip(faces, oriented_faces):
            scaled_outer = [
                _transform_point(point, centre, direction, 0.0,
                                 previous_scale, 0.0)
                for point in outer]
            scaled_holes = [
                [_transform_point(point, centre, direction, 0.0,
                                  previous_scale, 0.0)
                 for point in loop]
                for loop in holes]
            _add_mesh_face(
                mesh,
                list(reversed(scaled_outer)),
                face.attrs,
                [list(reversed(loop)) for loop in scaled_holes],
            )

    for height, scale_percent, rotation in steps:
        target_distance = previous_distance + height
        target_scale = scale_percent / 100.0
        start_distance = previous_distance
        start_scale = previous_scale
        start_rotation = previous_rotation
        transitions = (max(0, int(rotation_subdivisions)) + 1
                       if abs(rotation - start_rotation) > EPSILON else 1)

        for transition_index in range(1, transitions + 1):
            fraction = transition_index / transitions
            current_distance = start_distance + (
                target_distance - start_distance) * fraction
            current_scale = start_scale + (
                target_scale - start_scale) * fraction
            current_rotation = start_rotation + (
                rotation - start_rotation) * fraction

            for edge in boundary:
                previous_start = _transform_point(
                    edge.start, centre, direction, previous_distance,
                    previous_scale, previous_rotation)
                previous_end = _transform_point(
                    edge.end, centre, direction, previous_distance,
                    previous_scale, previous_rotation)
                current_start = _transform_point(
                    edge.start, centre, direction, current_distance,
                    current_scale, current_rotation)
                current_end = _transform_point(
                    edge.end, centre, direction, current_distance,
                    current_scale, current_rotation)
                attrs = faces[edge.face_index].attrs
                _add_wall(mesh, [previous_start, previous_end,
                                 current_end, current_start], attrs)

            previous_distance = current_distance
            previous_scale = current_scale
            previous_rotation = current_rotation
        cumulative_height = target_distance

    # A zero-scale loop collapses to a point and has no cap area.
    if previous_scale > EPSILON:
        for face, (outer, holes) in zip(faces, oriented_faces):
            transformed_outer = [
                _transform_point(point, centre, direction, cumulative_height,
                                 previous_scale, previous_rotation)
                for point in outer]
            transformed_holes = [
                [_transform_point(point, centre, direction, cumulative_height,
                                  previous_scale, previous_rotation)
                 for point in loop]
                for loop in holes]
            _add_mesh_face(mesh, transformed_outer, face.attrs,
                           transformed_holes)
    return mesh


def _scale_reference_radius(faces) -> float:
    """Root-mean-square vertex distance from the pivot.

    A centroid scale moves each edge by a different distance, so a wall
    angle in scale mode can only be a mean slope; this radius is the
    reference run that a 100 percent scale change would produce.
    """
    centre = _pivot(faces)
    unique = {}
    for face in faces:
        for point in face.outer:
            unique.setdefault(_point_key(point), point)
    if not unique:
        return 0.0
    return math.sqrt(
        sum((point - centre).length() ** 2 for point in unique.values())
        / len(unique))


def _resolve_step_heights(steps, initial_value: float, taper_mode: str,
                          input_mode: str, scale_reference_radius=None):
    """Return steps as (height, taper, rotation) triples for the builders.

    Offset steps are entered incrementally: each value is the signed
    edge movement from the previous loop, and the resolved taper is the
    cumulative offset from the original selection, starting from the
    initial offset. Steps of -2 then -0.725 therefore resolve to
    cumulative offsets -2 and -2.725, so a second inset can never jump
    back outward. Scale steps stay absolute percentages of the original
    selection, as before.

    In height input mode the first value already is the incremental
    height. In angle input mode it is the wall slope angle in degrees
    to the footprint plane, and the height is the horizontal run of
    the step times tan(angle): for offset taper the run is the step
    offset magnitude, so 45 degrees rises exactly as far as the edges
    move in that step, insetting or outsetting alike. A negative angle
    gives a negative height, extruding downward. Zero degrees is a
    flat ledge. Ninety degrees is a vertical wall, which no offset
    change can express, so it is rejected instead of dividing by zero.
    """
    resolved = []
    cumulative_offset = float(initial_value)
    previous_taper = float(initial_value)
    for index, (value, taper, rotation) in enumerate(steps):
        taper = float(taper)
        if taper_mode == "offset":
            step_offset = taper
            cumulative_offset += step_offset
            resolved_taper = cumulative_offset
            run = abs(step_offset)
        else:
            resolved_taper = taper
            run = None
            if input_mode == "angle":
                if (not scale_reference_radius
                        or scale_reference_radius <= EPSILON):
                    raise ValueError(
                        "Wall angle in scale mode needs a selection with "
                        "usable face vertices.")
                run = (abs(taper - previous_taper) / 100.0
                       * float(scale_reference_radius))
        if input_mode != "angle":
            height = float(value)
        else:
            angle = float(value)
            if not math.isfinite(angle) or abs(angle) > 90.0:
                raise ValueError(
                    f"Step {index + 1}: wall angle must be between "
                    "-90 and 90 degrees.")
            if abs(abs(angle) - 90.0) <= 1e-9:
                if run > EPSILON:
                    raise ValueError(
                        f"Step {index + 1}: a 90 degree wall is vertical "
                        "and cannot also change the taper. Use an angle "
                        "below 90, or height input for this step.")
                raise ValueError(
                    f"Step {index + 1}: a 90 degree wall with no taper "
                    "change does not define a height. Use height input "
                    "for a vertical step.")
            height = run * math.tan(math.radians(angle))
        resolved.append((height, resolved_taper, float(rotation)))
        previous_taper = taper
    return resolved

def _run(app, direction_mode: str, steps, rotation_subdivisions: int,
         initial_value: float = 0.0, taper_mode: str = "offset",
         input_mode: str = "height"):
    faces, edges = _collect_selection(app.scene)
    if not faces:
        raise ValueError(
            "Select at least one face directly or a group containing faces.")
    direction = _direction(faces, edges, direction_mode)
    if direction_mode != "line" and edges:
        raise ValueError(
            "A line is selected, but the chosen direction is not Selected line. "
            "Clear the line selection or change the direction mode.")

    steps = _resolve_step_heights(
        steps, initial_value, taper_mode, input_mode,
        _scale_reference_radius(faces) if taper_mode != "offset" else None)
    if taper_mode == "offset":
        mesh = _build_mesh_offset(
            faces, direction, steps, rotation_subdivisions, initial_value)
    else:
        mesh = _build_mesh(
            faces, direction, steps, rotation_subdivisions, initial_value)
    if not getattr(mesh, "faces", None):
        raise ValueError("No extrusion geometry was generated.")

    def mutate(scene):
        result = Group(mesh, name=PLUGIN_NAME)
        try:
            result.layer = getattr(scene, "active_layer", None)
        except Exception:
            pass
        scene.groups.append(result)
        scene.selection.clear()
        scene.selection.add(result)
        scene.version = getattr(scene, "version", 0) + 1

    app.viewport.history.execute(SnapshotImport(mutate))
    error = getattr(app.viewport.history, "last_error", None)
    if error:
        raise RuntimeError(f"IngeTrazo could not create the extrusion: {error}")
    notify = getattr(app.viewport, "notify_scene_changed", None)
    if callable(notify):
        notify()
    app.viewport.update()
    loop_count = len(steps)
    previous_rotation = 0.0
    for _height, _scale, rotation in steps:
        if abs(rotation - previous_rotation) > EPSILON:
            loop_count += max(0, int(rotation_subdivisions))
        previous_rotation = rotation
    total_height = sum(height for height, _taper, _rotation in steps)
    status = (f"Progressive extrusion created: {loop_count} loop(s), "
              f"total height {total_height:.4g}")
    if taper_mode == "offset" and steps:
        status += f", cumulative offset {steps[-1][1]:.4g}"
    app.viewport.flash_status(status + ".", 5000)
    return loop_count


class ProgressiveExtrusionPanel:
    def __init__(self, app):
        self._app = app
        self.widget = QWidget()
        self._build()

    def _build(self):
        root = QVBoxLayout(self.widget)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        intro = QLabel(
            "Extrude selected faces through a sequence of configurable loops. "
            "Each step is entered by incremental height or by wall angle. "
            "Offset taper moves every edge parallel to itself by the same "
            "distance, negative insetting and positive outsetting, and "
            "the offset of each step is incremental from the previous "
            "loop, so step offsets accumulate. The initial value controls "
            "the starting loop.")
        intro.setWordWrap(True)
        root.addWidget(intro)

        form = QFormLayout()
        self.direction_combo = QComboBox()
        self.direction_combo.addItem("Face/group average normal", "normal")
        self.direction_combo.addItem("X axis", "x")
        self.direction_combo.addItem("Y axis", "y")
        self.direction_combo.addItem("Z axis", "z")
        self.direction_combo.addItem("Selected line", "line")
        self.direction_combo.currentIndexChanged.connect(self.refresh)
        self.direction_combo.setToolTip(
            "For Selected line, select exactly one loose edge. Its endpoint "
            "order defines the positive direction.")
        form.addRow("Extrusion direction", self.direction_combo)
        self.taper_mode_combo = QComboBox()
        self.taper_mode_combo.addItem("Offset (edge distance)", "offset")
        self.taper_mode_combo.addItem("Scale (% of original)", "scale")
        self.taper_mode_combo.setToolTip(
            "Offset moves every boundary edge parallel to itself by the "
            "same signed distance, so the footprint tapers like a roof; "
            "each step offset is incremental from the previous loop and "
            "step offsets accumulate. Scale shrinks or grows the "
            "footprint about its centroid.")
        self._taper_mode = "offset"
        self._input_mode = "height"
        self._initial_values = {"offset": 0.0, "scale": 100.0}
        # Each taper/input combination keeps its own step values, so
        # switching modes never rewrites what the user typed.
        self._step_values = {
            ("offset", "height"): [(1.0, 0.0, 0.0)] * 3,
            ("offset", "angle"): [(45.0, -1.0, 0.0)] * 3,
            ("scale", "height"): [(1.0, 100.0, 0.0)] * 3,
            ("scale", "angle"): [(45.0, 75.0, 0.0), (45.0, 50.0, 0.0),
                                 (45.0, 25.0, 0.0)],
        }
        form.addRow("Taper mode", self.taper_mode_combo)
        self.step_input_combo = QComboBox()
        self.step_input_combo.addItem("Height per step", "height")
        self.step_input_combo.addItem("Wall angle (deg)", "angle")
        self.step_input_combo.setToolTip(
            "Height enters each step's incremental height directly. "
            "Wall angle enters the slope of the step walls to the "
            "footprint plane instead, and the height follows from the "
            "step taper change: at 45 degrees the step rises exactly as "
            "far as the edges move in that step, insetting or outsetting "
            "alike. A "
            "negative angle extrudes downward, 0 degrees is a flat "
            "ledge, and 90 degrees is vertical, so it needs height "
            "input. In scale mode the angle is the mean wall slope, "
            "since a centroid scale moves each edge differently.")
        form.addRow("Step input", self.step_input_combo)
        self.initial_label = QLabel("Initial offset")
        self.initial_spin = self._spin(0.0, -1_000_000.0, 1_000_000.0, 4, 0.05)
        self.initial_spin.setToolTip(
            "Offset the original face/group before the first extrusion "
            "step; this is the starting loop. Each step offset is then "
            "incremental from the previous loop and accumulates on top "
            "of this initial offset.")
        form.addRow(self.initial_label, self.initial_spin)
        self.taper_mode_combo.currentIndexChanged.connect(self._mode_changed)
        self.step_input_combo.currentIndexChanged.connect(
            self._input_changed)
        self.rotation_subdivisions_spin = QSpinBox()
        self.rotation_subdivisions_spin.setRange(0, 100)
        self.rotation_subdivisions_spin.setValue(3)
        self.rotation_subdivisions_spin.setToolTip(
            "Number of extra loops inserted between consecutive steps when "
            "their rotation values differ. Height, taper and rotation are "
            "interpolated linearly across the transition.")
        form.addRow("Loops on rotation change",
                    self.rotation_subdivisions_spin)
        root.addLayout(form)

        self.steps_table = QTableWidget(0, 3)
        self.steps_table.setHorizontalHeaderLabels([
            "Height per step", "Offset per step", "Rotation (deg)"])
        self.steps_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.steps_table.verticalHeader().setVisible(True)
        self.steps_table.setToolTip(
            "Each row creates one loop. Heights accumulate, and so do "
            "step offsets: Offset per step is the signed distance every "
            "edge moves parallel to itself in that step, measured from "
            "the previous loop, negative insetting and positive "
            "outsetting. Steps of -2 and -0.725 reach a cumulative "
            "offset of -2.725 from the original faces, on top of the "
            "initial offset. Scale and rotation remain absolute values "
            "relative to the original selected faces. In wall angle "
            "input the first column is the slope angle of the step "
            "walls, and each height is the step offset magnitude "
            "times tan(angle).")
        root.addWidget(self.steps_table)

        row_buttons = QHBoxLayout()
        row_buttons.setContentsMargins(0, 0, 0, 0)
        row_buttons.setSpacing(0)
        self.row_header_spacer = QWidget()
        row_buttons.addWidget(self.row_header_spacer)
        step_button_box = QWidget()
        step_button_box.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        step_button_layout = QVBoxLayout(step_button_box)
        step_button_layout.setContentsMargins(0, 0, 0, 0)
        step_button_layout.setSpacing(4)
        self.add_button = QPushButton("Add step")
        self.remove_button = QPushButton("Remove last step")
        self.add_button.clicked.connect(lambda: self._add_step())
        self.remove_button.clicked.connect(self._remove_step)
        step_button_layout.addWidget(self.add_button)
        step_button_layout.addWidget(self.remove_button)
        row_buttons.addWidget(step_button_box)
        row_buttons.addStretch(1)
        root.addLayout(row_buttons)

        self.status = QLabel("Select face(s) or a group containing faces.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self.create_button = QPushButton("Create Progressive Extrusion")
        self.create_button.setStyleSheet(
            "font-weight: bold; padding: 8px;")
        self.create_button.clicked.connect(self._create)
        root.addWidget(self.create_button)

        for height, taper, rotation in self._step_values[
                (self._taper_mode, self._input_mode)]:
            self._add_step(height, taper, rotation)
        self.refresh()

    @staticmethod
    def _spin(value, minimum, maximum, decimals, step):
        control = QDoubleSpinBox()
        control.setRange(minimum, maximum)
        control.setDecimals(decimals)
        control.setSingleStep(step)
        control.setValue(value)
        control.setKeyboardTracking(False)
        return control

    def _value_spin(self, value):
        if self._input_mode == "angle":
            return self._spin(value, -90.0, 90.0, 2, 5.0)
        return self._spin(value, -1_000_000.0, 1_000_000.0, 4, 0.1)

    def _taper_spin(self, value):
        if self._taper_mode == "offset":
            return self._spin(value, -1_000_000.0, 1_000_000.0, 4, 0.05)
        return self._spin(value, 0.0, 100_000.0, 3, 5.0)

    def _headers(self):
        value_header = ("Wall angle (deg)" if self._input_mode == "angle"
                        else "Height per step")
        taper_header = ("Offset per step"
                        if self._taper_mode == "offset"
                        else "Scale (% of original)")
        return [value_header, taper_header, "Rotation (deg)"]

    def _reload_steps(self):
        self.steps_table.setHorizontalHeaderLabels(self._headers())
        while self.steps_table.rowCount() > 0:
            self.steps_table.removeRow(self.steps_table.rowCount() - 1)
        for value, taper, rotation in self._step_values[
                (self._taper_mode, self._input_mode)]:
            self._add_step(value, taper, rotation)

    def _input_changed(self, _index=None):
        mode = self.step_input_combo.currentData()
        if mode == self._input_mode:
            return
        self._step_values[(self._taper_mode, self._input_mode)] = \
            self._steps()
        self._input_mode = mode
        self._reload_steps()
        self.refresh()

    def _mode_changed(self, _index=None):
        mode = self.taper_mode_combo.currentData()
        if mode == self._taper_mode:
            return
        self._step_values[(self._taper_mode, self._input_mode)] = \
            self._steps()
        self._initial_values[self._taper_mode] = self.initial_spin.value()
        self._taper_mode = mode
        if mode == "offset":
            self.initial_label.setText("Initial offset")
            self.initial_spin.setRange(-1_000_000.0, 1_000_000.0)
            self.initial_spin.setDecimals(4)
            self.initial_spin.setSingleStep(0.05)
            self.initial_spin.setToolTip(
                "Offset the original face/group before the first extrusion "
                "step; this is the starting loop. Each step offset is then "
                "incremental from the previous loop and accumulates on top "
                "of this initial offset.")
        else:
            self.initial_label.setText("Initial reference scale (%)")
            self.initial_spin.setRange(0.0, 100_000.0)
            self.initial_spin.setDecimals(3)
            self.initial_spin.setSingleStep(5.0)
            self.initial_spin.setToolTip(
                "Scale the original face/group before the first extrusion "
                "step. Step scale values remain relative to the original "
                "selection.")
        self.initial_spin.setValue(self._initial_values[mode])
        self._reload_steps()
        self.refresh()

    def _add_step(self, value=None, taper=None, rotation=0.0):
        if value is None:
            value = 45.0 if self._input_mode == "angle" else 1.0
        if taper is None:
            if self._taper_mode == "offset":
                # A new angle step needs a nonzero run to define its
                # height; a new height step starts vertical.
                taper = -1.0 if self._input_mode == "angle" else 0.0
            else:
                taper = 100.0
        row = self.steps_table.rowCount()
        self.steps_table.insertRow(row)
        self.steps_table.setVerticalHeaderItem(
            row, QTableWidgetItem(str(row + 1)))
        self.steps_table.setCellWidget(row, 0, self._value_spin(value))
        self.steps_table.setCellWidget(row, 1, self._taper_spin(taper))
        self.steps_table.setCellWidget(
            row, 2, self._spin(rotation, -360_000.0, 360_000.0,
                               2, 5.0))
        self._align_step_controls()
        self.remove_button.setEnabled(self.steps_table.rowCount() > 1)
        self.add_button.setEnabled(self.steps_table.rowCount() < 1000)

    def _align_step_controls(self):
        gutter = (self.steps_table.verticalHeader().sizeHint().width()
                  + self.steps_table.frameWidth())
        self.row_header_spacer.setFixedWidth(gutter)

    def _remove_step(self):
        if self.steps_table.rowCount() > 1:
            self.steps_table.removeRow(self.steps_table.rowCount() - 1)
        self._align_step_controls()
        self.remove_button.setEnabled(self.steps_table.rowCount() > 1)
        self.add_button.setEnabled(self.steps_table.rowCount() < 1000)

    def refresh(self):
        try:
            faces, edges = _collect_selection(self._app.scene)
            self.status.setText(
                f"Selected geometry: {len(faces)} face(s), "
                f"{len(edges)} loose edge(s).")
            line_mode = self.direction_combo.currentData() == "line"
            self.create_button.setEnabled(
                bool(faces) and (len(edges) == 1 if line_mode else not edges))
        except Exception as exc:
            self.create_button.setEnabled(False)
            self.status.setText(f"Could not read the selection: {exc}")

    def _steps(self):
        values = []
        for row in range(self.steps_table.rowCount()):
            value = self.steps_table.cellWidget(row, 0).value()
            taper = self.steps_table.cellWidget(row, 1).value()
            rotation = self.steps_table.cellWidget(row, 2).value()
            values.append((float(value), float(taper), float(rotation)))
        return values

    def _create(self):
        try:
            steps = self._steps()
            loop_count = _run(
                self._app,
                self.direction_combo.currentData(),
                steps,
                self.rotation_subdivisions_spin.value(),
                self.initial_spin.value(),
                self._taper_mode,
                self._input_mode,
            )
            QMessageBox.information(
                self.widget, PLUGIN_NAME,
                f"Created an extrusion with {loop_count} loops from "
                f"{len(steps)} configured step(s).")
        except Exception as exc:
            traceback.print_exc()
            QMessageBox.warning(self.widget, PLUGIN_NAME, str(exc))
        self.refresh()


def setup(app):
    if not CORE_OK:
        QMessageBox.critical(
            None, PLUGIN_NAME,
            f"IngeTrazo core is unavailable: {CORE_ERROR}")
        return
    try:
        panel = ProgressiveExtrusionPanel(app)
        dock = app.add_panel(
            PLUGIN_NAME, panel.widget, name="progressive_extrusion")
        app.add_menu_action(
            "Progressive Extrusion...",
            lambda: app.show_panel(dock),
            tip=("Create stepped extrusions with per-loop height or "
                 "wall angle, edge offset or scale taper, and "
                 "rotation controls."))
        try:
            app.on_document_changed(panel.refresh)
        except Exception:
            pass
        panel.refresh()
    except Exception:
        traceback.print_exc()
        QMessageBox.critical(
            None, PLUGIN_NAME,
            "Could not load the plugin.\n" + traceback.format_exc())
