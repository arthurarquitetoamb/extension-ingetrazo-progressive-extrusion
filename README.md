<img width="1600" height="1040" alt="progressive_extrusion_modes" src="https://github.com/user-attachments/assets/019cc935-e47e-484f-af61-523c274db538" />


## Progressive Extrusion

**Progressive Extrusion** is an IngeTrazo plugin that creates a stepped extrusion from one or more selected faces. Define each loop by edge offset or scale, give each step a height or a wall angle, set its rotation, then choose the direction in which the extrusion develops.

**Tested with IngeTrazo 0.6.6.**

## Features

- Extrude selected faces or groups containing faces.

- Choose the direction from the combined normal of the selected faces, the **X**, **Y**, or **Z** axis, or one selected edge.

- Choose the **Taper mode**:
  - **Offset (edge distance)** is the default. Every boundary edge moves parallel to itself by the same signed distance: negative values taper inward, positive values expand outward. Corners, including the reflex corner of an L-shaped plan, are formed by the intersection of the shifted edge lines, so the taper behaves like a roof over the plan instead of a scale about a centroid, where each edge would move a different distance.
  - **Scale (% of original)** keeps the original behaviour: each loop is scaled about the selection centroid, relative to 100% of the original selection.

- Offset collapse follows straight-skeleton topology. When an inset closes a narrow arm or corridor, that part ends cleanly on its ridge line or point, with no forced connections between collapsed edges and no degenerate faces. A part that survives the inset continues to a flat island top; an inset that closes a corridor splits the top into separate island caps.

- Holes offset in the opposite direction to the outer boundary: an outward offset shrinks a hole, an inward offset enlarges it.

- Adjacent coplanar faces merge into a single contour before offsetting, so internal edges do not generate walls.

- Choose the **Step input**:
  - **Height per step** sets each step's incremental height directly; heights accumulate along the extrusion.
  - **Wall angle (deg)** sets the slope of the step's walls against the plan plane, and the height is computed from the offset change since the previous loop: `height = |offset change| x tan(angle)`. At 45 degrees the height equals the edge displacement; at 60 degrees it is about 1.73 times the displacement. A positive angle rises for both inset and outset, a negative angle extrudes downward, and 0 degrees is a flat landing. A 90 degree wall is vertical and cannot define a height from an offset, so it is refused with an explanatory message: use **Height per step** for vertical walls. A step with no offset change at an angle below 90 degrees has zero height. In **Scale** taper mode, where each edge moves a different distance, the angle is the average wall slope.

- Set an **Initial offset**, or an initial reference scale in Scale mode, before the first step. Step offsets and scales remain relative to the original selection.

- Each combination of taper mode and step input keeps its own values when switching between them.

- Insert a configurable number of intermediate loops when the rotation changes between steps. Height, offset or scale, and rotation are interpolated across those loops.

- In Scale mode, set scale to **0%** to collapse a loop to a point.

- Preserve the selected faces' attributes, including color and material, on the generated geometry.

- Create planar side regions as single faces; warped side quads are triangulated.

- The status line reports the number of loops and the total height created, so the result of an angle step can be checked at a glance.

## Installation

1. Copy `progressive_extrusion.py` into your IngeTrazo plugins folder:

   ```
   %APPDATA%\ingetrazo\plugins\
   ```

2. Restart IngeTrazo.

3. Open **Extensions > Progressive Extrusion...**.

## Usage

1. Select one or more faces, or a group containing faces.

2. Choose an extrusion direction:

   - **Face/group average normal** uses the combined normal of the selected faces.

   - **X axis**, **Y axis**, or **Z axis** uses the corresponding world axis.

   - **Selected line** uses one selected edge. Its endpoint order defines the positive direction; select the face geometry as well.

3. Choose the **Taper mode**: **Offset (edge distance)** for a roof-like taper by equal edge displacement, or **Scale (% of original)** for centroid scaling.

4. Choose the **Step input**: **Height per step** or **Wall angle (deg)**.

5. Set the **Initial offset** (or initial reference scale in Scale mode) if the starting loop should differ from the original contour.

6. Configure the step rows:

   - **Height per step** is incremental; heights accumulate along the extrusion. In angle mode this column is the **wall angle** in degrees, and each step's height is computed from its offset change.

   - **Offset from original** is the signed edge distance of that step's loop from the original contour: negative tapers inward, positive expands outward. In Scale mode this column is **Scale (% of original)**, where `100%` is the original size regardless of the initial reference scale.

   - **Rotation (deg)** sets that loop's rotation around the extrusion direction.

7. Set **Loops on rotation change** to control how many additional loops are inserted between steps with different rotations. Set it to `0` for no intermediate loops.

8. Click **Create Progressive Extrusion**. The generated extrusion is added to the scene as a group and selected.

## License

Licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). 
