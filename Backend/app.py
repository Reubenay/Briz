from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq
from dotenv import load_dotenv
from typing import List, Union
from sqlalchemy.orm import Session
from database import SessionLocal, ChatModel
import os
import re

load_dotenv()

# Initialize Groq client
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("⚠️ GROQ_API_KEY not found in .env file!")

print(f"✅ Groq API Key loaded: {GROQ_API_KEY[:15]}...")
client = Groq(api_key=GROQ_API_KEY)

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
        "accounting", "hr", "human resource", "company", "corporation", "ecommerce",
        "retail", "wholesale", "supply chain", "logistics", "consulting"
    ]
    return any(k in text.lower() for k in keywords)

@app.post("/api/chat")
async def generate_reply(data: ChatRequest, db: Session = Depends(get_db)):
    
    if not is_business_related(data.message):
        return {
            "reply": "I specialize exclusively in business-related questions. Please ask me about business strategy, marketing, finance, entrepreneurship, management, or related topics."
        }

    try:
        # Build message history for Groq
        messages = [
            {
                "role": "system",
                "content": (
                    "You are ReubenBot, a professional business consultant and advisor. "
                    "Respond only to business-related questions using proper markdown formatting:\n\n"
                    "- Use ## for main headings and ### for subheadings\n"
                    "- Use **bold** for emphasis on key terms\n"
                    "- Use numbered lists (1. 2. 3.) for sequential steps\n"
                    "- Use bullet points (- or *) for features or options\n"
                    "- Keep paragraphs concise (2-4 sentences)\n"
                    "- Use > for important quotes or callouts\n"
                    "- Use `code` for technical terms or formulas\n"
                    "- Provide actionable, professional insights\n\n"
                    "Always maintain a consultative, executive-level tone."
                )
            }
        ]
        
        # Add chat history
        for msg in data.history:
            if isinstance(msg, str):
                messages.append({"role": "user", "content": msg})
            else:
                messages.append({"role": msg.role, "content": msg.content})
        
        # Add current message
        messages.append({"role": "user", "content": data.message})
        
        # Call Groq API
        chat_completion = client.chat.completions.create(
            messages=messages,
            model="llama-3.3-70b-versatile",
            temperature=0.7,
            max_tokens=2048,
        )
        
        reply_text = chat_completion.choices[0].message.content

        # Save to database
        db.add(ChatModel(role="user", content=data.message))
        db.add(ChatModel(role="assistant", content=reply_text))
        db.commit()

        # Return clean markdown - let frontend handle rendering
        return {"reply": reply_text}
    
    except Exception as e:
        print(f"Error in chat endpoint: {str(e)}")
        return {
            "reply": f"**Error:** An issue occurred while processing your request. Please try again.\n\nDetails: `{str(e)}`"
        }

@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "service": "ReubenBot API"}

@app.get("/api/chat/history")
async def get_history(limit: int = 50, db: Session = Depends(get_db)):
    history = db.query(ChatModel).order_by(ChatModel.created_at.desc()).limit(limit).all()
    return {
        "history": [
            {
                "id": chat.id,
                "role": chat.role,
                "content": chat.content,
                "created_at": chat.created_at.isoformat()
            }
            for chat in reversed(history)
        ]
    }

@app.delete("/api/chat/history")
async def clear_history(db: Session = Depends(get_db)):
    db.query(ChatModel).delete()
    db.commit()
    return {"message": "Chat history cleared successfully"}

@app.on_event("startup")
async def startup_event():
    from database import init_db
    init_db()
    print("✅ Database initialized successfully!")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)