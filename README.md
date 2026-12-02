<img width="1600" height="1040" alt="progressive_extrusion_modes" src="https://github.com/user-attachments/assets/019cc935-e47e-484f-af61-523c274db538" />




# Progressive Extrusion

**Progressive Extrusion** is an IngeTrazo plugin that creates a stepped extrusion from one or more selected faces. Define the height, scale, and rotation of each loop independently, then choose the direction in which the extrusion develops.

**Tested with IngeTrazo 0.6.4.2.**

## Features

- Extrude selected faces or groups containing faces.
- Choose the direction from the combined normal of the selected faces, the **X**, **Y**, or **Z** axis, or one selected edge.
- Configure each step's incremental height, scale, and rotation.
- Set an initial reference scale before the first step. Step scales remain relative to 100% of the original selection.
- Insert a configurable number of intermediate loops when the rotation changes between steps. Height, scale, and rotation are interpolated across those loops.
- Set scale to **0%** to collapse a loop to a point.
- Preserve the selected faces' attributes, including color and material, on the generated geometry.
- Create planar side regions as single faces; warped side quads are triangulated.

## Installation

1. Copy `progressive_extrusion.py` into your IngeTrazo plugins folder:

   ```text
   %APPDATA%\ingetrazo\plugins\
   ```

2. Restart IngeTrazo.
3. Open **Extensions > Progressive Extrusion…**.

## Usage

1. Select one or more faces, or a group containing faces.
2. Choose an extrusion direction:
   - **Face/group average normal** uses the combined normal of the selected faces.
   - **X axis**, **Y axis**, or **Z axis** uses the corresponding world axis.
   - **Selected line** uses one selected edge. Its endpoint order defines the positive direction; select the face geometry as well.
3. Set the **Initial reference scale (%)** if the starting loop should differ from the original size.
4. Configure the step rows:
   - **Height per step** is incremental; heights accumulate along the extrusion.
   - **Scale (% of original)** is the scale of that step's loop relative to the original selection. A value of `100%` is the original size, regardless of the initial reference scale.
   - **Rotation (°)** sets that loop's rotation around the extrusion direction.
5. Set **Loops on rotation change** to control how many additional loops are inserted between steps with different rotations. Set it to `0` for no intermediate loops.
6. Click **Create Progressive Extrusion**. The generated extrusion is added to the scene as a group and selected.

## License

Licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). See the [GNU GPLv3](https://www.gnu.org/licenses/gpl-3.0.html).
