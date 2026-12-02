#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Progressive Extrusion — IngeTrazo plugin.

Select one or more faces, or groups containing faces, then build a stepped
extrusion. Each row defines one loop: its incremental height and its scale
and rotation relative to the original selection. An optional initial scale
controls the starting reference loop.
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


def _run(app, direction_mode: str, steps, rotation_subdivisions: int,
         initial_reference_scale_percent: float = 100.0):
    faces, edges = _collect_selection(app.scene)
    if not faces:
        raise ValueError(
            "Select at least one face directly or a group containing faces.")
    direction = _direction(faces, edges, direction_mode)
    if direction_mode != "line" and edges:
        raise ValueError(
            "A line is selected, but the chosen direction is not Selected line. "
            "Clear the line selection or change the direction mode.")

    mesh = _build_mesh(
        faces, direction, steps, rotation_subdivisions,
        initial_reference_scale_percent)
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
    app.viewport.flash_status(
        f"Progressive extrusion created: {loop_count} loop(s).", 5000)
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
            "Each step's height is incremental; step scale and rotation are "
            "measured from the original selection. The initial reference "
            "scale controls the starting loop.")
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
        self.initial_reference_scale_spin = self._spin(
            100.0, 0.0, 100_000.0, 3, 5.0)
        self.initial_reference_scale_spin.setToolTip(
            "Scale the original face/group before the first extrusion step. "
            "Step scale values remain relative to the original selection.")
        form.addRow("Initial reference scale (%)",
                    self.initial_reference_scale_spin)
        self.rotation_subdivisions_spin = QSpinBox()
        self.rotation_subdivisions_spin.setRange(0, 100)
        self.rotation_subdivisions_spin.setValue(3)
        self.rotation_subdivisions_spin.setToolTip(
            "Number of extra loops inserted between consecutive steps when "
            "their rotation values differ. Height, scale and rotation are "
            "interpolated linearly across the transition.")
        form.addRow("Loops on rotation change",
                    self.rotation_subdivisions_spin)
        root.addLayout(form)

        self.steps_table = QTableWidget(0, 3)
        self.steps_table.setHorizontalHeaderLabels([
            "Height per step", "Scale (% of original)", "Rotation (°)"])
        self.steps_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.steps_table.verticalHeader().setVisible(True)
        self.steps_table.setToolTip(
            "Each row creates one loop. Heights accumulate. Scale and rotation "
            "are absolute values relative to the original selected faces; "
            "the initial reference scale affects only the starting loop.")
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

        self._add_step(1.0, 100.0, 0.0)
        self._add_step(1.0, 100.0, 0.0)
        self._add_step(1.0, 100.0, 0.0)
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

    def _add_step(self, height=1.0, scale=100.0, rotation=0.0):
        row = self.steps_table.rowCount()
        self.steps_table.insertRow(row)
        self.steps_table.setVerticalHeaderItem(
            row, QTableWidgetItem(str(row + 1)))
        self.steps_table.setCellWidget(
            row, 0, self._spin(height, -1_000_000.0, 1_000_000.0,
                               4, 0.1))
        self.steps_table.setCellWidget(
            row, 1, self._spin(scale, 0.0, 100_000.0, 3, 5.0))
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
            height = self.steps_table.cellWidget(row, 0).value()
            scale = self.steps_table.cellWidget(row, 1).value()
            rotation = self.steps_table.cellWidget(row, 2).value()
            values.append((float(height), float(scale), float(rotation)))
        return values

    def _create(self):
        try:
            steps = self._steps()
            loop_count = _run(
                self._app,
                self.direction_combo.currentData(),
                steps,
                self.rotation_subdivisions_spin.value(),
                self.initial_reference_scale_spin.value(),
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
            "Progressive Extrusion…",
            lambda: app.show_panel(dock),
            tip=("Create stepped extrusions with per-loop height, scale, "
                 "and rotation controls."))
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
