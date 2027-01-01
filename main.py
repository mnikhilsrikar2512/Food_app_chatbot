from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from auth import customer
from chatbot_logic import RESTAURANT_NAME, process_message

# -------------------------------------------------
# FastAPI App
# -------------------------------------------------

app = FastAPI(title=f"{RESTAURANT_NAME} Website Chatbot")

# -------------------------------------------------
# CORS (Allow frontend access)
# -------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------
# Request Model
# -------------------------------------------------

class ChatRequest(BaseModel):
    message: str = Field(max_length=100_000)  # the customer's words plus the whole menu


# -------------------------------------------------
# Chat Endpoint
# -------------------------------------------------

@app.post("/chat", dependencies=[Depends(customer)])
def chat(req: ChatRequest):
    reply = process_message(req.message)
    return {"reply": reply}

# -------------------------------------------------
# Health Check (optional but useful)
# -------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}
