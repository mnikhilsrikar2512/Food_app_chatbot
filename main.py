from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from chatbot_logic import process_message

# -------------------------------------------------
# FastAPI App
# -------------------------------------------------

app = FastAPI(title="Foodnyle Website Chatbot")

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
    message: str


# -------------------------------------------------
# Chat Endpoint
# -------------------------------------------------

@app.post("/chat")
def chat(req: ChatRequest):
    reply = process_message(req.message)
    return {"reply": reply}

# -------------------------------------------------
# Health Check (optional but useful)
# -------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}
