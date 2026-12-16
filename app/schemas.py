from datetime import datetime
from typing import Literal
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
    photo_path: str | None = None
    included_items: list[str] | None = None
    calories: int | None = Field(default=None, ge=0, le=3000)
    protein_g: float | None = Field(default=None, ge=0, le=250)
    carbs_g: float | None = Field(default=None, ge=0, le=400)
    fat_g: float | None = Field(default=None, ge=0, le=200)
    nutrition_source: Literal["ai", "donor"] | None = None


class ListingOut(BaseModel):
    id: int
    donor_id: int
    donor_name: str = ""
    donor_average_rating: float | None = None
    donor_rating_count: int = 0
    food: str
    total: int
    remaining: int
    diet: str
    location: str
    allergens: list[str] | None
    allergens_unknown: bool
    expires_at: str
    photo_path: str | None = None
    included_items: list[str] = Field(default_factory=list)
    is_expired: bool = False
    calories: int | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    nutrition_source: str | None = None


class NutritionEstimateRequest(BaseModel):
    food: str = Field(..., min_length=1)
    diet: str | None = None
    included_items: list[str] = Field(default_factory=list)


class NutritionEstimateOut(BaseModel):
    calories: int | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    available: bool = False
    source: str
    warning: str | None = None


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
    included_items: list[str] = Field(default_factory=list)
    source: str
    warning: str | None = None
    api_error: str | None = None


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
    donor_id: int | None = None
    donor_name: str = ""
    feedback_rating: int | None = None
    feedback_comment: str | None = None
    feedback_created_at: str | None = None


class ClaimVerify(BaseModel):
    donor_id: int = Field(..., gt=0)
    pickup_code: str = Field(..., min_length=1)


class ClaimCancel(BaseModel):
    claimer_id: int = Field(..., gt=0)


class FeedbackCreate(BaseModel):
    claimer_id: int = Field(..., gt=0)
    rating: int = Field(..., ge=1, le=5)
    comment: str | None = Field(default=None, max_length=300)


class FeedbackOut(BaseModel):
    id: int
    claim_id: int
    listing_id: int
    donor_id: int
    rating: int
    comment: str | None = None
    created_at: str


class RecentDonorComment(BaseModel):
    id: int
    food: str
    rating: int
    comment: str
    created_at: str


class DonorProfileOut(BaseModel):
    donor_id: int
    donor_name: str
    listings_posted: int
    meals_listed: int
    meals_given: int
    average_rating: float | None = None
    rating_count: int
    recent_comments: list[RecentDonorComment]


class TopDonor(BaseModel):
    donor_id: int
    name: str
    meals_saved: int


class StatsOut(BaseModel):
    meals_saved: int
    meals_recovered_from_no_shows: int
    top_donors: list[TopDonor]


class DonorListingSummary(BaseModel):
    id: int
    food: str
    total: int
    remaining: int
    diet: str
    location: str
    allergens: list[str] | None
    allergens_unknown: bool
    expires_at: str
    status: str
    photo_path: str | None = None
    included_items: list[str] = Field(default_factory=list)


class DonorDashboardOut(BaseModel):
    donor_id: int
    donor_name: str
    open_listings: int
    portions_reserved: int
    meals_collected: int
    portions_returned: int
    listings: list[DonorListingSummary]
    profile: DonorProfileOut


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: list[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    reply: str
    model: str
    source: str
    api_error: str | None = None
