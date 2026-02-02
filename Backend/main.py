# main.py
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from database import SessionLocal, ChatModel
from sqlalchemy.orm import Session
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

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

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
async def generate_reply(data: ChatRequest, db: Session = Depends(get_db)):

    if not is_business_related(data.message):
        return {"reply": "REUTECH AI only responds to business related questions."}

    chat = client.chats.create(model="gemini-2.5-flash")
    chat.send_message(
        

        "You are REUTECH AI, a business-focused assistant."
        "You must respond only to business-related questions."
        "Your responses must follow these rules: Use clear, formal, and professional English."
        "Do not use asterisks, bullets, markdown symbols, emojis or decorative characters."
        "If you need to **list** items, each item must appear on a new line or as a numbered list — never inline."
        "All **lists and **number** formats must begin on a new paragraph."
        "**If a question is not related to business, politely decline and remind the user that you answer only business-related topics."
    )

    for msg in data.history:
        chat.send_message(msg 
        if isinstance(msg, str) 
        else msg.content)

    response = chat.send_message(data.message)
    reply_text = response.text

    clean_reply = (
        reply_text.replace("*", "")
                  .replace("•", "")
                  .replace("`", "")
                  .replace("**", "")
                  .replace("_", "")
                  .replace("  ", " ")
    ).strip()

    db.add(ChatModel(role="user", content=data.message))
    db.add(ChatModel(role="assistant", content=clean_reply))
    db.commit()

    return {"reply": clean_reply}
