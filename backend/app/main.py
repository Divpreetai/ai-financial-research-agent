from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import endpoints
from app.config import configure_langsmith_tracing, settings
from app.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_langsmith_tracing()
    # Initialize the database (install vector extension and create tables) on startup
    await init_db()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# Set CORS middleware (allow all origins for simplicity in local development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Router setup
api_router = APIRouter()
api_router.include_router(endpoints.router)

# Include main router in the app
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
def read_root():
    return {
        "status": "online",
        "project": settings.PROJECT_NAME,
        "docs_url": "/docs",
    }
