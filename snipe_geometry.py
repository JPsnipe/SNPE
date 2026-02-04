"""
Snipe Sail Studio - Geometric Engine

B-Spline based sail surface generation with broadseaming simulation.
Implements North Sails-style lofting for CFD-ready geometry.

================================================================================
COORDINATE SYSTEMS
================================================================================

1. SECTION LOCAL COORDINATES (2D)
   - X: chord position (0=luff, chord_length=leech)
   - Y: camber depth (0=chord line, positive=leeward)
   - Used in: SailSection.points

2. SAIL LOCAL COORDINATES (3D)
   - X: chord direction (0=luff edge)
   - Y: camber depth (perpendicular to chord)
   - Z: height along luff (0=tack, luff_length=head)
   - Used in: SailLoft intermediate calculations

3. BOAT GLOBAL COORDINATES (3D)
   - Origin: Mast Datum Point (MDP) at deck level
   - X: longitudinal (+aft, -forward toward bow)
   - Y: transverse (+starboard, -port)
   - Z: vertical (+up from deck)
   - Used in: Rig.transform_sail_to_global() output

4. THREE.JS COORDINATES (frontend)
   - X: same as boat (longitudinal)
   - Y: height (swapped from boat.Z)
   - Z: transverse (swapped from boat.Y)
   - Transformation: boat(X,Y,Z) → threejs(X,Z,Y)

SAIL CORNERS (Puños):
    - Tack (Amura): Lower luff corner, attaches to boom/forestay deck
    - Head (Driza): Upper corner, attaches to halyard
    - Clew (Escota): Lower leech corner, attaches to sheet

JIB POSITIONING:
    The jib luff is constrained to lie exactly on the forestay line.
    - Tack: forestay_deck_point (typically -1850, 0, 450) at bow stemhead
    - Head: calculated along forestay direction at luff_length distance
    - The luff edge is forced onto forestay in get_stay_constrained_jib_mesh()

MAINSAIL POSITIONING:
    The mainsail luff follows the mast.
    - Tack: lower_band_height + mast_vertical_offset on mast
    - Head: tack + luff_length along mast direction (with rake)
================================================================================
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import numpy as np
from scipy.interpolate import splprep, splev, BSpline, PchipInterpolator
from scipy.interpolate import make_interp_spline, RectBivariateSpline


@dataclass
class SailSection:
    """Single horizontal cross-section of the sail."""

    height: float          # Distance from foot (0.0 = foot, 1.0 = head)
    chord: float           # Section width (mm)
    camber: float          # Max depth as fraction of chord (0.08-0.12 typical)
    draft_position: float  # Camber location (0.35 upwind, 0.45 reaching)
    twist: float           # Rotation angle from foot reference (degrees)
    points: Optional[np.ndarray] = None  # Interpolated B-spline points

    def generate_points(self, num_points: int = 60) -> np.ndarray:
        """
        Generate section curve using NACA 4-digit camber line.

        This is the standard sail section formula used in production sail design.
        C1 continuous at the join point - sufficient for CFD and visualization.
        """
        t = np.linspace(0, 1, num_points)
        x = t * self.chord

        m = self.camber * self.chord  # Maximum camber height
        p = self.draft_position        # Position of max camber

        y = np.zeros_like(t)

        # Forward of max camber
        mask_fwd = t <= p
        if p > 0:
            y[mask_fwd] = m * (2 * p * t[mask_fwd] - t[mask_fwd]**2) / (p**2)

        # Aft of max camber
        mask_aft = t > p
        if p < 1:
            y[mask_aft] = m * ((1 - 2*p) + 2*p*t[mask_aft] - t[mask_aft]**2) / ((1-p)**2)

        self.points = np.column_stack([x, y])
        return self.points

    def get_3d_points(self, z_position: float) -> np.ndarray:
        """Transform section points to 3D with twist applied."""
        if self.points is None:
            self.generate_points()

        # Apply twist rotation around the luff (x=0)
        twist_rad = np.radians(self.twist)
        cos_t, sin_t = np.cos(twist_rad), np.sin(twist_rad)

        # Rotate in X-Y plane (twist around vertical axis at luff)
        x_local = self.points[:, 0]
        y_local = self.points[:, 1]

        x_rotated = x_local * cos_t - y_local * sin_t
        y_rotated = x_local * sin_t + y_local * cos_t

        # Create 3D array: X (chord direction), Y (camber depth), Z (height)
        z = np.full_like(x_rotated, z_position)

        return np.column_stack([x_rotated, y_rotated, z])


@dataclass
class BroadseamCalculator:
    """Visual panel layout - affects geometry but no material simulation."""

    panel_count: int = 6
    seam_positions: List[float] = field(default_factory=list)

    def __post_init__(self):
        if not self.seam_positions:
            # Default evenly spaced seams
            self.seam_positions = [i / self.panel_count for i in range(1, self.panel_count)]

    def calculate_panel_camber(self, section: SailSection, panel_index: int) -> float:
        """
        Geometric camber adjustment per panel.
        Panels near the middle of the sail tend to have fuller shape.
        """
        # Simple geometric adjustment - center panels are fuller
        center_factor = 1.0 - abs(panel_index - self.panel_count / 2) / (self.panel_count / 2)
        adjustment = 0.02 * center_factor  # Up to 2% extra camber at center
        return section.camber + adjustment

    def get_seam_lines(self, sail_height: float) -> List[float]:
        """Get seam positions in absolute height units."""
        return [pos * sail_height for pos in self.seam_positions]


@dataclass
class MainsailParameters:
    """Dataclass for mainsail parameters."""

    # Dimensions in mm (SCIRA limits - VERIFIED Feb 2026)
    # NOTE: luff_length must fit within band gap (5112mm max)
    # NOTE: foot_length limited by boom band (2559mm from mast)
    luff_length: float = 5105.0      # max 5112 (band gap) - VERIFIED
    foot_length: float = 2554.0      # max 2559 (boom band) - VERIFIED
    leech_length: float = 5850.0     # max ~5900 (derived geometrically)

    # Shape parameters (legacy - used if section_* not provided)
    camber_foot: float = 0.10        # 10% at foot
    camber_head: float = 0.06        # 6% at head
    draft_position: float = 0.38     # 35-40% for upwind
    max_twist: float = 15.0          # degrees at head

    # Per-section draft control (5 sections: Foot, 25%, 50%, 75%, Head)
    # Draft (camber depth) as fraction of chord at each section
    # If None, will be interpolated from camber_foot/camber_head
    section_draft: Optional[List[float]] = None
    # Draft position (max camber location) as fraction of chord at each section
    # If None, will use draft_position for all sections
    section_draft_position: Optional[List[float]] = None
    # Heights of the 5 control sections (0=foot, 1=head)
    section_heights: List[float] = field(default_factory=lambda: [0.0, 0.25, 0.50, 0.75, 1.0])

    def __post_init__(self):
        """Initialize section arrays from legacy parameters if not provided."""
        if self.section_draft is None:
            # Interpolate from camber_foot to camber_head
            self.section_draft = [
                self.camber_foot + (self.camber_head - self.camber_foot) * h
                for h in self.section_heights
            ]
        if self.section_draft_position is None:
            # Use constant draft_position for all sections
            self.section_draft_position = [self.draft_position] * len(self.section_heights)

    # Roach (leech curve)
    # Roach tweak (additive offset relative to rule-driven spline, 0.0 = rule max)
    roach: float = 0.0

    # Battens (visual only)
    batten_positions: List[float] = field(default_factory=lambda: [0.25, 0.50, 0.75])

    # Mast positioning
    mast_vertical_offset: float = 0.0  # mm (for slot optimization)


@dataclass
class JibParameters:
    """Dataclass for jib parameters."""

    # Dimensions in mm (SCIRA limits in comments)
    # Dimensions in mm (SCIRA limits in comments)
    luff_length: float = 4110.0      # max 4115
    leech_length: float = 3800.0     # Realistic
    foot_length: float = 1956.0      # max 1956 (2025 Limit)

    # Shape parameters (legacy - used if section_* not provided)
    camber_foot: float = 0.12        # Slightly fuller than main
    camber_head: float = 0.08
    draft_position: float = 0.35     # Forward draft for pointing
    max_twist: float = 8.0           # Less twist than main

    # Per-section draft control (4 sections: Foot, 33%, 67%, Head)
    # Draft (camber depth) as fraction of chord at each section
    # If None, will be interpolated from camber_foot/camber_head
    section_draft: Optional[List[float]] = None
    # Draft position (max camber location) as fraction of chord at each section
    # If None, will use draft_position for all sections
    section_draft_position: Optional[List[float]] = None
    # Heights of the 4 control sections (0=foot, 1=head)
    section_heights: List[float] = field(default_factory=lambda: [0.0, 0.33, 0.67, 1.0])

    def __post_init__(self):
        """Initialize section arrays from legacy parameters if not provided."""
        if self.section_draft is None:
            # Interpolate from camber_foot to camber_head
            self.section_draft = [
                self.camber_foot + (self.camber_head - self.camber_foot) * h
                for h in self.section_heights
            ]
        if self.section_draft_position is None:
            # Use constant draft_position for all sections
            self.section_draft_position = [self.draft_position] * len(self.section_heights)

    # Leech hollow (negative roach)
    # Leech hollow (additive offset relative to rule-driven spline, 0.0 = rule max)
    leech_hollow: float = 0.0


@dataclass
class RigParameters:
    """
    Rig positioning parameters per SCIRA 2025.

    COORDINATE SYSTEM:
    - Origin: MDP (Mast Datum Point) at deck level where mast intersects sheer
    - X: Longitudinal (+aft, -forward toward bow)
    - Y: Transverse (+starboard, -port)
    - Z: Vertical (+up from deck)

    SCIRA REFERENCE POINTS:
    - MDP: (0, 0, 0) - deck level at mast
    - Bow stemhead: (-1850, 0, 450) - forestay deck attachment
    - Hound: (0, 0, 4500) - forestay mast attachment (without rake)
    - Upper black band: Z = 6112mm max from MDP
    - Lower black band: Z = 1000mm typical (min 410mm from MDP)
    """
    mast_rake: float = 0.0                # Degrees aft from vertical
    # MDP is the origin at deck level - all measurements reference this point
    mast_deck_pivot: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    mast_length: float = 6500.0           # mm - typical mast length
    mast_diameter: float = 75.0           # mm - standard aluminum section
    # Forestay deck point: bow stemhead fitting
    # X: -1850mm (forward of MDP: MAST_FROM_BOW - FORESTAY_FROM_BOW)
    # Z: 450mm (bow sheer height - higher than mast due to sheer curve)
    forestay_deck_point: Tuple[float, float, float] = (-1850.0, 0.0, 450.0)
    # Hound position (forestay attachment on mast) - height from MDP
    forestay_mast_height: float = 4500.0  # mm - standard hound position
    # Black bands per SCIRA Rule 6
    # Lower band: typical racing position (min 410mm per rules)
    lower_band_height: float = 1000.0     # mm from MDP
    # Upper band: SCIRA max 6112mm from MDP
    upper_band_height: float = 6112.0     # mm from MDP (5112mm gap)
    # Part of the mast below the deck level (origin)
    mast_step_height: float = -150.0      # mm below MDP

    def __post_init__(self):
        """Sanitize coordinate inputs to prevent stale state issues."""
        # Force Jib to bow stemhead if X is near zero (likely uninitialized)
        if abs(self.forestay_deck_point[0]) < 1.0:
            self.forestay_deck_point = (-1850.0, 0.0, 450.0)


class Rig:
    """Coordinated rig system with mast rake rotation affecting both sails."""

    def __init__(self, params: RigParameters,
                 mainsail: Optional['SailLoft'] = None,
                 jib: Optional['JibLoft'] = None):
        self.params = params
        self.mainsail = mainsail
        self.jib = jib
        self._rotation_matrix: Optional[np.ndarray] = None

    def get_rake_rotation_matrix(self) -> np.ndarray:
        """Get 3x3 rotation matrix for mast rake (rotation about Y-axis)."""
        if self._rotation_matrix is not None and self.params.mast_rake == self._cached_rake:
            return self._rotation_matrix

        rake_rad = np.radians(self.params.mast_rake)
        # Rotation about Y-axis (rake in X-Z plane, positive = aft)
        self._rotation_matrix = np.array([
            [np.cos(rake_rad),  0, np.sin(rake_rad)],
            [0,                 1, 0               ],
            [-np.sin(rake_rad), 0, np.cos(rake_rad)]
        ])
        self._cached_rake = self.params.mast_rake
        return self._rotation_matrix

    _cached_rake: float = 0.0

    def apply_rake(self, point: np.ndarray) -> np.ndarray:
        """Transform a single point with rake rotation, pivoting at deck."""
        pivot = np.array(self.params.mast_deck_pivot)
        p_centered = point - pivot
        R = self.get_rake_rotation_matrix()
        return R @ p_centered + pivot

    def get_mast_centerline(self, num_points: int = 50) -> np.ndarray:
        """Return Nx3 array of mast centerline points with rake applied."""
        pivot = np.array(self.params.mast_deck_pivot)
        # Mast goes from the bilge (step) to masthead
        heights = np.linspace(self.params.mast_step_height, self.params.mast_length, num_points)

        points = []
        for h in heights:
            # Point in local coords (mast straight up from pivot)
            local_pt = np.array([0.0, 0.0, h])
            # Apply rake rotation
            global_pt = self.apply_rake(local_pt + pivot)
            points.append(global_pt)

        return np.array(points)

    def get_forestay_line(self) -> np.ndarray:
        """Return 2x3 array: [deck_point, mast_attachment_point]."""
        deck_pt = np.array(self.params.forestay_deck_point)

        # Mast attachment point at forestay_mast_height, with rake applied
        local_attach = np.array([0.0, 0.0, self.params.forestay_mast_height])
        pivot = np.array(self.params.mast_deck_pivot)
        attach_pt = self.apply_rake(local_attach + pivot)

        return np.array([deck_pt, attach_pt])

    def get_black_band_positions(self) -> Tuple[np.ndarray, np.ndarray]:
        """Return (upper_band_center, lower_band_center) positions with rake."""
        pivot = np.array(self.params.mast_deck_pivot)

        upper_local = np.array([0.0, 0.0, self.params.upper_band_height])
        lower_local = np.array([0.0, 0.0, self.params.lower_band_height])

        upper_global = self.apply_rake(upper_local + pivot)
        lower_global = self.apply_rake(lower_local + pivot)

        return upper_global, lower_global

    def get_black_band_rings(self, num_points: int = 36) -> Tuple[np.ndarray, np.ndarray]:
        """Return (upper_ring, lower_ring) as Nx3 arrays representing circles."""
        upper_center, lower_center = self.get_black_band_positions()
        radius = self.params.mast_diameter / 2.0

        # Create circles perpendicular to mast direction
        angles = np.linspace(0, 2 * np.pi, num_points)

        # Mast direction after rake
        mast_dir = self.apply_rake(np.array([0, 0, 1]) + np.array(self.params.mast_deck_pivot)) - np.array(self.params.mast_deck_pivot)
        mast_dir = mast_dir / np.linalg.norm(mast_dir)

        # Find perpendicular vectors
        if abs(mast_dir[0]) < 0.9:
            perp1 = np.cross(mast_dir, np.array([1, 0, 0]))
        else:
            perp1 = np.cross(mast_dir, np.array([0, 1, 0]))
        perp1 = perp1 / np.linalg.norm(perp1)
        perp2 = np.cross(mast_dir, perp1)

        upper_ring = []
        lower_ring = []
        for angle in angles:
            offset = radius * (np.cos(angle) * perp1 + np.sin(angle) * perp2)
            upper_ring.append(upper_center + offset)
            lower_ring.append(lower_center + offset)

        return np.array(upper_ring), np.array(lower_ring)

    def get_head_position_3d(self) -> np.ndarray:
        """Return the 3D position of mainsail head after rake."""
        if self.mainsail is None:
            return np.array([0.0, 0.0, self.params.upper_band_height])

        # Head is at tack + luff_length
        tack_height = self.params.lower_band_height + self.mainsail.params.mast_vertical_offset
        head_height = tack_height + self.mainsail.params.luff_length
        
        local_head = np.array([0.0, 0.0, head_height])
        pivot = np.array(self.params.mast_deck_pivot)
        return self.apply_rake(local_head + pivot)

    def get_tack_position_3d(self) -> np.ndarray:
        """Return the 3D position of mainsail tack after rake."""
        if self.mainsail is None:
            return np.array([0.0, 0.0, self.params.lower_band_height])

        # Tack is at lower band + offset
        tack_height = self.params.lower_band_height + self.mainsail.params.mast_vertical_offset
        
        local_tack = np.array([0.0, 0.0, tack_height])
        pivot = np.array(self.params.mast_deck_pivot)
        return self.apply_rake(local_tack + pivot)

    def get_sail_markers(self) -> dict:
        """
        Get 3D coordinates for sail measurement marks (marcas de los sables).
        
        These points are used to visually verify SCIRA girth measurements.
        """
        markers = {'mainsail': [], 'jib': []}
        
        if self.mainsail:
            tack_pos = self.get_tack_position_3d()
            head_pos = self.get_head_position_3d()
            
            # Girth heights from foot: MGL(0.25), MGM(0.50), MGU(0.75)
            h_points = [0.25, 0.50, 0.75]
            X, Y, Z = self.transform_sail_to_global(self.mainsail)
            
            for h in h_points:
                # Find the section at this height
                idx = int(h * (X.shape[0] - 1))
                # Leech point is the last point in the section
                pos = np.array([X[idx, -1], Y[idx, -1], Z[idx, -1]])
                markers['mainsail'].append({
                    'name': f'M{"L" if h<0.4 else "M" if h<0.6 else "U"}',
                    'position': pos.tolist()
                })
        
        return markers

    def transform_sail_to_global(self, sail: 'SailLoft',
                                  is_jib: bool = False,
                                  sheet_angle: float = 0.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Transform sail mesh to global (boat) coordinates.

        For both sails, column 0 of the mesh is the luff (gratil) edge.
        - Mainsail: luff runs along the mast from tack to head
        - Jib: luff is constrained exactly on the forestay
        """
        if is_jib:
            # Jib luff (gratil) is "hanked on" (relingado) to forestay
            return self.get_stay_constrained_jib_mesh(sail, sheet_angle=sheet_angle)
        else:
            # Mainsail luff (gratil) runs along the mast
            # Tack at lower_band + offset, head at tack + luff_length
            tack_pos = tuple(self.get_tack_position_3d())
            head_pos = tuple(self.get_head_position_3d())
            X, Y, Z = sail.get_mesh(tack_pos=tack_pos, head_pos=head_pos, sheet_angle=sheet_angle)
            return X, Y, Z

    def get_stay_constrained_jib_mesh(self, jib: 'JibLoft',
                                       sheet_angle: float = 0.0
                                       ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate jib mesh with luff (gratil) constrained to lie exactly on the forestay.

        RIGID FORESTAY CONSTRAINT (Relingado):
        The jib is "hanked on" to the forestay, meaning:
        1. Tack (amura) MUST be at forestay_deck_point (bow stemhead fitting)
        2. Head (driza) MUST be at luff_length along forestay direction from tack
        3. Luff edge (column 0 of mesh) MUST lie exactly on the forestay line
        4. Sheet rotation MUST occur around the forestay axis, pivoting at tack

        The forestay line runs from:
        - Deck: (-1850, 0, 450) typical - bow stemhead
        - Hound: (0, 0, 4500) typical - mast attachment

        NOTE: Jib head may be BELOW the hound if luff_length < forestay_length.
        This is correct - the jib is hanked on partway up the forestay.
        """
        forestay = self.get_forestay_line()
        tack_pos = forestay[0]  # Bow stemhead: (-1850, 0, 450) typical
        hound_pos = forestay[1]  # Mast hound: (X with rake, 0, 4500)

        forestay_vec = hound_pos - tack_pos
        forestay_length = np.linalg.norm(forestay_vec)
        forestay_unit = forestay_vec / forestay_length

        # Head position: luff_length along forestay from tack
        # (NOT necessarily at hound - jib may be shorter than forestay)
        jib_luff = jib.params.luff_length
        if jib_luff > forestay_length:
            # Clamp to forestay length if jib luff exceeds forestay
            jib_luff = forestay_length
        head_pos = tack_pos + jib_luff * forestay_unit

        # Generate mesh with tack and head on forestay
        # The sheet_angle rotation is applied around luff_unit (=forestay_unit)
        X, Y, Z = jib.get_mesh(tack_pos=tuple(tack_pos), head_pos=tuple(head_pos),
                               sheet_angle=sheet_angle, is_jib=True)

        # CRITICAL: Force luff (gratil) to lie EXACTLY on the forestay
        # Column 0 of mesh = luff edge (where t=0 in section generation)
        # This ensures the jib is properly "hanked on" (relingado) to the forestay
        # with zero lateral deviation from the forestay line.
        stay_vec = head_pos - tack_pos
        num_sections = X.shape[0]
        for i in range(num_sections):
            t = i / (num_sections - 1)
            expected_luff_point = tack_pos + t * stay_vec
            X[i, 0], Y[i, 0], Z[i, 0] = expected_luff_point

        return X, Y, Z

    def get_jib_hound_position(self) -> np.ndarray:
        """Get the hound position (forestay attachment on mast) with rake applied."""
        forestay = self.get_forestay_line()
        return forestay[1]

    def get_jib_tack_position(self) -> np.ndarray:
        """Get the jib tack position (forestay deck attachment)."""
        forestay = self.get_forestay_line()
        return forestay[0]

    def get_forestay_unit_vector(self) -> np.ndarray:
        """Get the unit vector along the forestay (from deck to hound)."""
        forestay = self.get_forestay_line()
        forestay_vec = forestay[1] - forestay[0]
        return forestay_vec / np.linalg.norm(forestay_vec)

    def get_marker_positions(self) -> dict:
        """
        Return all anchor positions for frontend visualization.

        All positions are in boat global coordinates (with rake applied).
        Frontend should only swap Y↔Z for Three.js coordinate system.

        The forestay_unit vector is provided for correct jib rotation axis.
        """
        upper_band, lower_band = self.get_black_band_positions()
        forestay = self.get_forestay_line()
        forestay_unit = self.get_forestay_unit_vector()

        res = {
            'mainsail_tack': self.get_tack_position_3d().tolist(),
            'mainsail_head': self.get_head_position_3d().tolist(),
            'jib_tack': self.get_jib_tack_position().tolist(),
            'jib_head': self.get_jib_hound_position().tolist(),
            'upper_band': upper_band.tolist(),
            'lower_band': lower_band.tolist(),
            # Forestay geometry for jib rotation axis
            'forestay_deck': forestay[0].tolist(),
            'forestay_hound': forestay[1].tolist(),
            'forestay_unit': forestay_unit.tolist(),
        }

        # Add sail markers (marcas de los sables)
        sail_markers = self.get_sail_markers()
        for sail_type, markers in sail_markers.items():
            for m in markers:
                res[f"{sail_type}_{m['name']}"] = m['position']

        return res


class SailLoft:
    """Main lofting engine - generates complete 3D sail surface."""

    def __init__(self, params: MainsailParameters):
        self.params = params
        self.sections: List[SailSection] = []
        self._mesh_cache: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None
        self._chord_interp = None

    def _interpolate_section_value(self, height_ratio: float, values: List[float], heights: List[float]) -> float:
        """Interpolate a value at given height using control section values."""
        return float(np.interp(height_ratio, heights, values))

    def generate_sections(self, num_sections: int = 50) -> None:
        """
        Create horizontal sections from foot to head.

        Uses 50 sections by default for smooth vertical interpolation.
        More sections = better curvature continuity in loft direction.
        """
        self.sections = []
        self._mesh_cache = None
        self._chord_interp = None

        for i in range(num_sections):
            height_ratio = i / (num_sections - 1)
            camber = self._interpolate_camber(height_ratio)
            draft_pos = self._interpolate_draft_position(height_ratio)
            chord = self._interpolate_chord(height_ratio)
            twist = self._calculate_twist(height_ratio)

            section = SailSection(
                height=height_ratio,
                chord=chord,
                camber=camber,
                draft_position=draft_pos,
                twist=twist
            )
            section.generate_points()
            self.sections.append(section)

    def _interpolate_camber(self, height_ratio: float) -> float:
        """Interpolate camber (draft) from control sections."""
        return self._interpolate_section_value(
            height_ratio,
            self.params.section_draft,
            self.params.section_heights
        )

    def _interpolate_draft_position(self, height_ratio: float) -> float:
        """Interpolate draft position from control sections."""
        return self._interpolate_section_value(
            height_ratio,
            self.params.section_draft_position,
            self.params.section_heights
        )

    def _interpolate_chord(self, height_ratio: float) -> float:
        """Calculate chord width using Rule-Driven Spline with Girth Compensation (2025)."""
        if self._chord_interp is None:
            # Official SCIRA 2025 Girth Targets (Rule 11)
            # h: 0.0 (foot), 0.25 (MGL), 0.50 (MGM), 0.75 (MGU), 1.0 (MGT - headboard)
            h_points = np.array([0.0, 0.25, 0.50, 0.75, 1.0])
            g_targets = np.array([
                self.params.foot_length,
                2400.0,  # MGL (Official 2025 - CORRECTED from 2238)
                1800.0,  # MGM (Official 2025 - CORRECTED from 1755)
                1035.0,  # MGU (Official 2025 - CORRECTED from 1067)
                185.0    # MGT (Official 2025)
            ])
            
            # Girth Compensation: Solve for Chord = Girth / (1 + 2.66 * camber^2)
            # Higher camber requires narrower chord to stay within surface-area limits.
            w_points = []
            for i, h in enumerate(h_points):
                camber = self._interpolate_camber(h)
                compensation = 1.0 + 2.66 * (camber**2)
                w_points.append(g_targets[i] / compensation)
                
            self._chord_interp = PchipInterpolator(h_points, np.array(w_points))
        
        base_chord = float(self._chord_interp(height_ratio))
        
        # Add roach tweak if any (additive parabolic offset)
        roach_mm = self.params.roach * self.params.foot_length * 4 * height_ratio * (1 - height_ratio)
        return max(50.0, base_chord + roach_mm)

    def _calculate_twist(self, height_ratio: float) -> float:
        """Calculate twist at given height."""
        return self.params.max_twist * height_ratio

    def apply_twist_distribution(self, twist_type: str = 'linear') -> None:
        """Apply twist distribution."""
        for section in self.sections:
            h = section.height
            if twist_type == 'linear':
                twist = self.params.max_twist * h
            elif twist_type == 'helical':
                twist = self.params.max_twist * (1 - np.cos(h * np.pi / 2))
            elif twist_type == 'quadratic':
                twist = self.params.max_twist * (h ** 1.5)
            else:
                twist = self.params.max_twist * h

            section.twist = twist
            section.generate_points()

        self._mesh_cache = None

    def interpolate_surface(self, g2_continuity: bool = True,
                              output_resolution: Tuple[int, int] = (60, 120)) -> np.ndarray:
        """
        Loft sections into surface with G2 (curvature) continuity.

        Uses bicubic B-spline interpolation with smoothing factor for
        optimal curvature continuity across the entire sail surface.

        Args:
            g2_continuity: If True, applies bicubic smoothing spline
            output_resolution: (sections, points_per_section) for output mesh

        Returns:
            3D array of shape (v_res, u_res, 3) with [X, Y, Z] coordinates
        """
        if not self.sections:
            self.generate_sections()

        all_points = []
        for section in self.sections:
            z_pos = section.height * self.params.luff_length
            points_3d = section.get_3d_points(z_pos)
            all_points.append(points_3d)

        raw_surface = np.array(all_points)

        if not g2_continuity:
            return raw_surface

        num_sections, num_points, _ = raw_surface.shape
        v_params = np.array([s.height for s in self.sections])
        u_params = np.linspace(0, 1, num_points)

        X_raw = raw_surface[:, :, 0]
        Y_raw = raw_surface[:, :, 1]
        Z_raw = raw_surface[:, :, 2]

        # Exact interpolation (s=0) - no smoothing to avoid oscillations
        spline_X = RectBivariateSpline(v_params, u_params, X_raw, kx=3, ky=3, s=0)
        spline_Y = RectBivariateSpline(v_params, u_params, Y_raw, kx=3, ky=3, s=0)
        spline_Z = RectBivariateSpline(v_params, u_params, Z_raw, kx=3, ky=3, s=0)

        v_out = np.linspace(0, 1, output_resolution[0])
        u_out = np.linspace(0, 1, output_resolution[1])

        X_smooth = spline_X(v_out, u_out)
        Y_smooth = spline_Y(v_out, u_out)
        Z_smooth = spline_Z(v_out, u_out)

        return np.stack([X_smooth, Y_smooth, Z_smooth], axis=-1)

    def get_mesh(self, tack_pos: Tuple[float, float, float] = (0, 0, 0),
                 head_pos: Optional[Tuple[float, float, float]] = None,
                 sheet_angle: float = 0.0,
                 is_jib: bool = False) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Return X, Y, Z arrays with STABLE 3D basis matrix.
        
        Args:
            tack_pos: (x, y, z) of the luff base
            head_pos: (x, y, z) of the luff top.
            sheet_angle: Rotation around luff (degrees)
            is_jib: If True, forces horizontal chord orientation.
        """
        if not self.sections:
            self.generate_sections()

        if head_pos is None:
            head_pos = (tack_pos[0], tack_pos[1], tack_pos[2] + self.params.luff_length)

        tack = np.array(tack_pos)
        head = np.array(head_pos)
        luff_vec = head - tack
        luff_len_actual = np.linalg.norm(luff_vec)
        luff_unit = luff_vec / luff_len_actual

        # Build BASIS matrix locked to AFT (+X) direction
        # Maps Local Z -> Luff Unit (This is the "stay" or "mast" axis)
        # Maps Local X -> Chord direction (Aft projected onto sail plane)
        # Maps Local Y -> Camber direction (Cross product)
        
        aft_dir = np.array([1, 0, 0])
        
        # Chord direction: project AFT onto plane normal to luff
        # This defines the "0 twist" orientation relative to the boat
        chord_dir = aft_dir - luff_unit * np.dot(aft_dir, luff_unit)
        chord_len = np.linalg.norm(chord_dir)
        
        if chord_len < 0.001:
            # Fallback if luff is exactly horizontal/aft
            chord_dir = np.array([0, 0, -1])
            chord_dir = chord_dir - luff_unit * np.dot(chord_dir, luff_unit)
            chord_dir = chord_dir / np.linalg.norm(chord_dir)
        else:
            chord_dir = chord_dir / chord_len

        # NORMAL/CAMBER direction
        camber_dir = np.cross(luff_unit, chord_dir)
        camber_dir = camber_dir / np.linalg.norm(camber_dir)

        # NEW: For Jib (foque), force horizontal chord so the clew (puño de escota) 
        # stays at deck level (Z=150) rather than plunging underwater.
        if is_jib:
            # Project chord_dir onto the horizontal XY plane (boat coordinates)
            # Boat Z is height.
            chord_h = np.array([chord_dir[0], chord_dir[1], 0.0])
            h_len = np.linalg.norm(chord_h)
            if h_len > 0.001:
                chord_dir = chord_h / h_len
            else:
                # Fallback to straight aft
                chord_dir = np.array([1.0, 0.0, 0.0])
            
            # Recalculate camber_dir to maintain orthogonality
            camber_dir = np.cross(luff_unit, chord_dir)
            camber_dir = camber_dir / np.linalg.norm(camber_dir)

        # Basis columns mapping (X, Y, Z)local to (X, Y, Z)global
        rot_matrix = np.column_stack([chord_dir, camber_dir, luff_unit])

        # Sheeting rotation around luff axis
        sheet_rad = np.radians(sheet_angle)
        cos_s, sin_s = np.cos(sheet_rad), np.sin(sheet_rad)
        ux, uy, uz = luff_unit
        sheet_rot = np.array([
            [cos_s + ux**2*(1-cos_s), ux*uy*(1-cos_s) - uz*sin_s, ux*uz*(1-cos_s) + uy*sin_s],
            [uy*ux*(1-cos_s) + uz*sin_s, cos_s + uy**2*(1-cos_s), uy*uz*(1-cos_s) - ux*sin_s],
            [uz*ux*(1-cos_s) - uy*sin_s, uz*uy*(1-cos_s) + ux*sin_s, cos_s + uz**2*(1-cos_s)]
        ])

        total_points = []
        for section in self.sections:
            local_pts = section.points
            z_local = section.height * self.params.luff_length
            
            twist_rad = np.radians(section.twist)
            cos_t, sin_t = np.cos(twist_rad), np.sin(twist_rad)
            x_t = local_pts[:, 0] * cos_t - local_pts[:, 1] * sin_t
            y_t = local_pts[:, 0] * sin_t + local_pts[:, 1] * cos_t
            
            points_3d_local = np.column_stack([x_t, y_t, np.full_like(x_t, z_local)])
            
            # transform -> sheet -> translate
            points_rig = points_3d_local @ rot_matrix.T
            points_sheeted = points_rig @ sheet_rot.T
            total_points.append(points_sheeted + tack)

        res = np.array(total_points)
        return res[:, :, 0], res[:, :, 1], res[:, :, 2]

    def get_luff_curve(self) -> np.ndarray:
        """Get the luff edge coordinates."""
        if not self.sections:
            self.generate_sections()

        luff_points = []
        for section in self.sections:
            z_pos = section.height * self.params.luff_length
            points_3d = section.get_3d_points(z_pos)
            luff_points.append(points_3d[0])  # First point is at luff

        return np.array(luff_points)

    def get_leech_curve(self) -> np.ndarray:
        """Get the leech edge coordinates."""
        if not self.sections:
            self.generate_sections()

        leech_points = []
        for section in self.sections:
            z_pos = section.height * self.params.luff_length
            points_3d = section.get_3d_points(z_pos)
            leech_points.append(points_3d[-1])  # Last point is at leech

        return np.array(leech_points)

    def get_girth_at_height(self, height_ratio: float) -> float:
        """
        Calculate girth (arc length along sail surface) at given height ratio.

        Per SCIRA Rule 11, girth is measured along the sail surface (arc length),
        not as a straight chord line. This is critical for legal certification.
        """
        # Find or interpolate section at this height
        if not self.sections:
            self.generate_sections()

        # Find closest section
        closest_section = min(self.sections, key=lambda s: abs(s.height - height_ratio))

        # Girth is measured along the sail surface (arc length)
        if closest_section.points is None:
            closest_section.generate_points()

        # Calculate arc length using numerical integration
        # Arc length = sum of euclidean distances between consecutive points
        pts = closest_section.points
        diffs = np.diff(pts, axis=0)
        arc_length = np.sum(np.sqrt(np.sum(diffs**2, axis=1)))

        return arc_length


class JibLoft(SailLoft):
    """Jib-specific lofting - triangular planform."""

    def __init__(self, params: JibParameters):
        self.params = params
        self.sections: List[SailSection] = []
        self._mesh_cache = None
        self._chord_interp = None

    def generate_sections(self, num_sections: int = 50) -> None:
        """
        Create sections with decreasing chord toward head.

        Uses 50 sections for smooth vertical loft continuity.
        Jib has more aggressive taper than mainsail.
        """
        self.sections = []
        self._mesh_cache = None
        self._chord_interp = None

        for i in range(num_sections):
            height_ratio = i / (num_sections - 1)

            # Jib has more aggressive taper than mainsail
            camber = self._interpolate_camber(height_ratio)
            draft_pos = self._interpolate_draft_position(height_ratio)
            chord = self._interpolate_chord(height_ratio)
            twist = self._calculate_twist(height_ratio)

            section = SailSection(
                height=height_ratio,
                chord=chord,
                camber=camber,
                draft_position=draft_pos,
                twist=twist
            )
            section.generate_points()
            self.sections.append(section)

    def _interpolate_camber(self, height_ratio: float) -> float:
        """Interpolate camber (draft) from control sections."""
        return self._interpolate_section_value(
            height_ratio,
            self.params.section_draft,
            self.params.section_heights
        )

    def _interpolate_draft_position(self, height_ratio: float) -> float:
        """Interpolate draft position from control sections."""
        return self._interpolate_section_value(
            height_ratio,
            self.params.section_draft_position,
            self.params.section_heights
        )

    def _interpolate_chord(self, height_ratio: float) -> float:
        """Calculate chord width using Rule-Driven Spline (SCIRA Jib Girths)."""
        if self._chord_interp is None:
            # Official SCIRA Jib Girths (Approx quarter points)
            # mid-height (h=0.5): 1035mm max
            # 3/4 height (h=0.75): 650mm approx
            h_points = np.array([0.0, 0.50, 0.75, 1.0])
            g_targets = np.array([
                self.params.foot_length,
                1035.0,  # JGM
                650.0,   # JGU (approx)
                50.0     # Head
            ])
            
            w_points = []
            for i, h in enumerate(h_points):
                camber = self._interpolate_camber(h)
                compensation = 1.0 + 2.66 * (camber**2)
                w_points.append(g_targets[i] / compensation)
                
            self._chord_interp = PchipInterpolator(h_points, np.array(w_points))
            
        base_chord = float(self._chord_interp(height_ratio))
        
        # Add hollow tweak if any (negative parabolic offset)
        hollow_mm = -self.params.leech_hollow * self.params.foot_length * 4 * height_ratio * (1 - height_ratio)
        return max(20.0, base_chord + hollow_mm)

    def _calculate_twist(self, height_ratio: float) -> float:
        """Calculate jib twist - less than mainsail."""
        return self.params.max_twist * height_ratio


    def get_leech_curve(self) -> np.ndarray:
        """Calculate jib leech for slot analysis."""
        if not self.sections:
            self.generate_sections()

        leech_points = []
        for section in self.sections:
            z_pos = section.height * self.params.luff_length
            points_3d = section.get_3d_points(z_pos)
            leech_points.append(points_3d[-1])

        return np.array(leech_points)


@dataclass
class SnipeHullParameters:
    """Snipe hull dimensions per SCIRA specifications."""
    loa: float = 4720.0              # mm - Length Overall (15'6")
    beam: float = 1520.0             # mm - Maximum beam (5'0")
    freeboard_bow: float = 450.0     # mm - Freeboard at bow
    freeboard_stern: float = 350.0   # mm - Freeboard at stern
    freeboard_mid: float = 300.0     # mm - Freeboard at midships
    draft: float = 150.0             # mm - Draft (centerboard up)
    mast_from_bow: float = 1900.0    # mm - Mast position from bow
    chine_angle: float = 15.0        # degrees - Hard chine deadrise angle
    transom_width: float = 800.0     # mm - Transom width at waterline


class SnipeHull:
    """
    Simplified 3D hull geometry for Snipe class.

    Generates a hard-chine hull surface based on SCIRA dimensions.
    Useful for CFD context and visualization.

    Coordinate system (relative to mast position at origin):
    - X: longitudinal (negative = bow, positive = stern)
    - Y: transverse (port/starboard)
    - Z: vertical (positive = up from waterline)
    """

    def __init__(self, params: Optional[SnipeHullParameters] = None,
                 mast_position: Tuple[float, float, float] = (0.0, 0.0, 0.0)):
        self.params = params if params else SnipeHullParameters()
        self.mast_position = np.array(mast_position)
        self._mesh_cache: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None

    def _get_section_profile(self, x_position: float) -> Tuple[np.ndarray, np.ndarray]:
        """
        Get hull cross-section at given longitudinal position.

        Args:
            x_position: Distance from bow (0 = bow, LOA = stern)

        Returns:
            (y_coords, z_coords) for half-section (starboard side)
        """
        p = self.params
        t = x_position / p.loa  # Normalized position (0-1)

        # Calculate beam at this station
        if t < 0.1:
            # Bow section - narrow, V-shaped
            beam_ratio = 0.2 + 0.8 * (t / 0.1)
        elif t > 0.85:
            # Stern section - narrowing to transom
            beam_ratio = 1.0 - 0.6 * ((t - 0.85) / 0.15)
        else:
            # Mid section - full beam with slight shape
            beam_ratio = 0.9 + 0.1 * np.sin(np.pi * (t - 0.1) / 0.75)

        half_beam = (p.beam / 2) * beam_ratio

        # Calculate freeboard at this station (interpolate)
        if t < 0.4:
            freeboard = p.freeboard_bow - (p.freeboard_bow - p.freeboard_mid) * (t / 0.4)
        else:
            freeboard = p.freeboard_mid - (p.freeboard_mid - p.freeboard_stern) * ((t - 0.4) / 0.6)

        # Hard-chine section: flat bottom with angled sides
        chine_rad = np.radians(p.chine_angle)

        # Section points: centerline -> chine -> sheer
        # Bottom (flat)
        chine_y = half_beam * 0.7  # Chine at 70% of beam
        chine_z = -p.draft * (1 - t * 0.3)  # Draft decreases toward stern

        # Build section profile
        y_coords = np.array([0.0, chine_y, half_beam])
        z_coords = np.array([chine_z, chine_z + chine_y * np.tan(chine_rad), freeboard])

        return y_coords, z_coords

    def get_mesh(self, num_sections: int = 20,
                 num_points_per_section: int = 10) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate 3D hull mesh.

        Args:
            num_sections: Number of longitudinal sections
            num_points_per_section: Points per half-section

        Returns:
            (X, Y, Z) arrays for Plotly surface plot
        """
        if self._mesh_cache is not None:
            return self._mesh_cache

        p = self.params

        # Generate sections from bow to stern
        x_positions = np.linspace(0, p.loa, num_sections)

        all_X = []
        all_Y = []
        all_Z = []

        for x_pos in x_positions:
            y_section, z_section = self._get_section_profile(x_pos)

            # Interpolate to get smooth section
            t_interp = np.linspace(0, 1, num_points_per_section)
            y_interp = np.interp(t_interp, np.linspace(0, 1, len(y_section)), y_section)
            z_interp = np.interp(t_interp, np.linspace(0, 1, len(z_section)), z_section)

            # Create full section (both sides)
            y_full = np.concatenate([-y_interp[::-1][:-1], y_interp])
            z_full = np.concatenate([z_interp[::-1][:-1], z_interp])

            # X coordinate (convert to mast-relative coords)
            x_global = x_pos - p.mast_from_bow + self.mast_position[0]
            x_array = np.full_like(y_full, x_global)

            all_X.append(x_array)
            all_Y.append(y_full + self.mast_position[1])
            all_Z.append(z_full + self.mast_position[2])

        X = np.array(all_X)
        Y = np.array(all_Y)
        Z = np.array(all_Z)

        self._mesh_cache = (X, Y, Z)
        return X, Y, Z

    def get_waterline(self, z_level: float = 0.0, num_points: int = 50) -> np.ndarray:
        """
        Get hull waterline at given height.

        Args:
            z_level: Height above baseline (0 = waterline)
            num_points: Number of points along waterline

        Returns:
            Nx3 array of (x, y, z) points forming waterline curve
        """
        p = self.params
        x_positions = np.linspace(0, p.loa, num_points)

        waterline_points = []
        for x_pos in x_positions:
            y_section, z_section = self._get_section_profile(x_pos)

            # Find beam at this z_level by interpolation
            if z_level >= z_section[-1]:
                # Above deck
                half_beam = y_section[-1]
            elif z_level <= z_section[0]:
                # Below hull
                half_beam = 0.0
            else:
                # Interpolate
                half_beam = np.interp(z_level, z_section, y_section)

            x_global = x_pos - p.mast_from_bow + self.mast_position[0]

            # Add both port and starboard points
            if half_beam > 0:
                waterline_points.append([x_global, half_beam, z_level])

        # Create closed loop (starboard -> bow -> port -> stern)
        starboard = np.array(waterline_points)
        port = starboard.copy()
        port[:, 1] = -port[:, 1]

        waterline = np.vstack([starboard, port[::-1], starboard[0:1]])
        return waterline

    def get_deck_outline(self, num_points: int = 50) -> np.ndarray:
        """Get deck edge outline at sheer line."""
        p = self.params
        x_positions = np.linspace(0, p.loa, num_points)

        deck_points = []
        for x_pos in x_positions:
            y_section, z_section = self._get_section_profile(x_pos)
            x_global = x_pos - p.mast_from_bow + self.mast_position[0]

            # Sheer point is the outermost, highest point
            deck_points.append([x_global, y_section[-1], z_section[-1]])

        # Create closed loop
        starboard = np.array(deck_points)
        port = starboard.copy()
        port[:, 1] = -port[:, 1]

        outline = np.vstack([starboard, port[::-1], starboard[0:1]])
        return outline

    def get_anchor_points(self) -> dict:
        """
        Get key anchor points for rig attachment.

        Returns:
            Dictionary with named anchor positions:
            - 'mast_step': Mast step position on deck
            - 'forestay_deck': Forestay attachment at bow
            - 'chainplate_port': Port chainplate position
            - 'chainplate_stbd': Starboard chainplate position
        """
        p = self.params

        # Mast step at deck level
        mast_step = self.mast_position + np.array([0, 0, p.freeboard_mid])

        # Forestay at bow, slightly below sheer
        bow_x = -p.mast_from_bow + self.mast_position[0]
        forestay_deck = np.array([bow_x, 0, p.freeboard_bow * 0.9])

        # Chainplates: approximately 200mm aft of mast, at sheer
        chainplate_x = self.mast_position[0] + 200
        chainplate_y = p.beam / 2 * 0.95
        chainplate_z = p.freeboard_mid

        return {
            'mast_step': mast_step,
            'forestay_deck': forestay_deck,
            'chainplate_port': np.array([chainplate_x, -chainplate_y, chainplate_z]),
            'chainplate_stbd': np.array([chainplate_x, chainplate_y, chainplate_z]),
        }


def create_section_curve(camber: float, draft_pos: float, chord: float,
                         num_points: int = 50) -> np.ndarray:
    """
    Generate single section using cubic B-spline.

    Args:
        camber: Max depth as fraction of chord
        draft_pos: Position of max camber (0-1)
        chord: Section width in mm
        num_points: Number of interpolation points

    Returns:
        Array of (x, y) points defining the section curve
    """
    # Define control points for B-spline
    # 5 control points for smooth cubic spline
    ctrl_x = np.array([0, draft_pos * 0.5, draft_pos, (1 + draft_pos) * 0.5, 1]) * chord
    ctrl_y = np.array([0, camber * 0.6, camber, camber * 0.4, 0]) * chord

    # Create B-spline
    t = np.linspace(0, 1, num_points)

    # Use scipy splprep for smooth interpolation
    tck, u = splprep([ctrl_x, ctrl_y], s=0, k=3)
    points = splev(t, tck)

    return np.column_stack([points[0], points[1]])


def calculate_twist(height_ratio: float, max_twist: float,
                   distribution: str = 'linear') -> float:
    """
    Calculate twist angle at given height.

    Args:
        height_ratio: Position from foot (0) to head (1)
        max_twist: Maximum twist angle in degrees
        distribution: 'linear', 'helical', or 'quadratic'

    Returns:
        Twist angle in degrees
    """
    if distribution == 'linear':
        return max_twist * height_ratio
    elif distribution == 'helical':
        return max_twist * (1 - np.cos(height_ratio * np.pi / 2))
    elif distribution == 'quadratic':
        return max_twist * (height_ratio ** 1.5)
    else:
        return max_twist * height_ratio
