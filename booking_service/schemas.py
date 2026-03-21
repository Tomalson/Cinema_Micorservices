from pydantic import BaseModel, ConfigDict


class BookingCreate(BaseModel):
    user_name: str
    movie_id: int


class BookingOut(BaseModel):
    id: int
    user_name: str
    movie_id: int
    status: str

    model_config = ConfigDict(from_attributes=True)


class CheckoutResponse(BaseModel):
    checkout_url: str
