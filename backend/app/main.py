
from fastapi import FastAPI
from app.routes.concerns import router as concerns_router
from app.routes.tickets import router as tickets_router
from app.routes.staff import router as staff_router

app = FastAPI(
    title="UniGuide API",
    description="Backend API for the UniGuide student support system",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to UniGuide API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


app.include_router(concerns_router)
app.include_router(tickets_router)
app.include_router(staff_router)
