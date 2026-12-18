from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Product:
    name: str
    price: str
    store: str
    currency: str = "TRY"
    url : str = ""
    image : str = ""
    normalized_price: Decimal | None = None
    condition: str = "unknown"
    listing_type: str = "unknown"