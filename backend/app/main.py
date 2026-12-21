from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.database import engine


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Twiggy Genie backend starting...")

    yield

    await engine.dispose()

    print("Twiggy Genie backend stopped.")


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/")
async def root():

    return {
        "message": "Welcome to Twiggy Genie API"
    }


@app.get("/health")
async def health():

    return {
        "status": "healthy"
    }