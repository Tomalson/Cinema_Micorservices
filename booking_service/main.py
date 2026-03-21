from collections.abc import Generator
import json
import os

import httpx
import pika
import stripe
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

import crud
import models
import schemas
from database import SessionLocal, engine

MOVIE_SERVICE_URL = "http://host.docker.internal:8000"
RABBITMQ_HOST = "rabbitmq"
NOTIFICATIONS_QUEUE = "ticket_notifications"
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")

stripe.api_key = STRIPE_SECRET_KEY

models.Base.metadata.create_all(bind=engine)


def ensure_booking_schema() -> None:
    with engine.begin() as connection:
        columns = [
            row[1] for row in connection.execute(text("PRAGMA table_info(bookings)")).fetchall()
        ]
        if "stripe_session_id" not in columns:
            connection.execute(text("ALTER TABLE bookings ADD COLUMN stripe_session_id VARCHAR"))


ensure_booking_schema()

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


@app.post("/bookings/", status_code=201, response_model=schemas.CheckoutResponse)
async def create_booking(
    booking: schemas.BookingCreate,
    db: Session = Depends(get_db),
) -> schemas.CheckoutResponse:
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

    db_booking = models.Booking(
        user_name=booking.user_name,
        movie_id=booking.movie_id,
        status="PENDING",
    )
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)

    try:
        if not STRIPE_SECRET_KEY:
            raise HTTPException(status_code=500, detail="STRIPE_SECRET_KEY nie jest ustawiony")

        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": "pln",
                        "unit_amount": 2500,
                        "product_data": {
                            "name": f"Film {booking.movie_id}",
                        },
                    },
                    "quantity": 1,
                }
            ],
            mode="payment",
            success_url="http://localhost:8080/api/bookings/success?session_id={CHECKOUT_SESSION_ID}",
            cancel_url="http://localhost:8080/api/bookings/cancel",
            metadata={"booking_id": str(db_booking.id)},
        )

        db_booking.stripe_session_id = session.id
        db.commit()
        db.refresh(db_booking)

        return schemas.CheckoutResponse(checkout_url=session.url)
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Create booking error: {exc}")
        raise HTTPException(status_code=500, detail=f"Błąd: {str(exc)}") from exc


@app.get("/success")
def success(session_id: str, db: Session = Depends(get_db)) -> dict:
    try:
        session = stripe.checkout.Session.retrieve(session_id)
    except stripe.error.StripeError as exc:
        raise HTTPException(status_code=500, detail=f"Stripe error: {str(exc)}") from exc

    if session.payment_status == "paid":
        booking_id = int(session.metadata.get("booking_id", 0))
        db_booking = crud.get_booking(db=db, booking_id=booking_id)

        if db_booking:
            db_booking.status = "PAID"
            db.commit()
            db.refresh(db_booking)

            try:
                connection = pika.BlockingConnection(
                    pika.ConnectionParameters(host=RABBITMQ_HOST)
                )
                channel = connection.channel()
                channel.queue_declare(queue=NOTIFICATIONS_QUEUE, durable=True)

                event_payload = json.dumps(
                    {
                        "booking_id": db_booking.id,
                        "movie_id": db_booking.movie_id,
                        "status": db_booking.status,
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

        return {"message": "Płatność zakończona sukcesem!"}
    else:
        raise HTTPException(status_code=400, detail="Płatność nie została zatwierdzena")


@app.get("/cancel")
def cancel() -> dict:
    return {"message": "Płatność anulowana"}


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
