from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from datetime import datetime
import logging

from core.database import get_db
from models.schemas import CityRankingItem, StatsResponse
from services.solar_service import REFERENCE_SOLAR_DATA

router = APIRouter(prefix="/api", tags=["Cities & Stats"])
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# GET /api/cities/ranking
# ─────────────────────────────────────────────
@router.get("/cities/ranking", response_model=List[CityRankingItem], summary="Şehir potansiyel sıralaması")
async def get_ranking(
    region: Optional[str] = Query(default=None, description="Bölgeye göre filtrele"),
    limit: int = Query(default=20, ge=1, le=50)
):
    db = get_db()

    # Her şehir için analiz sayısını say
    pipeline = [
        {"$group": {"_id": "$city_key", "count": {"$sum": 1}}}
    ]
    analysis_counts = {}
    async for doc in db.analyses.aggregate(pipeline):
        analysis_counts[doc["_id"]] = doc["count"]

    sorted_cities = sorted(
        REFERENCE_SOLAR_DATA.items(),
        key=lambda x: x[1]["score"],
        reverse=True
    )

    result = []
    for i, (city_key, data) in enumerate(sorted_cities[:limit], 1):
        if region and region.lower() not in data["region"].lower():
            continue
        result.append(CityRankingItem(
            rank=i,
            city_name=city_key.title(),
            region=data["region"],
            radiation=data["radiation"],
            sunshine_hours=data["sunshine"],
            cloud_coverage=data["cloud"],
            temperature=data["temp"],
            score=data["score"],
            analysis_count=analysis_counts.get(city_key, 0)
        ))

    return result


# ─────────────────────────────────────────────
# GET /api/cities/seed
# ─────────────────────────────────────────────
@router.post("/cities/seed", summary="Şehir referans verilerini DB'ye yükle")
async def seed_cities():
    db = get_db()
    count = 0
    for city_key, data in REFERENCE_SOLAR_DATA.items():
        await db.cities.replace_one(
            {"name": city_key},
            {
                "name": city_key,
                "display_name": city_key.title(),
                "region": data["region"],
                "radiation": data["radiation"],
                "sunshine_hours": data["sunshine"],
                "cloud_coverage": data["cloud"],
                "temperature": data["temp"],
                "score": data["score"],
                "updated_at": datetime.utcnow()
            },
            upsert=True
        )
        count += 1
    return {"message": f"{count} şehir yüklendi"}


# ─────────────────────────────────────────────
# GET /api/stats
# ─────────────────────────────────────────────
@router.get("/stats", response_model=StatsResponse, summary="Platform istatistikleri")
async def get_stats():
    db = get_db()

    total_analyses = await db.analyses.count_documents({})
    total_favorites = await db.favorites.count_documents({})
    cached_cities = await db.nasa_cache.count_documents({})

    # Benzersiz şehir sayısı
    unique_cities = await db.analyses.distinct("city_key")
    total_cities = len(unique_cities)

    # En çok analiz edilen şehir
    pipeline = [
        {"$group": {"_id": "$city_name", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 1}
    ]
    top_city = None
    async for doc in db.analyses.aggregate(pipeline):
        top_city = doc["_id"]

    # Ortalama radyasyon
    avg_pipeline = [
        {"$group": {"_id": None, "avg_rad": {"$avg": "$solar_metrics.radiation"}}}
    ]
    avg_radiation = None
    async for doc in db.analyses.aggregate(avg_pipeline):
        avg_radiation = round(doc["avg_rad"], 3)

    # Toplam tahmin edilen üretim
    total_kwh_pipeline = [
        {"$group": {"_id": None, "total": {"$sum": "$production.annual_kwh"}}}
    ]
    total_kwh = None
    async for doc in db.analyses.aggregate(total_kwh_pipeline):
        total_kwh = round(doc["total"], 2)

    return StatsResponse(
        total_analyses=total_analyses,
        total_cities_analyzed=total_cities,
        total_favorites=total_favorites,
        cached_cities=cached_cities,
        top_city=top_city,
        avg_radiation=avg_radiation,
        total_estimated_kwh=total_kwh
    )


# ─────────────────────────────────────────────
# GET /api/health
# ─────────────────────────────────────────────
@router.get("/health", summary="Sistem sağlık kontrolü")
async def health_check():
    db = get_db()
    try:
        await db.command("ping")
        mongo_status = "connected"
    except Exception:
        mongo_status = "disconnected"

    cache_count = await db.nasa_cache.count_documents({})

    return {
        "status": "ok",
        "mongodb": mongo_status,
        "cache_entries": cache_count,
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat()
    }
