from abc import ABC, abstractmethod
from scraper.models.product import Product

class BaseProvider(ABC):

    @abstractmethod
    def search(self, keyword: str) -> list[Product]:
        pass
