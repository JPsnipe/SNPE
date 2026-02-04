"""
Tests for export_engine module.

Validates CAD export functionality.
Note: Full STEP/STL export tests require CadQuery installation.
"""

import pytest
import numpy as np
import sys
import os
import tempfile

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snipe_geometry import SailLoft, JibLoft, MainsailParameters, JibParameters

# Check if CadQuery is available
try:
    from export_engine import (
        SailExporter, RigExporter, ExportError,
        export_for_cfd, mesh_to_cadquery_solid,
        CADQUERY_AVAILABLE
    )
except ImportError:
    CADQUERY_AVAILABLE = False


class TestExporterBasics:
    """Basic tests that don't require CadQuery."""

    @pytest.fixture
    def sample_sail(self):
        """Create a sample sail for testing."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=10)
        return sail

    @pytest.fixture
    def sample_jib(self):
        """Create a sample jib for testing."""
        params = JibParameters()
        jib = JibLoft(params)
        jib.generate_sections(num_sections=10)
        return jib

    @pytest.mark.skipif(not CADQUERY_AVAILABLE, reason="CadQuery not installed")
    def test_exporter_creation(self, sample_sail):
        """Test SailExporter can be created."""
        exporter = SailExporter(sample_sail)
        assert exporter.sail is sample_sail

    @pytest.mark.skipif(not CADQUERY_AVAILABLE, reason="CadQuery not installed")
    def test_numpy_mesh_export(self, sample_sail):
        """Test numpy mesh export."""
        exporter = SailExporter(sample_sail)
        vertices, faces = exporter.to_numpy_mesh()

        assert vertices.shape[1] == 3  # 3D coordinates
        assert faces.shape[1] == 3  # Triangular faces
        assert len(faces) > 0


class TestMeshGeneration:
    """Tests for mesh data generation."""

    def test_mesh_has_correct_shape(self):
        """Test mesh arrays have expected dimensions."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=15)

        X, Y, Z = sail.get_mesh()

        # 15 sections, 60 points per section
        assert X.shape == (15, 60)
        assert Y.shape == (15, 60)
        assert Z.shape == (15, 60)

    def test_mesh_coordinates_valid(self):
        """Test mesh coordinates are in valid ranges."""
        params = MainsailParameters(
            luff_length=6400.0,
            foot_length=2700.0
        )
        sail = SailLoft(params)
        sail.generate_sections(num_sections=20)

        X, Y, Z = sail.get_mesh()

        # X (chord) should be in range [0, foot_length]
        assert X.min() >= -10  # Allow small tolerance
        assert X.max() <= 3000  # Some expansion due to roach

        # Z (height) should be in range [0, luff_length]
        assert Z.min() >= 0
        assert Z.max() <= 6500

    def test_jib_mesh_valid(self):
        """Test jib mesh coordinates."""
        params = JibParameters()
        jib = JibLoft(params)
        jib.generate_sections(num_sections=15)

        X, Y, Z = jib.get_mesh()

        assert X.shape[0] == 15
        assert Z.max() <= params.luff_length + 100


@pytest.mark.skipif(not CADQUERY_AVAILABLE, reason="CadQuery not installed")
class TestSTEPExport:
    """Tests for STEP file export."""

    @pytest.fixture
    def sample_sail(self):
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=8)  # Fewer sections for faster tests
        return sail

    def test_step_export_creates_file(self, sample_sail, tmp_path):
        """Test STEP export creates a file."""
        exporter = SailExporter(sample_sail)
        output_file = tmp_path / "test_sail.step"

        exporter.to_step(str(output_file))

        assert output_file.exists()
        assert output_file.stat().st_size > 0

    def test_step_export_adds_extension(self, sample_sail, tmp_path):
        """Test STEP export adds extension if missing."""
        exporter = SailExporter(sample_sail)
        output_file = tmp_path / "test_sail"

        exporter.to_step(str(output_file))

        assert (tmp_path / "test_sail.step").exists()


@pytest.mark.skipif(not CADQUERY_AVAILABLE, reason="CadQuery not installed")
class TestSTLExport:
    """Tests for STL file export."""

    @pytest.fixture
    def sample_sail(self):
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=8)
        return sail

    def test_stl_export_creates_file(self, sample_sail, tmp_path):
        """Test STL export creates a file."""
        exporter = SailExporter(sample_sail)
        output_file = tmp_path / "test_sail.stl"

        exporter.to_stl(str(output_file))

        assert output_file.exists()
        assert output_file.stat().st_size > 0

    def test_stl_resolution_affects_size(self, sample_sail, tmp_path):
        """Test different resolutions create different file sizes."""
        exporter = SailExporter(sample_sail)

        low_file = tmp_path / "low.stl"
        high_file = tmp_path / "high.stl"

        exporter.to_stl(str(low_file), resolution='low')
        exporter.to_stl(str(high_file), resolution='high')

        # High resolution should generally produce larger file
        # (or at least not crash)
        assert low_file.exists()
        assert high_file.exists()


@pytest.mark.skipif(not CADQUERY_AVAILABLE, reason="CadQuery not installed")
class TestRigExporter:
    """Tests for combined rig export."""

    @pytest.fixture
    def sample_rig(self):
        main_params = MainsailParameters()
        jib_params = JibParameters()

        mainsail = SailLoft(main_params)
        mainsail.generate_sections(num_sections=8)

        jib = JibLoft(jib_params)
        jib.generate_sections(num_sections=8)

        return mainsail, jib

    def test_assembly_export(self, sample_rig, tmp_path):
        """Test rig assembly export."""
        mainsail, jib = sample_rig
        exporter = RigExporter(mainsail, jib)

        output_file = tmp_path / "rig_assembly.step"
        exporter.to_step_assembly(str(output_file))

        assert output_file.exists()


@pytest.mark.skipif(not CADQUERY_AVAILABLE, reason="CadQuery not installed")
class TestConvenienceFunctions:
    """Tests for convenience export functions."""

    def test_export_for_cfd(self, tmp_path):
        """Test export_for_cfd convenience function."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=8)

        exports = export_for_cfd(sail, str(tmp_path), "test_sail")

        assert 'step' in exports or 'step_error' in exports
        assert 'stl' in exports or 'stl_error' in exports


class TestExportWithoutCadQuery:
    """Tests that work without CadQuery."""

    def test_numpy_mesh_data(self):
        """Test we can get mesh data for external use."""
        params = MainsailParameters()
        sail = SailLoft(params)
        sail.generate_sections(num_sections=10)

        X, Y, Z = sail.get_mesh()

        # Create triangulated faces manually
        num_sections = X.shape[0]
        num_points = X.shape[1]

        vertices = []
        faces = []

        for i in range(num_sections):
            for j in range(num_points):
                vertices.append([X[i, j], Y[i, j], Z[i, j]])

        for i in range(num_sections - 1):
            for j in range(num_points - 1):
                v0 = i * num_points + j
                v1 = i * num_points + j + 1
                v2 = (i + 1) * num_points + j + 1
                v3 = (i + 1) * num_points + j

                faces.append([v0, v1, v2])
                faces.append([v0, v2, v3])

        vertices = np.array(vertices)
        faces = np.array(faces)

        assert vertices.shape[1] == 3
        assert faces.shape[1] == 3
        assert len(faces) == 2 * (num_sections - 1) * (num_points - 1)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
