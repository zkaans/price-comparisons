"""Wire models. All prices use a single currency (TRY)."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    PlainSerializer,
    PositiveInt,
    SecretStr,
)

Money = Annotated[
    Decimal,
    Field(gt=0, max_digits=14, decimal_places=2, allow_inf_nan=False),
    PlainSerializer(lambda x: format(x, ".2f"), return_type=str, when_used="json"),
]
Total = Annotated[
    Decimal,
    Field(gt=0, max_digits=22, decimal_places=2),
    PlainSerializer(lambda x: format(x, ".2f"), return_type=str, when_used="json"),
]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Credentials(Body):
    email: EmailStr = Field(examples=["student@example.com"])
    password: SecretStr = Field(
        min_length=1, max_length=128, examples=["Demo-pass-123"]
    )


class Register(Credentials):
    password: SecretStr = Field(
        min_length=10, max_length=128, examples=["Demo-pass-123"]
    )


class User(BaseModel):
    id: PositiveInt
    email: EmailStr
    role: Literal["user", "admin"]
    full_name: str | None = None


class ProfileUpdate(Body):
    full_name: str = Field(min_length=1, max_length=120)


class LiveOffer(Body):
    store: str = Field(min_length=1, max_length=100)
    price: Money
    url: HttpUrl


class LiveImport(Body):
    name: str = Field(min_length=2, max_length=255)
    category_id: PositiveInt = 1
    brand: str = Field("", max_length=100)
    image_url: HttpUrl | None = None
    offers: list[LiveOffer] = Field(min_length=1, max_length=30)


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class Category(BaseModel):
    id: PositiveInt
    name: str


class Listing(BaseModel):
    listing_id: PositiveInt
    store_id: PositiveInt
    store: str
    url: HttpUrl
    current_price: Money | None
    in_stock: bool
    is_active: bool
    available: bool
    difference_pct: Decimal | None = None


class Product(BaseModel):
    id: PositiveInt
    name: str
    brand: str
    model_code: str
    category_id: PositiveInt
    category: str
    image_url: HttpUrl | None = None
    description: str = ""
    min_price: Money | None
    available: bool
    cheapest: Listing | None


class Page(BaseModel):
    items: list[Product]
    page: int
    page_size: int
    total: int


class Detail(Product):
    specs: dict
    listings: list[Listing]


class Comparison(BaseModel):
    cheapest: Listing | None
    listings: list[Listing]
    top: list[Listing]


class Point(BaseModel):
    listing_id: PositiveInt
    store: str
    recorded_at: AwareDatetime
    price: Money


class Item(Body):
    listing_id: int = Field(strict=True, gt=0, examples=[12])
    quantity: int = Field(strict=True, ge=1, le=1000, examples=[2])


class Checkout(Body):
    items: list[Item] = Field(min_length=1, max_length=100)


class Line(BaseModel):
    listing_id: PositiveInt
    quantity: PositiveInt
    product_name: str
    store: str
    unit_price: Money
    line_total: Total


Status = Literal["PENDING", "CONFIRMED", "SHIPPED", "DELIVERED", "CANCELLED"]


class Change(Body):
    status: Status = Field(examples=["CONFIRMED"])


class Order(BaseModel):
    id: PositiveInt
    created_at: AwareDatetime
    status: Status
    total_amount: Total
    items: list[Line]


class Target(Body):
    product_id: PositiveInt = Field(strict=True, examples=[1])
    target_price: Money = Field(examples=["45000.00"])


class Alert(BaseModel):
    id: PositiveInt
    product_id: PositiveInt
    product_name: str
    target_price: Money
    is_triggered: bool


class Update(Body):
    new_price: Money = Field(examples=["44999.00"])


class Event(Update):
    event_id: str = Field(min_length=1, max_length=100)
    event: Literal["price_updated"]
    product_id: PositiveInt = Field(strict=True)
    listing_id: PositiveInt = Field(strict=True)
    store_id: PositiveInt = Field(strict=True)
    old_price: Money
    timestamp: AwareDatetime


class Notification(BaseModel):
    type: Literal["price_alert"] = "price_alert"
    alert_id: int
    product_id: int
    product_name: str
    target_price: Money
    current_price: Money
    message: str = "The product reached your target price."


class Error(BaseModel):
    detail: str
