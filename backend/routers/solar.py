from fastapi import APIRouter, HTTPException, Query
from bson import ObjectId
from datetime import datetime
from typing import List, Optional
import logging

from core.database import get_db
from models.schemas import (
    AnalyzeRequest, AnalysisResponse, AnalysisListItem,
    CoordinatesModel, SolarMetrics, ProductionResults
)
from services.solar_service import (
    geocode_city, fetch_nasa_radiation,
    get_reference_data, calculate_production
)

router = APIRouter(prefix="/api/solar", tags=["Solar Analysis"])
logger = logging.getLogger(__name__)


def doc_to_analysis_response(doc: dict) -> AnalysisResponse:
    return AnalysisResponse(
        id=str(doc["_id"]),
        city_name=doc["city_name"],
        coordinates=CoordinatesModel(**doc["coordinates"]),
        params=doc["params"],
        solar_metrics=SolarMetrics(**doc["solar_metrics"]),
        production=ProductionResults(**doc["production"]),
        data_source=doc["data_source"],
        cached=doc.get("cached", False),
        created_at=doc["created_at"]
    )


# ─────────────────────────────────────────────
# POST /api/solar/analyze
# ─────────────────────────────────────────────
@router.post("/analyze", response_model=AnalysisResponse, summary="Şehir analizi yap ve kaydet")
async def analyze_city(req: AnalyzeRequest):
    db = get_db()

    # 1. Koordinat bul
    lat, lon, city_display = await geocode_city(req.city)
    if lat is None:
        raise HTTPException(status_code=404, detail=f"'{req.city}' şehri bulunamadı")

    city_key = city_display.lower().strip()

    # 2. NASA cache kontrol
    cached_doc = await db.nasa_cache.find_one({"city_key": city_key})
    radiation = None
    monthly_radiation = None
    data_source = "NASA POWER API"
    from_cache = False

    if cached_doc:
        radiation = cached_doc["radiation"]
        monthly_radiation = cached_doc.get("monthly_radiation")
        data_source = "NASA POWER API (Cache)"
        from_cache = True
        logger.info(f"Cache hit: {city_key}")
    else:
        # 3. NASA API çağrısı
        radiation, monthly_radiation = await fetch_nasa_radiation(lat, lon)

        if radiation and radiation > 1:
            # Cache'e kaydet
            await db.nasa_cache.replace_one(
                {"city_key": city_key},
                {
                    "city_key": city_key,
                    "city_name": city_display,
                    "lat": lat, "lon": lon,
                    "radiation": radiation,
                    "monthly_radiation": monthly_radiation,
                    "created_at": datetime.utcnow()
                },
                upsert=True
            )
            logger.info(f"NASA API verisi cache'lendi: {city_key}")
        else:
            # Referans verisine düş
            ref = get_reference_data(city_display)
            if ref:
                radiation = ref["radiation"]
                data_source = "Yerel Referans Verisi"
            else:
                radiation = 4.5
                data_source = "Varsayılan Değer"

    # 4. Üretim hesapla
    production = calculate_production(
        radiation=radiation,
        panel_area=req.panel_area,
        panel_efficiency=req.panel_efficiency,
        system_loss=req.system_loss,
        monthly_radiation=monthly_radiation
    )

    # 5. Solar metrics
    ref_data = get_reference_data(city_display) or {}
    solar_metrics = {
        "radiation": radiation,
        "sunshine_hours": ref_data.get("sunshine", round(radiation * 1.7, 1)),
        "cloud_coverage": ref_data.get("cloud", round(100 - radiation * 12, 1)),
        "temperature": ref_data.get("temp", 13.5)
    }

    # 6. MongoDB'ye kaydet
    doc = {
        "city_name": city_display,
        "city_key": city_key,
        "coordinates": {"lat": lat, "lon": lon},
        "params": {
            "panel_area": req.panel_area,
            "panel_efficiency": req.panel_efficiency,
            "system_loss": req.system_loss
        },
        "solar_metrics": solar_metrics,
        "production": production,
        "data_source": data_source,
        "cached": from_cache,
        "created_at": datetime.utcnow()
    }

    result = await db.analyses.insert_one(doc)
    doc["_id"] = result.inserted_id

    return doc_to_analysis_response(doc)


