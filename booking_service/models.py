from sqlalchemy import Column, Integer, String

from database import Base


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    user_name = Column(String, nullable=False)
    movie_id = Column(Integer, nullable=False)
    status = Column(String, default="PENDING")
    stripe_session_id = Column(String, nullable=True)
