from contextlib import asynccontextmanager
import httpx
from app.config import settings
from app.src.logger import logger
from app.api.tracing import tracer_provider

@asynccontextmanager
async def lifespan(app):
    # Initialize a global AsyncClient
    client = httpx.AsyncClient(
        timeout=settings.API_TIMEOUT, 
        verify=False, 
        http2=True
    )
    app.state.client = client
    logger.info("Global AsyncClient initialized")
    try:
        yield
    finally:
        await client.aclose()
        logger.info("Global AsyncClient closed")
