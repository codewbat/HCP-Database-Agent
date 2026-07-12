import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.database import engine, Base
from app.routes import interactions
from app.agents.rag import populate_vector_db

# Initialize tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AIVOA CRM - HCP Module",
    description="AI-First Customer Relationship Management for Healthcare Professional Interactions",
    version="1.0.0"
)

@app.on_event("startup")
def startup_event():
    # Populate Vector DB on startup
    populate_vector_db()

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all during dev/docker
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(interactions.router)

@app.get("/")
async def root():
    return {
        "message": "AIVOA CRM HCP Module API is running",
        "docs_url": "/docs"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
