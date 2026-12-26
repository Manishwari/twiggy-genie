import uuid
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

DietType = Literal["veg","jain","eggetarian","nonveg"]
CityType = Literal["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"]

class ProfileFields(BaseModel):
    city: CityType
    address: str | None = Field(None, max_length=500)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    diet: DietType = "nonveg"
    allergens: list[str] = Field(default_factory=list, max_length=30)
    budget: int = Field(500, gt=0, le=100000)
    @model_validator(mode="after")
    def coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Supply both latitude and longitude, or neither")
        return self

class UserRegister(ProfileFields):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1,max_length=128)

class UserResponse(ProfileFields):
    id: uuid.UUID
    name: str
    email: EmailStr
    model_config = ConfigDict(from_attributes=True)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class EvalTokenRequest(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list,max_length=30)
    city: CityType
    budget: int = Field(500, gt=0, le=100000)

class EvalTokenResponse(BaseModel):
    token: str
