from typing import Annotated
from pydantic import Field

Quantity=Annotated[int,Field(ge=1,le=100)]
Price=Annotated[float,Field(gt=0)]
Minutes=Annotated[int,Field(gt=0)]
Spice=Annotated[int,Field(ge=0,le=5)]
Rating=Annotated[float,Field(ge=0,le=5)]
Band=Annotated[int,Field(ge=1,le=4)]
Limit=Annotated[int,Field(ge=1,le=30)]
