from sqlalchemy import Column, String, Float, Integer, Boolean, ForeignKey, ARRAY
from database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String)
    city = Column(String)
    cuisine = Column(String)
    description = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean)
    price_band = Column(Integer)


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(String, ForeignKey("restaurants.id"))
    name = Column(String)
    veg_type = Column(String)
    jain_friendly = Column(Boolean)
    spice_level = Column(Integer)
    allergens = Column(ARRAY(String))
    price = Column(Float)
    prep_minutes = Column(Integer)
    rating = Column(Float)
