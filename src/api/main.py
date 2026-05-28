"""FastAPI main application for OCR Service API."""
from __future__ import annotations

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

# Import v1 routers
from src.api.v1 import (
    camera_router,
    working_zone_router,
    zone_token_router,
    work_station_router,
    alert_rule_router,
    counter_router,
    alert_router,
)

# Import v2 routers
from src.api.v2.mappings_route import router as mappings_router
from src.api.v2.cv_service_route import router as cv_service_router

# Create FastAPI app
app = FastAPI(
    title="Service API",
    description="API",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions."""
    logger.error(
        f"unhandled_exception path={request.url.path} method={request.method} error={exc}",
        exc_info=True
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal server error",
            "path": str(request.url.path),
        },
    )


# Health check endpoint
@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "ocr-api",
        "version": "2.0.0",
    }


# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint with API information."""
    return {
        "service": "Service API",
        "health": "/health",
        "api_versions": {
            "v1": {
                "cameras": "/cameras",
                "working_zones": "/working-zones",
                "zone_tokens": "/zone-tokens",
            },
            "v2": {
                "mappings": "/api/v2/mappings",
            },
        },
    }


# Register v1 routes
app.include_router(camera_router)
app.include_router(working_zone_router)
app.include_router(zone_token_router)
app.include_router(work_station_router)
app.include_router(alert_rule_router)
app.include_router(counter_router)
app.include_router(alert_router)

# Register v2 routes
app.include_router(mappings_router, prefix="/api/v2")
app.include_router(cv_service_router, prefix="/api/v2")


# Startup event
@app.on_event("startup")
async def startup_event():
    """Run on application startup."""
    logger.info("🚀 Service API starting up...")
    logger.info("📝 API documentation available at /docs")
    logger.info("✅ Health check available at /health")


# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Run on application shutdown."""
    logger.info("🛑 Service API shutting down...")


def main():
    """Run the API server."""
    logger.info("Starting Service API server...")

    uvicorn.run(
        "src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  
        log_level="info",
    )


if __name__ == "__main__":
    main()
