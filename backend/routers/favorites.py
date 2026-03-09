from fastapi import APIRouter, HTTPException
from bson import ObjectId
from datetime import datetime
from typing import List
import logging

from core.database import get_db
from models.schemas import FavoriteRequest, FavoriteResponse
from services.solar_service import get_reference_data

router = APIRouter(prefix="/api/favorites", tags=["Favorites"])
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# POST /api/favorites
# ─────────────────────────────────────────────
@router.post("/", response_model=FavoriteResponse, summary="Favori şehir ekle")
async def add_favorite(req: FavoriteRequest):
    db = get_db()

    # Zaten favoride mi?
    existing = await db.favorites.find_one({"city_name": {"$regex": f"^{req.city_name}$", "$options": "i"}})
    if existing:
        raise HTTPException(status_code=409, detail=f"'{req.city_name}' zaten favorilerde")

    ref = get_reference_data(req.city_name)

    doc = {
        "city_name": req.city_name,
        "city_key": req.city_name.lower().strip(),
        "note": req.note,
        "radiation": ref["radiation"] if ref else None,
        "score": ref["score"] if ref else None,
        "region": ref["region"] if ref else None,
        "added_at": datetime.utcnow()
    }

    result = await db.favorites.insert_one(doc)
    doc["_id"] = result.inserted_id

    return FavoriteResponse(
        id=str(doc["_id"]),
        city_name=doc["city_name"],
        note=doc["note"],
        radiation=doc["radiation"],
        score=doc["score"],
        added_at=doc["added_at"]
    )


# ─────────────────────────────────────────────
# GET /api/favorites
# ─────────────────────────────────────────────
@router.get("/", response_model=List[FavoriteResponse], summary="Favori şehirler")
async def get_favorites():
    db = get_db()
    cursor = db.favorites.find().sort("added_at", -1)
    docs = await cursor.to_list(length=100)

    return [
        FavoriteResponse(
            id=str(d["_id"]),
            city_name=d["city_name"],
            note=d.get("note"),
            radiation=d.get("radiation"),
            score=d.get("score"),
            added_at=d["added_at"]
        )
        for d in docs
    ]


# ─────────────────────────────────────────────
# DELETE /api/favorites/{city}
# ─────────────────────────────────────────────
@router.delete("/{city_name}", summary="Favoriden çıkar")
async def remove_favorite(city_name: str):
    db = get_db()
    result = await db.favorites.delete_one(
        {"city_name": {"$regex": f"^{city_name}$", "$options": "i"}}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Favori bulunamadı")

    return {"message": f"'{city_name}' favorilerden çıkarıldı"}
