from collections.abc import Generator
import json

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
import redis
from sqlalchemy.orm import Session

import crud
import models
import schemas
from database import SessionLocal, engine

SECRET_KEY = "super_tajny_klucz_zmien_to_na_produkcji"
ALGORITHM = "HS256"
CACHE_KEY_MOVIES = "movies_cache"
security = HTTPBearer()
redis_client = redis.Redis(host="redis", port=6379, db=0, decode_responses=True)

models.Base.metadata.create_all(bind=engine)

app = FastAPI(root_path="/api/movies")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_jwt(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError) as exc:
        raise HTTPException(
            status_code=401,
            detail="Nieprawidłowy lub wygasły token",
        ) from exc


def require_admin(payload: dict = Depends(verify_jwt)) -> dict:
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Brak uprawnień administratora")
    return payload


def get_movies_from_cache() -> list[dict] | None:
    try:
        cached_movies = redis_client.get(CACHE_KEY_MOVIES)
        if not cached_movies:
            return None
        return json.loads(cached_movies)
    except (redis.RedisError, json.JSONDecodeError):
        return None


def set_movies_cache(movies: list[schemas.Movie]) -> None:
    try:
        serialized_movies = [
            schemas.Movie.model_validate(movie).model_dump() for movie in movies
        ]
        redis_client.set(CACHE_KEY_MOVIES, json.dumps(serialized_movies), ex=60)
    except (redis.RedisError, TypeError, ValueError):
        # Cache should not break the API response path.
        return


def invalidate_movies_cache() -> None:
    try:
        redis_client.delete(CACHE_KEY_MOVIES)
    except redis.RedisError:
        # Write operations should succeed even when Redis is unavailable.
        return


@app.get("/movies/", response_model=list[schemas.Movie])
def read_movies(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[schemas.Movie]:
    cached_movies = get_movies_from_cache()
    if cached_movies is not None:
        return cached_movies

    movies = crud.get_movies(db=db, skip=skip, limit=limit)
    set_movies_cache(movies)
    return movies


@app.get("/movies/{movie_id}", response_model=schemas.Movie)
def read_movie(movie_id: int, db: Session = Depends(get_db)) -> schemas.Movie:
    db_movie = crud.get_movie(db=db, movie_id=movie_id)
    if db_movie is None:
        raise HTTPException(status_code=404, detail="Movie not found")
    return db_movie


@app.post("/movies/", response_model=schemas.Movie, status_code=201)
def create_movie(
    movie: schemas.MovieCreate,
    db: Session = Depends(get_db),
    user_data: dict = Depends(require_admin),
) -> schemas.Movie:
    created_movie = crud.create_movie(db=db, movie=movie)
    invalidate_movies_cache()
    return created_movie


@app.put("/movies/{movie_id}", response_model=schemas.Movie)
def update_movie(
    movie_id: int,
    movie: schemas.MovieCreate,
    db: Session = Depends(get_db),
    user_data: dict = Depends(require_admin),
) -> schemas.Movie:
    updated_movie = crud.update_movie(db=db, movie_id=movie_id, movie_data=movie)
    if updated_movie is None:
        raise HTTPException(status_code=404, detail="Movie not found")
    invalidate_movies_cache()
    return updated_movie


@app.delete("/movies/{movie_id}", status_code=204)
def delete_movie(
    movie_id: int,
    db: Session = Depends(get_db),
    user_data: dict = Depends(require_admin),
) -> None:
    deleted = crud.delete_movie(db=db, movie_id=movie_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Movie not found")
    invalidate_movies_cache()
