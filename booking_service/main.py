from collections.abc import Generator
import json

import httpx
import pika
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

import crud
import models
import schemas
from database import SessionLocal, engine

MOVIE_SERVICE_URL = "http://host.docker.internal:8000"
RABBITMQ_HOST = "rabbitmq"
NOTIFICATIONS_QUEUE = "ticket_notifications"

models.Base.metadata.create_all(bind=engine)

app = FastAPI(root_path="/api/bookings")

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


@app.get("/bookings/", response_model=list[schemas.BookingOut])
def read_bookings(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[schemas.BookingOut]:
    return crud.get_bookings(db=db, skip=skip, limit=limit)


@app.post("/bookings/", response_model=schemas.BookingOut, status_code=201)
async def create_booking(
    booking: schemas.BookingCreate,
    db: Session = Depends(get_db),
) -> schemas.BookingOut:
    movie_url = f"{MOVIE_SERVICE_URL}/movies/{booking.movie_id}"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(movie_url)
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Movie Service niedostepny") from exc

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Taki film nie istnieje")

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Blad walidacji filmu w Movie Service")

    created_booking = crud.create_booking(db=db, booking=booking)

    # Broker failures should not block ticket sales.
    try:
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(host=RABBITMQ_HOST)
        )
        channel = connection.channel()
        channel.queue_declare(queue=NOTIFICATIONS_QUEUE, durable=True)

        event_payload = json.dumps(
            {
                "booking_id": created_booking.id,
                "movie_id": created_booking.movie_id,
                "status": created_booking.status,
            }
        )

        channel.basic_publish(
            exchange="",
            routing_key=NOTIFICATIONS_QUEUE,
            body=event_payload,
            properties=pika.BasicProperties(delivery_mode=2),
        )
        connection.close()
    except Exception as exc:
        print(f"RabbitMQ publish failed: {exc}")

    return created_booking


@app.patch("/bookings/{booking_id}/cancel", response_model=schemas.BookingOut)
def cancel_booking(booking_id: int, db: Session = Depends(get_db)) -> schemas.BookingOut:
    cancelled_booking = crud.cancel_booking(db=db, booking_id=booking_id)
    if cancelled_booking is None:
        raise HTTPException(status_code=404, detail="Rezerwacja nie istnieje")
    return cancelled_booking


@app.delete("/bookings/{booking_id}", status_code=204)
def delete_booking(booking_id: int, db: Session = Depends(get_db)) -> None:
    deleted = crud.delete_booking(db=db, booking_id=booking_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Rezerwacja nie istnieje")
