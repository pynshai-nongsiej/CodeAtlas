from sqlalchemy.orm import Session

from app.models import Post, User


def create_user(db: Session, email: str, hashed_password: str) -> User:
    user = User(email=email, hashed_password=hashed_password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def create_post(db: Session, user_id: int, title: str, body: str | None = None) -> Post:
    post = Post(user_id=user_id, title=title, body=body)
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


def list_posts(db: Session, user_id: int) -> list[Post]:
    return db.query(Post).filter(Post.user_id == user_id).all()
