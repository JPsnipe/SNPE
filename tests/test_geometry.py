"""
Tests for snipe_geometry module.

Validates B-spline generation, sail lofting, and mesh creation.
"""

import pytest
import numpy as np
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snipe_geometry import (
    SailSection, BroadseamCalculator, SailLoft, JibLoft,
    MainsailParameters, JibParameters,
    create_section_curve, calculate_twist
)


class TestSailSection:
    """Tests for SailSection class."""

    def test_section_creation(self):
        """Test basic section creation."""
        section = SailSection(
            height=0.5,
            chord=2000.0,
            camber=0.10,
            draft_position=0.38,
            twist=7.5
        )
        assert section.height == 0.5
        assert section.chord == 2000.0
        assert section.camber == 0.10

    def test_point_generation(self):
        """Test B-spline point generation."""
        section = SailSection(
            height=0.0,
            chord=2700.0,
            camber=0.10,
            draft_position=0.38,
            twist=0.0
        )
        points = section.generate_points(num_points=50)

        assert points.shape == (50, 2)
        assert points[0, 0] == pytest.approx(0.0, abs=1e-6)  # Start at luff
        assert points[-1, 0] == pytest.approx(2700.0, abs=10)  # End at leech

    def test_camber_position(self):
        """Test that max camber is near draft position."""
        section = SailSection(
            height=0.0,
            chord=2000.0,
            camber=0.12,
            draft_position=0.40,
            twist=0.0
        )
        points = section.generate_points(num_points=100)

        # Find max camber
        max_idx = np.argmax(points[:, 1])
        max_x = points[max_idx, 0]

        # Should be near 40% of chord
        expected_x = 0.40 * 2000.0
        assert abs(max_x - expected_x) < 200  # Within 200mm

    def test_3d_transformation(self):
        """Test 3D point generation with twist."""
        section = SailSection(
            height=0.5,
            chord=2000.0,
            camber=0.10,
            draft_position=0.38,
            twist=15.0
        )
        section.generate_points()
        points_3d = section.get_3d_points(z_position=3000.0)

        assert points_3d.shape[1] == 3
        assert np.all(points_3d[:, 2] == 3000.0)  # All at same height


class TestSailLoft:
    """Tests for mainsail lofting."""

    def test_default_parameters(self):
        """Test creation with default parameters."""
        params = MainsailParameters()
        assert params.luff_length == 6400.0
        assert params.foot_length == 2700.0
        assert params.camber_foot == 0.10

    def test_section_generation(self):
        """Test section generation."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=20)

        assert len(sail.sections) == 20
        assert sail.sections[0].height == 0.0  # Foot
        assert sail.sections[-1].height == pytest.approx(1.0, abs=0.01)  # Head

    def test_camber_distribution(self):
        """Test camber varies from foot to head."""
        params = MainsailParameters(camber_foot=0.12, camber_head=0.06)
        sail = SailLoft(params)
        sail.generate_sections(num_sections=10)

        foot_camber = sail.sections[0].camber
        head_camber = sail.sections[-1].camber

        assert foot_camber > head_camber
        assert foot_camber == pytest.approx(0.12, abs=0.01)
        assert head_camber == pytest.approx(0.06, abs=0.01)

    def test_mesh_generation(self):
        """Test mesh arrays for plotting."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=15)

        X, Y, Z = sail.get_mesh()

        assert X.shape == Y.shape == Z.shape
        assert X.shape[0] == 15  # Number of sections
        assert X.shape[1] == 50  # Points per section

    def test_twist_distribution_linear(self):
        """Test linear twist distribution."""
        params = MainsailParameters(max_twist=20.0)
        sail = SailLoft(params)
        sail.generate_sections(num_sections=11)
        sail.apply_twist_distribution('linear')

        # Middle section should have half twist
        mid_section = sail.sections[5]
        assert mid_section.twist == pytest.approx(10.0, abs=1.0)

    def test_twist_distribution_helical(self):
        """Test helical twist distribution."""
        params = MainsailParameters(max_twist=20.0)
        sail = SailLoft(params)
        sail.generate_sections(num_sections=11)
        sail.apply_twist_distribution('helical')

        # Helical has more twist concentrated at top
        mid_section = sail.sections[5]
        assert mid_section.twist < 10.0  # Less than linear at middle

    def test_luff_curve(self):
        """Test luff curve extraction."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=20)

        luff = sail.get_luff_curve()
        assert luff.shape == (20, 3)
        assert luff[0, 2] == pytest.approx(0.0, abs=1)  # Starts at foot

    def test_leech_curve(self):
        """Test leech curve extraction."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=20)

        leech = sail.get_leech_curve()
        assert leech.shape == (20, 3)


