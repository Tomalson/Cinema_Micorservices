from collections.abc import Generator
from datetime import timedelta

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

import auth
import models
from database import SessionLocal, engine


def ensure_role_column() -> None:
    # SQLite files created before RBAC rollout may miss this column.
    with engine.begin() as connection:
        columns = connection.execute(text("PRAGMA table_info(users)")).fetchall()
        column_names = {column[1] for column in columns}
        if "role" not in column_names:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'")
            )


models.Base.metadata.create_all(bind=engine)
ensure_role_column()

app = FastAPI(root_path="/api/auth")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UserRegister(BaseModel):
    username: str
    password: str
    role: str = "user"


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserRoleUpdate(BaseModel):
    role: str


class UserRoleResponse(BaseModel):
    id: int
    username: str
    role: str


class UserMaskedOut(BaseModel):
    id: int
    username: str
    role: str
    hashed_password: str


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegister, db: Session = Depends(get_db)) -> dict[str, str]:
    existing_user = db.query(models.User).filter(models.User.username == payload.username).first()
    if existing_user is not None:
        raise HTTPException(status_code=400, detail="Username already registered")

    hashed_password = auth.get_password_hash(payload.password)
    new_user = models.User(
        username=payload.username,
        hashed_password=hashed_password,
        role=payload.role,
    )
    db.add(new_user)
    db.commit()

    return {"message": "User registered successfully"}


@app.post("/login", response_model=TokenResponse)
def login_user(payload: UserLogin, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.query(models.User).filter(models.User.username == payload.username).first()
    if user is None or not auth.verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    token = auth.create_access_token(
        data={"sub": user.username, "role": user.role},
        expires_delta=timedelta(minutes=30),
    )
    return TokenResponse(access_token=token)


@app.get("/users", response_model=list[UserMaskedOut])
def list_users(db: Session = Depends(get_db)) -> list[UserMaskedOut]:
    users = db.query(models.User).all()
    return [
        UserMaskedOut(
            id=user.id,
            username=user.username,
            role=user.role,
            hashed_password="######",
        )
        for user in users
    ]


@app.patch("/users/{user_id}/role", response_model=UserRoleResponse)
@app.put("/users/{user_id}/role", response_model=UserRoleResponse)
def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
) -> UserRoleResponse:
    role = payload.role.strip().lower()
    if role not in {"user", "admin"}:
        raise HTTPException(status_code=400, detail="Dozwolone role: user, admin")

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    user.role = role
    db.commit()
    db.refresh(user)

    return UserRoleResponse(id=user.id, username=user.username, role=user.role)
