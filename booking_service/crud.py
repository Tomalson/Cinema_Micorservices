from sqlalchemy.orm import Session

import models
import schemas


def get_booking(db: Session, booking_id: int) -> models.Booking | None:
    return db.query(models.Booking).filter(models.Booking.id == booking_id).first()


def get_bookings(db: Session, skip: int = 0, limit: int = 100) -> list[models.Booking]:
    return db.query(models.Booking).offset(skip).limit(limit).all()


def create_booking(db: Session, booking: schemas.BookingCreate) -> models.Booking:
    db_booking = models.Booking(
        user_name=booking.user_name,
        movie_id=booking.movie_id,
        status="CONFIRMED",
    )
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    return db_booking


def delete_booking(db: Session, booking_id: int) -> bool:
    db_booking = get_booking(db=db, booking_id=booking_id)
    if db_booking is None:
        return False

    db.delete(db_booking)
    db.commit()
    return True


def cancel_booking(db: Session, booking_id: int) -> models.Booking | None:
    db_booking = get_booking(db=db, booking_id=booking_id)
    if db_booking is None:
        return None

    db_booking.status = "CANCELLED"
    db.commit()
    db.refresh(db_booking)
    return db_booking