class TestJibLoft:
    """Tests for jib lofting."""

    def test_jib_parameters(self):
        """Test jib parameter defaults."""
        params = JibParameters()
        assert params.luff_length == 4100.0
        assert params.camber_foot == 0.12  # Fuller than main

    def test_jib_taper(self):
        """Test jib tapers more aggressively than main."""
        params = JibParameters()
        jib = JibLoft(params)
        jib.generate_sections(num_sections=10)

        foot_chord = jib.sections[0].chord
        head_chord = jib.sections[-1].chord

        taper_ratio = head_chord / foot_chord
        assert taper_ratio < 0.10  # Very narrow at head

    def test_jib_mesh(self):
        """Test jib mesh generation."""
        params = JibParameters()
        jib = JibLoft(params)
        jib.generate_sections(num_sections=15)

        X, Y, Z = jib.get_mesh()
        assert X.shape[0] == 15


class TestBroadseamCalculator:
    """Tests for broadseam calculations."""

    def test_default_seams(self):
        """Test default seam positions."""
        calc = BroadseamCalculator(panel_count=6)
        assert len(calc.seam_positions) == 5  # 6 panels = 5 seams

    def test_panel_camber_adjustment(self):
        """Test center panels are fuller."""
        calc = BroadseamCalculator(panel_count=6)
        section = SailSection(
            height=0.5,
            chord=2000.0,
            camber=0.10,
            draft_position=0.38,
            twist=0.0
        )

        center_camber = calc.calculate_panel_camber(section, 3)
        edge_camber = calc.calculate_panel_camber(section, 0)

        assert center_camber > edge_camber


class TestHelperFunctions:
    """Tests for standalone helper functions."""

    def test_create_section_curve(self):
        """Test section curve creation function."""
        curve = create_section_curve(
            camber=0.10,
            draft_pos=0.38,
            chord=2000.0,
            num_points=50
        )
        assert curve.shape == (50, 2)

    def test_calculate_twist_linear(self):
        """Test linear twist calculation."""
        twist = calculate_twist(0.5, 20.0, 'linear')
        assert twist == pytest.approx(10.0, abs=0.1)

    def test_calculate_twist_helical(self):
        """Test helical twist calculation."""
        twist = calculate_twist(0.5, 20.0, 'helical')
        # Helical: (1 - cos(0.5 * pi/2)) * 20 = (1 - cos(45deg)) * 20
        expected = 20.0 * (1 - np.cos(0.5 * np.pi / 2))
        assert twist == pytest.approx(expected, abs=0.1)


class TestGirthCalculation:
    """Tests for girth measurement."""

    def test_girth_at_foot(self):
        """Test girth at foot equals foot length."""
        params = MainsailParameters(foot_length=2700.0)
        sail = SailLoft(params)
        sail.generate_sections(num_sections=20)

        girth = sail.get_girth_at_height(0.0)
        # At foot, girth should approximately equal foot length
        assert girth == pytest.approx(2700.0, rel=0.1)

    def test_girth_decreases_with_height(self):
        """Test girth decreases toward head."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=20)

        girth_foot = sail.get_girth_at_height(0.0)
        girth_mid = sail.get_girth_at_height(0.5)
        girth_head = sail.get_girth_at_height(1.0)

        assert girth_foot > girth_mid > girth_head


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
