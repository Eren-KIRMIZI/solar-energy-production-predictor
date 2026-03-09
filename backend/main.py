from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
import os

from core.database import connect_db, close_db
from core.config import settings
from routers import solar, favorites, cities

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("SolarIQ API başlatılıyor...")
    await connect_db()
    # Şehir verilerini seed et
    from routers.cities import seed_cities
    try:
        await seed_cities()
    except Exception as e:
        logger.warning(f"Seed sırasında hata (normal olabilir): {e}")
    logger.info("SolarIQ API hazır!")
    yield
    # Shutdown
    await close_db()
    logger.info("SolarIQ API kapatıldı")


app = FastAPI(
    lifespan=lifespan,
    title="SolarIQ API",
    description="""
## SolarIQ — Güneş Enerji Analiz Platformu API

### Özellikler
- **Şehir Analizi**: NASA POWER API ile gerçek güneş verisi
- **MongoDB**: Tüm analizler kalıcı olarak kaydedilir
- **Cache**: NASA verileri 24 saat cache'lenir (tekrar API çağrısı önlenir)
- **Favoriler**: Şehirleri favorilere ekle
- **Raporlama**: JSON export + ROI hesaplama
- **Sıralama**: Türkiye şehirlerini güneş potansiyeline göre sırala
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(solar.router)
app.include_router(favorites.router)
app.include_router(cities.router)

# Frontend static files (eğer frontend/ klasörü varsa)
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


@app.get("/", include_in_schema=False)
async def root():
    return {
        "app": "SolarIQ API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health"
    }