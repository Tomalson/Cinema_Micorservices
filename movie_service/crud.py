from typing import Optional

from sqlalchemy.orm import Session

import models
import schemas


def get_movie(db: Session, movie_id: int) -> Optional[models.Movie]:
    return db.query(models.Movie).filter(models.Movie.id == movie_id).first()


def get_movies(db: Session, skip: int = 0, limit: int = 100) -> list[models.Movie]:
    return db.query(models.Movie).offset(skip).limit(limit).all()


def create_movie(db: Session, movie: schemas.MovieCreate) -> models.Movie:
    db_movie = models.Movie(
        title=movie.title,
        director=movie.director,
        release_year=movie.release_year,
        description=movie.description,
    )
    db.add(db_movie)
    db.commit()
    db.refresh(db_movie)
    return db_movie


def update_movie(
    db: Session,
    movie_id: int,
    movie_data: schemas.MovieCreate,
) -> Optional[models.Movie]:
    db_movie = get_movie(db, movie_id)
    if db_movie is None:
        return None

    db_movie.title = movie_data.title
    db_movie.director = movie_data.director
    db_movie.release_year = movie_data.release_year
    db_movie.description = movie_data.description

    db.commit()
    db.refresh(db_movie)
    return db_movie


def delete_movie(db: Session, movie_id: int) -> bool:
    db_movie = get_movie(db, movie_id)
    if db_movie is None:
        return False

    db.delete(db_movie)
    db.commit()
    return True
