from pydantic import BaseModel, ConfigDict


class MovieBase(BaseModel):
    title: str
    director: str
    release_year: int
    description: str


class MovieCreate(MovieBase):
    pass


class Movie(MovieBase):
    id: int

    model_config = ConfigDict(from_attributes=True)
