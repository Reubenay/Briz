from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from dotenv import load_dotenv
from typing import List, Union
import os

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatMessage(BaseModel):
    role: str 
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[Union[str, ChatMessage]] = [] 

def is_business_related(text: str) -> bool:
    keywords = [
        "business", "startup", "entrepreneur", "market", "customer", "sales",
        "growth", "marketing", "finance", "revenue", "profit", "management",
        "investment", "branding", "product", "funding", "strategy", "operations",
        "accounting", "hr", "human resource"
    ]
    return any(k in text.lower() for k in keywords)

@app.post("/api/chat")
async def generate_reply(data: ChatRequest):

    if not is_business_related(data.message):
        return {"reply": "❗ ReubenBot only answers business-related questions."}

    chat = client.chats.create(model="gemini-2.5-flash")

    chat.send_message("You are ReubenBot, a business-focused AI assistant. Only answer business questions.")

    for msg in data.history:
        if isinstance(msg, str): 
            chat.send_message({"role": "user", "parts": [{"text": msg}]})
        else: 
            role = "user" if msg.role.lower() == "user" else "assistant"
            chat.send_message({"role": role, "parts": [{"text": msg.content}]})

    response = chat.send_message({"role": "user", "parts": [{"text": data.message}]})

    return {"reply": response.text}