# ─────────────────────────────────────────────
# GET /api/solar/history
# ─────────────────────────────────────────────
@router.get("/history", response_model=List[AnalysisListItem], summary="Tüm analiz geçmişi")
async def get_history(
    limit: int = Query(default=50, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    city: Optional[str] = Query(default=None)
):
    db = get_db()
    query = {}
    if city:
        query["city_key"] = {"$regex": city.lower(), "$options": "i"}

    cursor = db.analyses.find(query).sort("created_at", -1).skip(skip).limit(limit)
    docs = await cursor.to_list(length=limit)

    return [
        AnalysisListItem(
            id=str(d["_id"]),
            city_name=d["city_name"],
            daily_kwh=d["production"]["daily_kwh"],
            annual_kwh=d["production"]["annual_kwh"],
            radiation=d["solar_metrics"]["radiation"],
            panel_area=d["params"]["panel_area"],
            created_at=d["created_at"]
        )
        for d in docs
    ]


# ─────────────────────────────────────────────
# GET /api/solar/history/{id}
# ─────────────────────────────────────────────
@router.get("/history/{analysis_id}", response_model=AnalysisResponse, summary="Analiz detayı")
async def get_analysis(analysis_id: str):
    db = get_db()
    try:
        oid = ObjectId(analysis_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Geçersiz analiz ID")

    doc = await db.analyses.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Analiz bulunamadı")

    return doc_to_analysis_response(doc)


# ─────────────────────────────────────────────
# DELETE /api/solar/history/{id}
# ─────────────────────────────────────────────
@router.delete("/history/{analysis_id}", summary="Analiz sil")
async def delete_analysis(analysis_id: str):
    db = get_db()
    try:
        oid = ObjectId(analysis_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Geçersiz analiz ID")

    result = await db.analyses.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Analiz bulunamadı")

    return {"message": "Analiz silindi", "id": analysis_id}


# ─────────────────────────────────────────────
# GET /api/solar/cache/{city}
# ─────────────────────────────────────────────
@router.get("/cache/{city}", summary="NASA cache durumu")
async def check_cache(city: str):
    db = get_db()
    doc = await db.nasa_cache.find_one({"city_key": city.lower()})
    if not doc:
        return {"cached": False, "city": city}

    return {
        "cached": True,
        "city": doc["city_name"],
        "radiation": doc["radiation"],
        "cached_at": doc["created_at"],
        "expires_in_hours": 24
    }


# ─────────────────────────────────────────────
# GET /api/solar/export/{id}
# ─────────────────────────────────────────────
@router.get("/export/{analysis_id}", summary="JSON rapor export")
async def export_analysis(analysis_id: str):
    db = get_db()
    try:
        oid = ObjectId(analysis_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Geçersiz analiz ID")

    doc = await db.analyses.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Analiz bulunamadı")

    return {
        "report": {
            "id": str(doc["_id"]),
            "generated_at": datetime.utcnow().isoformat(),
            "city": doc["city_name"],
            "coordinates": doc["coordinates"],
            "parameters": doc["params"],
            "solar_metrics": doc["solar_metrics"],
            "production_results": doc["production"],
            "data_source": doc["data_source"],
            "analysis_date": doc["created_at"].isoformat(),
            "roi_estimate": {
                "annual_kwh": doc["production"]["annual_kwh"],
                "annual_savings_tl": doc["production"]["annual_savings_tl"],
                "panel_cost_estimate_tl": doc["params"]["panel_area"] * 2500,
                "payback_years": round(
                    (doc["params"]["panel_area"] * 2500) /
                    doc["production"]["annual_savings_tl"], 1
                ) if doc["production"]["annual_savings_tl"] > 0 else None
            }
        }
    }
