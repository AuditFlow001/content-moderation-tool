from fastapi import FastAPI
from api.routes import health, content

app = FastAPI(title="AuditFlow API")

app.include_router(health.router)
app.include_router(content.router, prefix="/content")
