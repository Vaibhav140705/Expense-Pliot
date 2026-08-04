from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserRegister

from app.core.security import (
    create_access_token,
    verify_password,
)


class AuthService:

    @staticmethod
    def register(
        db: Session,
        user: UserRegister,
    ) -> User:

        existing = (
            db.query(User)
            .filter(User.email == user.email)
            .first()
        )

        if existing:
            raise ValueError("Email already registered")

        db_user = User(
            name=user.name,
            email=user.email,
            password_hash=hash_password(user.password),
        )

        db.add(db_user)

        db.commit()

        db.refresh(db_user)

        return db_user
    
    @staticmethod
    def login(
        db: Session,
        email: str,
        password: str,
    ) -> str:

        user = (
            db.query(User)
            .filter(User.email == email)
            .first()
        )

        if not user:
            raise ValueError("Invalid email or password")

        if not verify_password(
            password,
            user.password_hash,
        ):
            raise ValueError("Invalid email or password")

        token = create_access_token(
            {
                "sub": str(user.id),
            }
        )

        return token