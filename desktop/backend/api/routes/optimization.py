
from fastapi import APIRouter, HTTPException, Query
from ..schemas.geometry import MainsailParametersSchema, JibParametersSchema
from ..services.geometry_service import schema_to_mainsail_params, schema_to_jib_params
from ..services.optimization_service import OptimizationService
from dataclasses import asdict

router = APIRouter()

@router.post("/optimize/mainsail", response_model=MainsailParametersSchema)
async def optimize_mainsail(current: MainsailParametersSchema):
    """
    Returns a mathematically perfected mainsail configuration
    that maximizes area within SCIRA rules.
    """
    params = schema_to_mainsail_params(current)
    optimized, gains = OptimizationService.maximize_mainsail_area(params)
    return asdict(optimized)

@router.post("/optimize/jib", response_model=JibParametersSchema)
async def optimize_jib(current: JibParametersSchema):
    params = schema_to_jib_params(current)
    optimized, gains = OptimizationService.maximize_jib_area(params)
    return asdict(optimized)

@router.post("/normalize/mainsail", response_model=MainsailParametersSchema)
async def normalize_mainsail(current: MainsailParametersSchema):
    """
    Returns a legal version of the mainsail by hard-clamping bounds.
    """
    params = schema_to_mainsail_params(current)
    legal = OptimizationService.normalize_mainsail(params)
    return asdict(legal)

@router.post("/normalize/jib", response_model=JibParametersSchema)
async def normalize_jib(current: JibParametersSchema):
    params = schema_to_jib_params(current)
    legal = OptimizationService.normalize_jib(params)
    return asdict(legal)
