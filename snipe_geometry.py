"""
Snipe Sail Studio - Geometric Engine

B-Spline based sail surface generation with broadseaming simulation.
Implements North Sails-style lofting for CFD-ready geometry.
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import numpy as np
from scipy.interpolate import splprep, splev, BSpline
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

    def generate_points(self, num_points: int = 50) -> np.ndarray:
        """Generate section curve using cubic B-spline."""
        # Parametric position along chord (0 = luff, 1 = leech)
        t = np.linspace(0, 1, num_points)

        # Create airfoil-like camber curve using NACA-style formulation
        # Modified for sail cross-sections
        x = t * self.chord

        # Camber distribution - peak at draft_position
        # Using a polynomial that peaks at draft_position
        m = self.camber * self.chord  # Maximum camber height
        p = self.draft_position        # Position of max camber

        # Compute camber line using piecewise function
        y = np.zeros_like(t)

        # Forward of max camber
        mask_fwd = t <= p
        if p > 0:
            y[mask_fwd] = m * (2 * p * t[mask_fwd] - t[mask_fwd]**2) / (p**2)

        # Aft of max camber
        mask_aft = t > p
        if p < 1:
            y[mask_aft] = m * ((1 - 2*p) + 2*p*t[mask_aft] - t[mask_aft]**2) / ((1-p)**2)

        # Stack as 2D points (x, y) in section local coordinates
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

    # Dimensions in mm (SCIRA limits in comments)
    luff_length: float = 6400.0      # max 6477
    foot_length: float = 2700.0      # max 2743
    leech_length: float = 7000.0     # max 7010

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
    roach: float = 0.05              # 5% of leech length

    # Battens (visual only)
    batten_positions: List[float] = field(default_factory=lambda: [0.25, 0.50, 0.75])

    # Mast positioning
    mast_vertical_offset: float = 0.0  # mm (for slot optimization)


@dataclass
class JibParameters:
    """Dataclass for jib parameters."""

    # Dimensions in mm (SCIRA limits in comments)
    luff_length: float = 4100.0      # max 4115
    leech_length: float = 3950.0     # max 3962
    foot_length: float = 1800.0      # max 1829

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
    leech_hollow: float = 0.02       # 2% hollow


@dataclass
class RigParameters:
    """Rig positioning parameters per SCIRA 2025."""
    mast_rake: float = 0.0                # Degrees aft from vertical
    mast_deck_pivot: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    mast_length: float = 6500.0           # mm
    mast_diameter: float = 75.0           # mm
    # Forestay deck point: positioned at bow (LOA=4720, mast from bow=1900, so bow is -1900mm from mast)
    # Adding small offset for stemhead fitting: ~-1850mm
    forestay_deck_point: Tuple[float, float, float] = (-1850.0, 0.0, 0.0)
    # Hound position (forestay attachment on mast) per SCIRA Rule 6 typical setup
    # Jib luff max = 4115mm, forestay angle ~8-10 deg from vertical
    # Hound height: sqrt(4115^2 - 1850^2) ≈ 3675mm - but actual SCIRA hound is ~4500mm
    forestay_mast_height: float = 4500.0  # mm - hound position from MDP
    upper_band_height: float = 6112.0     # SCIRA max from MDP
    lower_band_height: float = 1000.0     # Derived: 6112 - 5112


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
        # Mast goes from deck (pivot) to masthead
        heights = np.linspace(0, self.params.mast_length, num_points)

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

        # Head is at upper band height (or offset below)
        head_height = self.params.upper_band_height
        local_head = np.array([0.0, 0.0, head_height])
        pivot = np.array(self.params.mast_deck_pivot)
        return self.apply_rake(local_head + pivot)

    def get_tack_position_3d(self) -> np.ndarray:
        """Return the 3D position of mainsail tack after rake."""
        if self.mainsail is None:
            return np.array([0.0, 0.0, self.params.lower_band_height])

        # Tack is at head minus luff length
        head_height = self.params.upper_band_height
        luff_length = self.mainsail.params.luff_length
        tack_height = head_height - luff_length

        local_tack = np.array([0.0, 0.0, tack_height])
        pivot = np.array(self.params.mast_deck_pivot)
        return self.apply_rake(local_tack + pivot)

    def transform_sail_to_global(self, sail: 'SailLoft',
                                  is_jib: bool = False) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Transform sail mesh to global coordinates with rake applied.

        Returns:
            (X, Y, Z) arrays in global coordinates
        """
        if is_jib:
            # Jib attaches at forestay deck point, goes to mast attachment
            forestay = self.get_forestay_line()
            tack_pos = tuple(forestay[0])  # Deck point
            head_pos = tuple(forestay[1])  # Mast attachment
            X, Y, Z = sail.get_mesh(tack_pos=tack_pos, head_pos=head_pos)
        else:
            # Mainsail attaches at tack on mast, goes to head
            tack_pos = tuple(self.get_tack_position_3d())
            head_pos = tuple(self.get_head_position_3d())
            X, Y, Z = sail.get_mesh(tack_pos=tack_pos, head_pos=head_pos)

        return X, Y, Z

    def get_stay_constrained_jib_mesh(self, jib: 'JibLoft',
                                       sheet_angle: float = 0.0
                                       ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate jib mesh with luff edge constrained to lie exactly on the forestay line.

        This ensures geometric accuracy for CFD analysis where the jib luff
        must follow the stay from tack (deck) to head (hound).

        Args:
            jib: JibLoft object to transform
            sheet_angle: Sheet angle in degrees for leech position

        Returns:
            (X, Y, Z) mesh arrays with luff on forestay line
        """
        forestay = self.get_forestay_line()
        tack_pos = forestay[0]  # Deck point
        head_pos = forestay[1]  # Hound (mast attachment)

        # Get the base mesh
        X, Y, Z = jib.get_mesh(tack_pos=tuple(tack_pos), head_pos=tuple(head_pos),
                               sheet_angle=sheet_angle)

        # Calculate forestay vector for constraint verification
        stay_vec = head_pos - tack_pos
        stay_length = np.linalg.norm(stay_vec)
        stay_unit = stay_vec / stay_length

        # Constrain luff points (first column) to lie exactly on forestay
        num_sections = X.shape[0]
        for i in range(num_sections):
            # Calculate expected position along stay for this section
            t = i / (num_sections - 1)  # 0 at tack, 1 at head
            expected_luff_point = tack_pos + t * stay_vec

            # Force the luff point to be on the forestay line
            X[i, 0] = expected_luff_point[0]
            Y[i, 0] = expected_luff_point[1]
            Z[i, 0] = expected_luff_point[2]

        return X, Y, Z

    def get_jib_hound_position(self) -> np.ndarray:
        """Get the hound position (forestay attachment on mast) with rake applied."""
        forestay = self.get_forestay_line()
        return forestay[1]

    def get_jib_tack_position(self) -> np.ndarray:
        """Get the jib tack position (forestay deck attachment)."""
        forestay = self.get_forestay_line()
        return forestay[0]

    def get_anchor_markers(self) -> dict:
        """
        Get all rig anchor point positions for visualization.

        Returns:
            Dictionary with named positions:
            - 'main_head': Mainsail head position
            - 'main_tack': Mainsail tack position
            - 'jib_head': Jib head (hound) position
            - 'jib_tack': Jib tack position
            - 'upper_band': Upper black band center
            - 'lower_band': Lower black band center
        """
        upper_band, lower_band = self.get_black_band_positions()

        return {
            'main_head': self.get_head_position_3d(),
            'main_tack': self.get_tack_position_3d(),
            'jib_head': self.get_jib_hound_position(),
            'jib_tack': self.get_jib_tack_position(),
            'upper_band': upper_band,
            'lower_band': lower_band,
        }


class SailLoft:
    """Main lofting engine - generates complete 3D sail surface."""

    def __init__(self, params: MainsailParameters):
        self.params = params
        self.sections: List[SailSection] = []
        self._mesh_cache: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None

    def _interpolate_section_value(self, height_ratio: float, values: List[float], heights: List[float]) -> float:
        """
        Interpolate a value at given height using control section values.

        Args:
            height_ratio: Height position (0=foot, 1=head)
            values: Values at each control section
            heights: Heights of control sections

        Returns:
            Interpolated value at height_ratio
        """
        # Use numpy interp for smooth interpolation between control points
        return float(np.interp(height_ratio, heights, values))

    def generate_sections(self, num_sections: int = 20) -> None:
        """Create horizontal sections from foot to head."""
        self.sections = []
        self._mesh_cache = None

        for i in range(num_sections):
            height_ratio = i / (num_sections - 1)  # 0 at foot, 1 at head

            # Interpolate parameters using per-section control values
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
        """Calculate chord width at given height."""
        # Mainsail tapers from foot to head
        # Use roach curve for realistic leech shape
        base_taper = 1.0 - 0.9 * height_ratio  # Linear taper to ~10% at head

        # Add roach effect (fuller in middle)
        roach_effect = 4 * self.params.roach * height_ratio * (1 - height_ratio)

        return self.params.foot_length * (base_taper + roach_effect)

    def _calculate_twist(self, height_ratio: float) -> float:
        """Calculate twist at given height."""
        return self.params.max_twist * height_ratio

    def apply_twist_distribution(self, twist_type: str = 'linear') -> None:
        """
        Apply twist distribution: 'linear', 'helical', or 'quadratic'.
        """
        for section in self.sections:
            h = section.height

            if twist_type == 'linear':
                twist = self.params.max_twist * h
            elif twist_type == 'helical':
                # Smoother twist acceleration
                twist = self.params.max_twist * (1 - np.cos(h * np.pi / 2))
            elif twist_type == 'quadratic':
                # More twist at top
                twist = self.params.max_twist * (h ** 1.5)
            else:
                twist = self.params.max_twist * h

            section.twist = twist
            section.generate_points()  # Regenerate with new twist

        self._mesh_cache = None

    def interpolate_surface(self, g2_continuity: bool = True,
                              output_resolution: Tuple[int, int] = (40, 100)) -> np.ndarray:
        """
        Loft sections into surface with smooth G2 continuity interpolation.

        Args:
            g2_continuity: If True, uses RectBivariateSpline for C2/G2 continuity
                          (required for CFD). If False, returns raw stacked sections.
            output_resolution: (num_sections, num_points) for output mesh density.
                              Higher values = smoother CFD mesh.

        Returns:
            (num_sections, num_points, 3) array of 3D points with G2 continuity
        """
        if not self.sections:
            self.generate_sections()

        # Collect all 3D points from sections
        all_points = []
        for section in self.sections:
            z_pos = section.height * self.params.luff_length
            points_3d = section.get_3d_points(z_pos)
            all_points.append(points_3d)

        raw_surface = np.array(all_points)

        if not g2_continuity:
            return raw_surface

        # G2 Lofting using RectBivariateSpline for C2 continuity
        # This ensures smooth curvature transitions critical for CFD convergence
        num_sections, num_points, _ = raw_surface.shape

        # Parametric coordinates: v = vertical (0-1), u = chord (0-1)
        v_params = np.array([s.height for s in self.sections])
        u_params = np.linspace(0, 1, num_points)

        # Create bicubic spline interpolators for X, Y, Z separately
        # kx=3, ky=3 gives cubic splines (C2 continuous)
        X_raw = raw_surface[:, :, 0]
        Y_raw = raw_surface[:, :, 1]
        Z_raw = raw_surface[:, :, 2]

        spline_X = RectBivariateSpline(v_params, u_params, X_raw, kx=3, ky=3, s=0)
        spline_Y = RectBivariateSpline(v_params, u_params, Y_raw, kx=3, ky=3, s=0)
        spline_Z = RectBivariateSpline(v_params, u_params, Z_raw, kx=3, ky=3, s=0)

        # Evaluate on finer grid for smoother output
        v_out = np.linspace(0, 1, output_resolution[0])
        u_out = np.linspace(0, 1, output_resolution[1])

        X_smooth = spline_X(v_out, u_out)
        Y_smooth = spline_Y(v_out, u_out)
        Z_smooth = spline_Z(v_out, u_out)

        # Stack into (sections, points, 3) array
        smooth_surface = np.stack([X_smooth, Y_smooth, Z_smooth], axis=-1)

        return smooth_surface

    def get_mesh(self, tack_pos: Tuple[float, float, float] = (0, 0, 0),
                 head_pos: Optional[Tuple[float, float, float]] = None,
                 sheet_angle: float = 0.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Return X, Y, Z arrays for Plotly surface plot with 3D positioning.

        Args:
            tack_pos: (x, y, z) of the luff base
            head_pos: (x, y, z) of the luff top. If None, uses vertical luff.
            sheet_angle: Rotation of the sail around its luff (degrees)
        """
        if not self.sections:
            self.generate_sections()

        # If head_pos is None, assume vertical luff of luff_length
        if head_pos is None:
            head_pos = (tack_pos[0], tack_pos[1], tack_pos[2] + self.params.luff_length)

        # Calculate luff vector and orientation
        tack = np.array(tack_pos)
        head = np.array(head_pos)
        luff_vec = head - tack
        luff_len_actual = np.linalg.norm(luff_vec)
        luff_unit = luff_vec / luff_len_actual

        # 3D transformation:
        # 1. Start with local points (x=chord, y=camber, z=0)
        # 2. Rotate by sheet_angle around local luff (distinguished from twist)
        # 3. Rotate and position to follow the 3D luff vector

        # Pre-calculate rotation from local Z (0,0,1) to luff_unit
        z_axis = np.array([0, 0, 1])
        if np.allclose(luff_unit, z_axis):
            rot_matrix = np.eye(3)
        elif np.allclose(luff_unit, -z_axis):
            rot_matrix = np.diag([1, -1, -1])
        else:
            v = np.cross(z_axis, luff_unit)
            s = np.linalg.norm(v)
            c = np.dot(z_axis, luff_unit)
            vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
            rot_matrix = np.eye(3) + vx + vx @ vx * ((1 - c) / (s**2))

        # Sheeting rotation around the luff axis (global)
        sheet_rad = np.radians(sheet_angle)
        cos_s, sin_s = np.cos(sheet_rad), np.sin(sheet_rad)

        # Rodrigues rotation matrix for sheeting around luff_unit
        ux, uy, uz = luff_unit
        sheet_rot = np.array([
            [cos_s + ux**2*(1-cos_s), ux*uy*(1-cos_s) - uz*sin_s, ux*uz*(1-cos_s) + uy*sin_s],
            [uy*ux*(1-cos_s) + uz*sin_s, cos_s + uy**2*(1-cos_s), uy*uz*(1-cos_s) - ux*sin_s],
            [uz*ux*(1-cos_s) - uy*sin_s, uz*uy*(1-cos_s) + ux*sin_s, cos_s + uz**2*(1-cos_s)]
        ])

        total_points = []
        for section in self.sections:
            # 1. Get local points (x, y)
            local_pts = section.points  # (N, 2)
            z_local = section.height * self.params.luff_length

            # Apply twist in local plane (around luff at 0,0)
            twist_rad = np.radians(section.twist)
            cos_t, sin_t = np.cos(twist_rad), np.sin(twist_rad)
            x_t = local_pts[:, 0] * cos_t - local_pts[:, 1] * sin_t
            y_t = local_pts[:, 0] * sin_t + local_pts[:, 1] * cos_t
            points_3d_local = np.column_stack([x_t, y_t, np.full_like(x_t, z_local)])

            # 2. Transform to Rig Orientation (align local Z with luff_unit)
            points_rig = points_3d_local @ rot_matrix.T

            # 3. Apply Sheeting (rotate around luff axis)
            points_sheeted = points_rig @ sheet_rot.T

            # 4. Translation to global position
            points_final = points_sheeted + tack
            total_points.append(points_final)

        total_points = np.array(total_points)

        X = total_points[:, :, 0]
        Y = total_points[:, :, 1]
        Z = total_points[:, :, 2]

        self._mesh_cache = (X, Y, Z)
        return X, Y, Z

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

    def generate_sections(self, num_sections: int = 15) -> None:
        """Create sections with decreasing chord toward head."""
        self.sections = []
        self._mesh_cache = None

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
        """Calculate chord width at given height - triangular taper."""
        # Jib tapers more aggressively - nearly triangular
        taper = 1.0 - 0.95 * height_ratio  # Tapers to ~5% at head

        # Apply leech hollow (negative curvature)
        hollow_effect = -4 * self.params.leech_hollow * height_ratio * (1 - height_ratio)

        return self.params.foot_length * max(0.02, taper + hollow_effect)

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
