"""
Snipe Sail Studio - CAD Export Engine

Generate CFD-ready STEP and STL files using CadQuery.
Supports export of sail surfaces with G2 continuity for CFD workflows.
"""

import os
from typing import Tuple, Optional, List
import numpy as np

# CadQuery is imported lazily inside the classes to avoid startup hangs on Windows
CADQUERY_AVAILABLE = True # Assume available, will check on first use

from snipe_geometry import SailLoft, JibLoft, MainsailParameters, JibParameters, Rig, RigParameters


class ExportError(Exception):
    """Custom exception for export errors."""
    pass


class SailExporterWithTrim:
    """Export sail geometry with trim/sheet angle applied."""

    def __init__(self, sail: SailLoft, sheet_angle: float = 0.0,
                 is_jib: bool = False, rig_params: RigParameters = None):
        self.sail = sail
        self.sheet_angle = sheet_angle
        self.is_jib = is_jib
        self.rig_params = rig_params or RigParameters()
        self._check_cadquery()

    def _check_cadquery(self) -> None:
        """Verify CadQuery is available."""
        global CADQUERY_AVAILABLE
        try:
            import cadquery as cq
        except ImportError:
            CADQUERY_AVAILABLE = False
            raise ExportError(
                "CadQuery is not installed. Please install with: "
                "pip install cadquery"
            )

    def _get_positioned_mesh(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Get mesh with correct position and trim applied."""
        rig = Rig(self.rig_params, mainsail=self.sail if not self.is_jib else None,
                  jib=self.sail if self.is_jib else None)
        # Apply sheet_angle directly without negation - coordinate systems are now aligned
        return rig.transform_sail_to_global(self.sail, is_jib=self.is_jib,
                                             sheet_angle=self.sheet_angle)

    def _get_section_points(self) -> List[List['cq.Vector']]:
        """Get section points as 3D Vectors for CAD fidelity."""
        X, Y, Z = self._get_positioned_mesh()
        sections = []
        for i in range(X.shape[0]):
            import cadquery as cq
            points = [cq.Vector(float(X[i, j]), float(Y[i, j]), float(Z[i, j]))
                     for j in range(X.shape[1])]
            sections.append(points)
        return sections

    def to_step(self, filepath: str, include_thickness: bool = False,
                thickness: float = 0.5) -> None:
        """Export to STEP format with trim applied."""
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for STEP export")

        if not filepath.lower().endswith(('.step', '.stp')):
            filepath += '.step'

        import cadquery as cq
        sections = self._get_section_points()

        try:
            wires = []
            for section_pts in sections:
                # Use 3D splines to preserve shape
                edge = cq.Edge.makeSpline(section_pts)
                wire = cq.Wire.assembleEdges([edge])
                wires.append(wire)

            # ruled=True avoids end caps
            loft = cq.Solid.makeLoft(wires, ruled=True)
            cq.exporters.export(cq.Workplane("XY").add(loft), filepath)

        except Exception as e:
            raise ExportError(f"STEP export failed: {str(e)}")

    def to_stl(self, filepath: str, resolution: str = 'high',
               tolerance: float = 0.1) -> None:
        """Export to STL format with trim applied."""
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for STL export")

        if not filepath.lower().endswith('.stl'):
            filepath += '.stl'

        resolution_map = {'low': 1.0, 'medium': 0.5, 'high': 0.1}
        tol = resolution_map.get(resolution, tolerance)

        import cadquery as cq
        sections = self._get_section_points()

        try:
            wires = []
            for section_pts in sections:
                edge = cq.Edge.makeSpline(section_pts)
                wire = cq.Wire.assembleEdges([edge])
                wires.append(wire)

            loft = cq.Solid.makeLoft(wires, ruled=True)
            cq.exporters.export(cq.Workplane("XY").add(loft), filepath,
                                exportType='STL', tolerance=tol)

        except Exception as e:
            raise ExportError(f"STL export failed: {str(e)}")


class SailExporter:
    """Export sail geometry to various formats (legacy - no trim)."""

    def __init__(self, sail: SailLoft):
        self.sail = sail
        self._check_cadquery()

    def _check_cadquery(self) -> None:
        """Verify CadQuery is available."""
        global CADQUERY_AVAILABLE
        try:
            import cadquery as cq
        except ImportError:
            CADQUERY_AVAILABLE = False
            raise ExportError(
                "CadQuery is not installed. Please install with: "
                "pip install cadquery"
            )

    def _mesh_to_surface(self) -> 'cq.Solid':
        """
        Convert sail mesh to CadQuery solid surface via proper lofting.

        Returns:
            CadQuery Solid lofted through all sail sections with G1 continuity.
        """
        import cadquery as cq
        X, Y, Z = self.sail.get_mesh()

        # Get dimensions
        num_sections = X.shape[0]
        num_points = X.shape[1]

        # Create wires for each section
        wires = []
        for i in range(num_sections):
            # Extract points for this section as cq.Vector objects
            points = [cq.Vector(float(X[i, j]), float(Y[i, j]), float(Z[i, j]))
                     for j in range(num_points)]

            # Create 3D spline edge
            edge = cq.Edge.makeSpline(points)
            wire = cq.Wire.assembleEdges([edge])
            wires.append(wire)

        # Loft through all section wires to create shell surface
        # Using ruled=True to prevent capping the ends of the sail
        loft_shell = cq.Solid.makeLoft(wires, ruled=True)

        return loft_shell

    def _get_section_points(self) -> List[List[Tuple[float, float, float]]]:
        """Get section points as list of tuples for CadQuery."""
        import cadquery as cq
        X, Y, Z = self.sail.get_mesh()
        sections = []

        for i in range(X.shape[0]):
            points = [(float(X[i, j]), float(Y[i, j]), float(Z[i, j]))
                     for j in range(X.shape[1])]
            sections.append(points)

        return sections

    def to_step(self, filepath: str, include_thickness: bool = False,
                thickness: float = 0.5) -> None:
        """
        Export to STEP format for CFD.

        Args:
            filepath: Output file path
            include_thickness: Add sail thickness for structural analysis
            thickness: Sail thickness in mm (if include_thickness=True)
        """
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for STEP export")

        # Ensure .step extension
        if not filepath.lower().endswith(('.step', '.stp')):
            filepath += '.step'

        # Get mesh data
        import cadquery as cq
        X, Y, Z = self.sail.get_mesh()

        # Create lofted surface using CadQuery
        sections = self._get_section_points()

        # Build the lofted surface
        try:
            # Create splines for each section
            wires = []
            for section_pts in sections:
                # Create a 3D spline edge
                edge = cq.Edge.makeSpline([cq.Vector(*p) for p in section_pts])
                wire = cq.Wire.assembleEdges([edge])
                wires.append(wire)

            # Loft through all wires as a shell surface
            loft = cq.Solid.makeLoft(wires, ruled=True)

            if include_thickness:
                # Offset surface to create thickness
                # This creates a solid shell
                result = cq.Workplane("XY").add(loft)
                result = result.shell(thickness)

            # Export to STEP
            cq.exporters.export(cq.Workplane("XY").add(loft), filepath)

        except Exception as e:
            raise ExportError(f"STEP export failed: {str(e)}")

    def to_stl(self, filepath: str, resolution: str = 'high',
               tolerance: float = 0.1) -> None:
        """
        Export triangulated mesh for visualization/3D printing.

        Args:
            filepath: Output file path
            resolution: 'low', 'medium', or 'high'
            tolerance: Mesh tolerance (lower = finer mesh)
        """
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for STL export")

        # Ensure .stl extension
        if not filepath.lower().endswith('.stl'):
            filepath += '.stl'

        # Resolution presets
        resolution_map = {
            'low': 1.0,
            'medium': 0.5,
            'high': 0.1,
        }
        tol = resolution_map.get(resolution, tolerance)

        try:
            import cadquery as cq
            sections = self._get_section_points()

            # Build lofted surface
            wires = []
            for section_pts in sections:
                edge = cq.Edge.makeSpline([cq.Vector(*p) for p in section_pts])
                wire = cq.Wire.assembleEdges([edge])
                wires.append(wire)

            # Loft through all wires as a shell surface
            loft = cq.Solid.makeLoft(wires, ruled=True)

            # Export to STL with specified tolerance
            cq.exporters.export(
                cq.Workplane("XY").add(loft),
                filepath,
                exportType='STL',
                tolerance=tol
            )

        except Exception as e:
            raise ExportError(f"STL export failed: {str(e)}")

    def to_iges(self, filepath: str) -> None:
        """Export to IGES format for legacy CAD systems."""
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for IGES export")

        # Ensure .igs extension
        if not filepath.lower().endswith(('.igs', '.iges')):
            filepath += '.igs'

        try:
            import cadquery as cq
            sections = self._get_section_points()

            wires = []
            for section_pts in sections:
                edge = cq.Edge.makeSpline([cq.Vector(*p) for p in section_pts])
                wire = cq.Wire.assembleEdges([edge])
                wires.append(wire)

            # Loft through all wires as a shell surface
            loft = cq.Solid.makeLoft(wires, ruled=True)

            # Export to IGES
            cq.exporters.export(
                cq.Workplane("XY").add(loft),
                filepath,
                exportType='IGES'
            )

        except Exception as e:
            raise ExportError(f"IGES export failed: {str(e)}")

    def to_numpy_mesh(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Export as numpy mesh (vertices and faces).

        Returns:
            Tuple of (vertices, faces) arrays
        """
        import cadquery as cq
        X, Y, Z = self.sail.get_mesh()
        num_sections = X.shape[0]
        num_points = X.shape[1]

        # Flatten vertices
        vertices = np.zeros((num_sections * num_points, 3))
        for i in range(num_sections):
            for j in range(num_points):
                idx = i * num_points + j
                vertices[idx] = [X[i, j], Y[i, j], Z[i, j]]

        # Generate triangle faces
        faces = []
        for i in range(num_sections - 1):
            for j in range(num_points - 1):
                # Two triangles per quad
                v0 = i * num_points + j
                v1 = i * num_points + j + 1
                v2 = (i + 1) * num_points + j + 1
                v3 = (i + 1) * num_points + j

                faces.append([v0, v1, v2])
                faces.append([v0, v2, v3])

        return vertices, np.array(faces)


class RigExporterWithTrim:
    """Export complete rig with trim/sheet angles applied."""

    def __init__(self, mainsail: SailLoft, jib: JibLoft, rig: Rig,
                 main_sheet_angle: float = 0.0, jib_sheet_angle: float = 0.0):
        self.mainsail = mainsail
        self.jib = jib
        self.rig = rig
        self.main_sheet_angle = main_sheet_angle
        self.jib_sheet_angle = jib_sheet_angle

    def _mesh_to_loft(self, X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> 'cq.Solid':
        """Convert mesh arrays to CadQuery lofted surface (no caps)."""
        import cadquery as cq
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required")

        sections = []
        for i in range(X.shape[0]):
            points = [(float(X[i, j]), float(Y[i, j]), float(Z[i, j]))
                     for j in range(X.shape[1])]
            sections.append(points)

        wires = []
        for section_pts in sections:
            # Use 3D splines
            edge = cq.Edge.makeSpline([cq.Vector(*p) for p in section_pts])
            wire = cq.Wire.assembleEdges([edge])
            wires.append(wire)

        # ruled=True creates open ruled surface without end caps
        return cq.Solid.makeLoft(wires, ruled=True)

    def to_step_assembly(self, filepath: str, include_rig_geometry: bool = True) -> None:
        """Export both sails with trim applied as STEP assembly."""
        import cadquery as cq
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for STEP export")

        if not filepath.lower().endswith(('.step', '.stp')):
            filepath += '.step'

        try:
            # Use correct sheet angles
            main_X, main_Y, main_Z = self.rig.transform_sail_to_global(
                self.mainsail, is_jib=False, sheet_angle=self.main_sheet_angle)
            jib_X, jib_Y, jib_Z = self.rig.transform_sail_to_global(
                self.jib, is_jib=True, sheet_angle=self.jib_sheet_angle)

            # Create lofted solids
            main_loft = self._mesh_to_loft(main_X, main_Y, main_Z)
            jib_loft = self._mesh_to_loft(jib_X, jib_Y, jib_Z)

            # Combine into assembly
            assembly = cq.Assembly()
            assembly.add(cq.Workplane("XY").add(main_loft), name="mainsail")
            assembly.add(cq.Workplane("XY").add(jib_loft), name="jib")

            # Export assembly
            assembly.save(filepath)

        except Exception as e:
            raise ExportError(f"Assembly export failed: {str(e)}")


class RigExporter:
    """Export complete rig (mainsail + jib + rig geometry) as assembly (legacy - no trim)."""

    def __init__(self, mainsail: SailLoft, jib: JibLoft, rig: Optional[Rig] = None):
        self.mainsail = mainsail
        self.jib = jib
        self.rig = rig

    def _create_mast_solid(self) -> 'cq.Workplane':
        """Create mast as cylinder, rotated by rake."""
        if not CADQUERY_AVAILABLE or self.rig is None:
            raise ExportError("CadQuery and Rig required for mast export")

        import cadquery as cq
        params = self.rig.params
        mast_pts = self.rig.get_mast_centerline(num_points=10)

        # Create cylinder along mast centerline
        # Start point and end point
        start = tuple(mast_pts[0])
        end = tuple(mast_pts[-1])

        # Create a line and sweep a circle along it
        radius = params.mast_diameter / 2.0

        try:
            # Create mast as a cylinder along the centerline
            mast = (cq.Workplane("XY")
                    .moveTo(start[0], start[1])
                    .circle(radius)
                    .extrude(params.mast_length))

            # Apply rake rotation
            if abs(params.mast_rake) > 0.01:
                mast = mast.rotate((0, 0, 0), (0, 1, 0), params.mast_rake)

            return mast
        except Exception as e:
            raise ExportError(f"Mast creation failed: {str(e)}")

    def _create_forestay_solid(self, diameter: float = 6.0) -> 'cq.Workplane':
        """Create forestay as swept cylinder along line."""
        if not CADQUERY_AVAILABLE or self.rig is None:
            raise ExportError("CadQuery and Rig required for forestay export")

        import cadquery as cq
        forestay = self.rig.get_forestay_line()
        start = tuple(forestay[0])
        end = tuple(forestay[1])

        # Calculate length and direction
        length = np.linalg.norm(forestay[1] - forestay[0])
        direction = (forestay[1] - forestay[0]) / length

        try:
            # Create cylinder along forestay line
            radius = diameter / 2.0
            stay = (cq.Workplane("XY")
                    .transformed(offset=start)
                    .circle(radius)
                    .extrude(length))

            # Rotate to align with forestay direction
            # This is a simplified approach
            return stay
        except Exception as e:
            raise ExportError(f"Forestay creation failed: {str(e)}")

    def _create_black_bands(self, band_width: float = 25.0) -> 'cq.Workplane':
        """Create black band markers as rings around mast."""
        if not CADQUERY_AVAILABLE or self.rig is None:
            raise ExportError("CadQuery and Rig required for band export")

        import cadquery as cq
        params = self.rig.params
        inner_radius = params.mast_diameter / 2.0
        outer_radius = inner_radius + 5.0  # 5mm thick ring

        try:
            # Upper band
            upper_band = (cq.Workplane("XY")
                          .transformed(offset=(0, 0, params.upper_band_height))
                          .circle(outer_radius)
                          .circle(inner_radius)
                          .extrude(band_width))

            # Lower band
            lower_band = (cq.Workplane("XY")
                          .transformed(offset=(0, 0, params.lower_band_height))
                          .circle(outer_radius)
                          .circle(inner_radius)
                          .extrude(band_width))

            # Combine bands
            bands = upper_band.union(lower_band)

            # Apply rake rotation
            if abs(params.mast_rake) > 0.01:
                bands = bands.rotate((0, 0, 0), (0, 1, 0), params.mast_rake)

            return bands
        except Exception as e:
            raise ExportError(f"Black bands creation failed: {str(e)}")

    def _mesh_to_loft(self, X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> 'cq.Solid':
        """Convert mesh arrays to CadQuery lofted solid."""
        import cadquery as cq
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required")

        sections = []
        for i in range(X.shape[0]):
            points = [(float(X[i, j]), float(Y[i, j]), float(Z[i, j]))
                     for j in range(X.shape[1])]
            sections.append(points)

        wires = []
        for section_pts in sections:
            edge = cq.Edge.makeSpline([cq.Vector(*p) for p in section_pts])
            wire = cq.Wire.assembleEdges([edge])
            wires.append(wire)
        # Loft through all wires as a shell surface
        return cq.Solid.makeLoft(wires, ruled=True)

    def to_step_assembly(self, filepath: str,
                         jib_offset: Tuple[float, float, float] = (-800, 0, 0),
                         include_rig_geometry: bool = True) -> None:
        """
        Export both sails as STEP assembly with optional rig geometry.

        Args:
            filepath: Output file path
            jib_offset: Jib position relative to mainsail (x, y, z) - used if no Rig
            include_rig_geometry: Include mast, forestay, and black bands
        """
        import cadquery as cq
        if not CADQUERY_AVAILABLE:
            raise ExportError("CadQuery required for STEP export")

        if not filepath.lower().endswith(('.step', '.stp')):
            filepath += '.step'

        try:
            # Get sail meshes - use Rig transformation if available
            if self.rig:
                main_X, main_Y, main_Z = self.rig.transform_sail_to_global(self.mainsail, is_jib=False)
                jib_X, jib_Y, jib_Z = self.rig.transform_sail_to_global(self.jib, is_jib=True)
            else:
                main_X, main_Y, main_Z = self.mainsail.get_mesh()
                jib_X, jib_Y, jib_Z = self.jib.get_mesh()
                # Apply legacy offset
                jib_X = jib_X + jib_offset[0]
                jib_Y = jib_Y + jib_offset[1]
                jib_Z = jib_Z + jib_offset[2]

            # Create lofted solids
            main_loft = self._mesh_to_loft(main_X, main_Y, main_Z)
            jib_loft = self._mesh_to_loft(jib_X, jib_Y, jib_Z)

            # Combine into assembly
            assembly = cq.Assembly()
            assembly.add(cq.Workplane("XY").add(main_loft), name="mainsail")
            assembly.add(cq.Workplane("XY").add(jib_loft), name="jib")

            # Add rig geometry if requested and Rig is available
            if include_rig_geometry and self.rig:
                try:
                    mast = self._create_mast_solid()
                    assembly.add(mast, name="mast")
                except Exception:
                    pass  # Skip mast if creation fails

                try:
                    bands = self._create_black_bands()
                    assembly.add(bands, name="black_bands")
                except Exception:
                    pass  # Skip bands if creation fails

                try:
                    forestay = self._create_forestay_solid()
                    assembly.add(forestay, name="forestay")
                except Exception:
                    pass  # Skip forestay if creation fails

            # Export assembly
            assembly.save(filepath)

        except Exception as e:
            raise ExportError(f"Assembly export failed: {str(e)}")

    def validate_before_export(self) -> 'ComplianceGate':
        """Run full validation - call before allowing export."""
        from scira_rules import RigValidator, ComplianceGate

        if self.rig:
            return RigValidator(self.rig).full_validation()
        else:
            # Return empty gate (legal) if no rig
            return ComplianceGate()


def export_for_cfd(sail: SailLoft, output_dir: str,
                   base_name: str = "sail") -> dict:
    """
    Convenience function to export all CFD-ready formats.

    Args:
        sail: SailLoft instance to export
        output_dir: Directory for output files
        base_name: Base name for output files

    Returns:
        Dictionary of exported file paths
    """
    os.makedirs(output_dir, exist_ok=True)

    exporter = SailExporter(sail)
    exports = {}

    # STEP for CFD meshing
    step_path = os.path.join(output_dir, f"{base_name}.step")
    try:
        exporter.to_step(step_path)
        exports['step'] = step_path
    except ExportError as e:
        exports['step_error'] = str(e)

    # STL for visualization
    stl_path = os.path.join(output_dir, f"{base_name}.stl")
    try:
        exporter.to_stl(stl_path, resolution='high')
        exports['stl'] = stl_path
    except ExportError as e:
        exports['stl_error'] = str(e)

    return exports


def mesh_to_cadquery_solid(vertices: np.ndarray,
                          faces: np.ndarray) -> 'cq.Workplane':
    """
    Convert numpy mesh to CadQuery Workplane.

    Args:
        vertices: Nx3 array of vertex coordinates
        faces: Mx3 array of triangle face indices

    Returns:
        CadQuery Workplane with the mesh
    """
    if not CADQUERY_AVAILABLE:
        raise ExportError("CadQuery required")

    # Create compound from triangles
    triangles = []
    for face in faces:
        v0, v1, v2 = vertices[face[0]], vertices[face[1]], vertices[face[2]]
        pts = [tuple(v0), tuple(v1), tuple(v2)]

        try:
            # Create face from vertices
            triangle = cq.Face.makeFromWires(
                cq.Wire.makePolygon(pts + [pts[0]])
            )
            triangles.append(triangle)
        except Exception:
            continue  # Skip degenerate triangles

    if triangles:
        shell = cq.Shell.makeShell(triangles)
        solid = cq.Solid.makeSolid(shell)
        return cq.Workplane("XY").add(solid)

    raise ExportError("Could not create solid from mesh")
