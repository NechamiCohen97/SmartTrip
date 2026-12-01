from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


# Activity extracted from user input
class ExtractedActivity(BaseModel):
    name: str
    start_time: str | None = None
    end_time: str | None = None
    duration_minutes: int | None = Field(default=None, gt=0)
    part_of_day: str | None = None
    location: str | None = None
    cost: float | None = Field(default=None, ge=0)
    activity_type: Literal[
        "indoor", "outdoor", "unknown"
    ] = "unknown"


# Activity managed by the application
class Activity(ExtractedActivity):
    id: str = Field(default_factory=lambda: str(uuid4()))
    completed: bool = False
    attraction_id: str | None = None


# Day extracted from user input
class ExtractedDayPlan(BaseModel):
    day_number: int = Field(ge=1)
    date: str | None = None
    activities: list[ExtractedActivity]


# Day managed by the application
class DayPlan(BaseModel):
    day_number: int = Field(ge=1)
    date: str | None = None
    activities: list[Activity]


# Trip constraints and preferences
class TripConstraints(BaseModel):
    participants: int | None = Field(default=None, ge=1)
    total_budget: float | None = Field(default=None, ge=0)
    daily_budget: float | None = Field(default=None, ge=0)
    preferences: list[str] = Field(default_factory=list)


# Structured output from the AI model
class ExtractedItinerary(BaseModel):
    destination: str | None = None
    days: list[ExtractedDayPlan]
    constraints: TripConstraints = Field(
        default_factory=TripConstraints
    )


# Complete itinerary managed by the application
class Itinerary(BaseModel):
    destination: str | None = None
    days: list[DayPlan]
    constraints: TripConstraints = Field(
        default_factory=TripConstraints
    )


# Attraction from the local database
class Attraction(BaseModel):
    id: str
    name: str
    region: Literal[
        "kinneret",
        "lower_galilee",
        "upper_galilee"
    ]
    category: str
    is_indoor: bool
    price_per_person: float = Field(ge=0)
    duration_minutes: int = Field(gt=0)
    opening_time: str
    closing_time: str
    effort_level: Literal["low", "medium", "high"]
    tags: list[str] = Field(default_factory=list)