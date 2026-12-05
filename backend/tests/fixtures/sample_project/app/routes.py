from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import Base
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


def get_db():
    raise NotImplementedError("Wired by the application in the fixture")


@router.get("/{user_id}")
def read_user(user_id: int, db: Session = Depends(get_db)):
    user = user_service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return {"id": user.id, "email": user.email}


@router.post("/")
def create_user(payload: dict, db: Session = Depends(get_db)):
    user = user_service.create_user(db, payload["email"], payload["password"])
    return {"id": user.id}


@router.get("/{user_id}/posts")
def list_user_posts(user_id: int, db: Session = Depends(get_db)):
    posts = user_service.list_posts(db, user_id)
    return [{"id": post.id, "title": post.title} for post in posts]
