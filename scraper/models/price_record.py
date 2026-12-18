from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass
class PriceRecord:

    recorded_at: datetime
    price: Decimal
