from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING
from core.config import settings
import logging

logger = logging.getLogger(__name__)

client: AsyncIOMotorClient = None
db = None


async def connect_db():
    global client, db
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.DB_NAME]
    await create_indexes()
    logger.info(f"MongoDB bağlantısı kuruldu: {settings.DB_NAME}")


async def close_db():
    global client
    if client:
        client.close()
        logger.info("MongoDB bağlantısı kapatıldı")


async def create_indexes():
    """Tüm koleksiyonlar için indexleri oluştur"""

    # analyses koleksiyonu
    await db.analyses.create_index([("city_name", ASCENDING)])
    await db.analyses.create_index([("created_at", DESCENDING)])
    await db.analyses.create_index([("lat", ASCENDING), ("lon", ASCENDING)])

    # nasa_cache — TTL index: 24 saat sonra otomatik sil
    await db.nasa_cache.create_index(
        [("created_at", ASCENDING)],
        expireAfterSeconds=settings.CACHE_TTL_HOURS * 3600,
        name="cache_ttl"
    )
    await db.nasa_cache.create_index([("city_key", ASCENDING)], unique=True)

    # favorites koleksiyonu
    await db.favorites.create_index([("city_name", ASCENDING)], unique=True)
    await db.favorites.create_index([("added_at", DESCENDING)])

    # cities referans koleksiyonu
    await db.cities.create_index([("name", ASCENDING)], unique=True)
    await db.cities.create_index([("score", DESCENDING)])
    await db.cities.create_index([("region", ASCENDING)])

    logger.info("MongoDB indexler oluşturuldu")


def get_db():
    return db
