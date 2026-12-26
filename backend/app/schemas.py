from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


class UserSignup(BaseModel):
    email: str
    password: str = Field(min_length=6)
    name: str = "Foodie"
    city: str = "Bengaluru"
    address_line: str = "City Centre"
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: Literal["veg", "nonveg", "jain", "eggetarian"] = "veg"
    allergens: List[str] = Field(default_factory=list)
    default_budget: Optional[int] = Field(default=None, ge=1)


class UserLogin(BaseModel):
    email: str
    password: str


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    address_line: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: Optional[Literal["veg", "nonveg", "jain", "eggetarian"]] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[int] = Field(default=None, ge=1)


class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    name: str
    city: str
    address_line: str
    lat: float
    lng: float
    diet: str
    allergens: List[str]
    default_budget: Optional[int] = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileOut


class EvalTokenIn(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: List[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: Optional[int] = Field(default=500, ge=1)


class EvalTokenOut(BaseModel):
    token: str


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    open_now: bool
    price_band: int
    distance_km: float
    eta_minutes: int


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: Optional[int] = None


class AddToCartIn(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)
    extra_allergens: List[str] = Field(default_factory=list)
    budget_limit: Optional[int] = Field(default=None, ge=1)


class UpdateCartItemIn(BaseModel):
    quantity: int = Field(ge=0, le=20)
    extra_allergens: List[str] = Field(default_factory=list)
    budget_limit: Optional[int] = Field(default=None, ge=1)


class PreviewOrderIn(BaseModel):
    extra_allergens: List[str] = Field(default_factory=list)
    budget_limit: Optional[int] = Field(default=None, ge=1)


class PlaceOrderIn(BaseModel):
    confirmation_id: str
    high_value_confirmed: bool = False
    extra_allergens: List[str] = Field(default_factory=list)
    budget_limit: Optional[int] = Field(default=None, ge=1)
