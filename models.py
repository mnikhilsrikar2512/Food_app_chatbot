from pydantic import BaseModel
from typing import List, Optional

class ChatRequest(BaseModel):
    user_message: str
    session_id: Optional[str] = "guest"

class FoodItem(BaseModel):
    name: str
    price: float
    quantity: int

class OrderRequest(BaseModel):
    items: List[FoodItem]
    delivery_address: str

class ChatResponse(BaseModel):
    reply: str
    intent: str
    item_id: Optional[int] = None  # Helps .NET navigate to specific items