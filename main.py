from fastapi import FastAPI
from app.api.endpoints import router as api_router
from app.api.lifespan import lifespan
from app.config import settings

app = FastAPI(
    title=settings.APP_NAME, 
    description="API for extracting information from Request For Proposal (RFP) documents and performing logical validation of the extracted data to ensure compliance and accuracy.", 
    version=settings.APP_VERSION,
    lifespan=lifespan
)


# Include routes
app.include_router(api_router)

if __name__ == "__main__":
    import uvicorn

    print(f"Starting server on {settings.APP_HOST}:{settings.APP_PORT}")
    uvicorn.run("main:app", host=settings.APP_HOST, port=settings.APP_PORT, reload=False)
# 20250300,20250035


