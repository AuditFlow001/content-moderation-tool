from fastapi import APIRouter

router = APIRouter()

# GET  /content        → list content events
# GET  /content/{id}   → single content event + verdict
# POST /content/review → trigger manual review
