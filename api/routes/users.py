from fastapi import APIRouter

router = APIRouter()

# GET /users/{id}/risk  → user risk score + band
# GET /users/flagged    → repeat offender list
