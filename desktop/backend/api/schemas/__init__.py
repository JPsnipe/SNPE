"""API Schemas package."""

from .geometry import (
    MainsailParametersSchema,
    JibParametersSchema,
    RigParametersSchema,
    TwistDistribution,
    MeshPosition,
    GenerateSailRequest,
    MeshData,
    SailMeshResponse,
    RigMeshResponse,
    GirthResponse,
    PresetConfig,
)

from .validation import (
    Severity,
    RuleViolationSchema,
    ValidationReportSchema,
    ComplianceGateSchema,
    SCIRAConstantsSchema,
    ValidateMainsailRequest,
    ValidateJibRequest,
    ValidateRigRequest,
    CombinedValidationResponse,
    GirthCheckResponse,
    AllGirthsResponse,
)

from .export import (
    ExportFormat,
    STLResolution,
    ExportSailRequest,
    ExportRigRequest,
    ExportResponse,
    ExportValidationResponse,
    GLTFMeshData,
    ThreeJSExportResponse,
    BatchExportRequest,
    BatchExportResponse,
)

__all__ = [
    # Geometry
    "MainsailParametersSchema",
    "JibParametersSchema",
    "RigParametersSchema",
    "TwistDistribution",
    "MeshPosition",
    "GenerateSailRequest",
    "MeshData",
    "SailMeshResponse",
    "RigMeshResponse",
    "GirthResponse",
    "PresetConfig",
    # Validation
    "Severity",
    "RuleViolationSchema",
    "ValidationReportSchema",
    "ComplianceGateSchema",
    "SCIRAConstantsSchema",
    "ValidateMainsailRequest",
    "ValidateJibRequest",
    "ValidateRigRequest",
    "CombinedValidationResponse",
    "GirthCheckResponse",
    "AllGirthsResponse",
    # Export
    "ExportFormat",
    "STLResolution",
    "ExportSailRequest",
    "ExportRigRequest",
    "ExportResponse",
    "ExportValidationResponse",
    "GLTFMeshData",
    "ThreeJSExportResponse",
    "BatchExportRequest",
    "BatchExportResponse",
]
