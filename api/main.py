from fastapi import FastAPI
from api.errors import register_error_handlers
from api.routes import health, content, console

app = FastAPI(title="AuditFlow API")
register_error_handlers(app)

app.include_router(health.router)
app.include_router(content.router, prefix="/content")
app.include_router(console.router, prefix="/console")
