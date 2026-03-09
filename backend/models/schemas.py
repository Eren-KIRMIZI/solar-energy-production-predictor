from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ─────────────────────────────────────────────
# REQUEST MODELS
# ─────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    city: str = Field(..., min_length=1, max_length=100, description="Şehir adı")
    panel_area: float = Field(default=20.0, gt=0, le=100000, description="Panel alanı m²")
    panel_efficiency: float = Field(default=20.0, gt=0, le=35, description="Panel verimliliği %")
    system_loss: float = Field(default=14.0, ge=0, le=50, description="Sistem kaybı %")

    class Config:
        json_schema_extra = {
            "example": {
                "city": "Konya",
                "panel_area": 20,
                "panel_efficiency": 20,
                "system_loss": 14
            }
        }


class FavoriteRequest(BaseModel):
    city_name: str = Field(..., min_length=1, max_length=100)
    note: Optional[str] = Field(None, max_length=500)


# ─────────────────────────────────────────────
# RESPONSE MODELS
# ─────────────────────────────────────────────

class CoordinatesModel(BaseModel):
    lat: float
    lon: float


class SolarMetrics(BaseModel):
    radiation: float          # kWh/m²/gün
    sunshine_hours: float     # saat/gün
    cloud_coverage: float     # %
    temperature: float        # °C


class ProductionResults(BaseModel):
    daily_kwh: float
    monthly_kwh: float
    annual_kwh: float
    annual_savings_tl: float
    monthly_breakdown: List[float]   # 12 aylık


class AnalysisResponse(BaseModel):
    id: str
    city_name: str
    coordinates: CoordinatesModel
    params: dict
    solar_metrics: SolarMetrics
    production: ProductionResults
    data_source: str
    cached: bool
    created_at: datetime

    class Config:
        populate_by_name = True


class AnalysisListItem(BaseModel):
    id: str
    city_name: str
    daily_kwh: float
    annual_kwh: float
    radiation: float
    panel_area: float
    created_at: datetime


class FavoriteResponse(BaseModel):
    id: str
    city_name: str
    note: Optional[str]
    radiation: Optional[float]
    score: Optional[int]
    added_at: datetime


class CityRankingItem(BaseModel):
    rank: int
    city_name: str
    region: str
    radiation: float
    sunshine_hours: float
    cloud_coverage: float
    temperature: float
    score: int
    analysis_count: int


class StatsResponse(BaseModel):
    total_analyses: int
    total_cities_analyzed: int
    total_favorites: int
    cached_cities: int
    top_city: Optional[str]
    avg_radiation: Optional[float]
    total_estimated_kwh: Optional[float]


class HealthResponse(BaseModel):
    status: str
    mongodb: str
    cache_entries: int
    version: str = "1.0.0"
