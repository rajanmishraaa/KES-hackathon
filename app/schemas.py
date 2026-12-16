from datetime import datetime
from pydantic import BaseModel, Field


class UserOut(BaseModel):
    id: int
    name: str
    role: str


class ListingCreate(BaseModel):
    donor_id: int = Field(..., gt=0)
    food: str = Field(..., min_length=1)
    total: int = Field(..., gt=0)
    diet: str = Field(..., min_length=1)
    location: str = Field(..., min_length=1)
    allergens: list[str] | None = None
    allergens_unknown: bool = False
    expires_at: datetime


class ListingOut(BaseModel):
    id: int
    donor_id: int
    donor_name: str = ""
    food: str
    total: int
    remaining: int
    diet: str
    location: str
    allergens: list[str] | None
    allergens_unknown: bool
    expires_at: str


class ListingParseRequest(BaseModel):
    text: str = Field(..., min_length=1)


class ListingParseOut(BaseModel):
    food: str | None = None
    total: int | None = None
    diet: str | None = None
    location: str | None = None
    expires_at: str | None = None
    allergens: list[str] | None = None
    allergens_unknown: bool = True
    source: str
    warning: str | None = None


class ClaimCreate(BaseModel):
    listing_id: int = Field(..., gt=0)
    claimer_id: int = Field(..., gt=0)
    qty: int = Field(..., gt=0)


class ClaimOut(BaseModel):
    id: int
    listing_id: int
    claimer_id: int
    qty: int
    pickup_code: str
    status: str
    created_at: str
    hold_until: str
    food: str = ""
    location: str = ""
    claimer_name: str = ""
    donor_name: str = ""


class ClaimVerify(BaseModel):
    donor_id: int = Field(..., gt=0)
    pickup_code: str = Field(..., min_length=1)


class TopDonor(BaseModel):
    donor_id: int
    name: str
    meals_saved: int


class StatsOut(BaseModel):
    meals_saved: int
    meals_recovered_from_no_shows: int
    top_donors: list[TopDonor]
