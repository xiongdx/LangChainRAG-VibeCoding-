"""通用 Pydantic Schemas"""

from pydantic import BaseModel


class PaginationParams(BaseModel):
    page: int = 1
    size: int = 20
