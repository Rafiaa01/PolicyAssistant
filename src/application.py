import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from src.core.loging_config import setup_logging
from src.routes.ask_routes import router as ask_router
from src.routes.employee_routes import router as employee_router
from src.routes.session_routes import router as session_router

load_dotenv(override=True)
# Configure application logging
setup_logging()

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("PolicyAssistant application starting")

    yield

    logger.info("PolicyAssistant application shutting down")


application = FastAPI(
    title="PolicyAssistant",
    description="Context-aware HR Policy Question Answering System",
    version="1.0.0",
    lifespan=lifespan,
)


@application.get("/")
async def root():
    logger.info("Root endpoint accessed")

    return {
        "message": "Welcome to PolicyAssistant",
        "status": "running",
    }


@application.get("/health")
async def health_check():
    return {
        "status": "healthy",
    }



application.include_router(employee_router)
application.include_router(ask_router)
application.include_router(session_router)