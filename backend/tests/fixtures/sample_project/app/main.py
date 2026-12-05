from fastapi import FastAPI

from app.routes import router
from app.utils.security import hash_password

app = FastAPI(title="Fixture API")
app.include_router(router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/login")
def login(email: str, password: str) -> dict:
    return {"email": email, "token": hash_password(password)}
