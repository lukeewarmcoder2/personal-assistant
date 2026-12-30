# app/api/auth.py
# API router for User Authentication

from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, status
from app.core.auth_db import register_user, verify_credentials, create_session

router = APIRouter()

class AuthRequest(BaseModel):
    username: str
    password: str

@router.post("/register")
def register(req: AuthRequest):
    if not req.username or not req.password:
        raise HTTPException(status_code=400, detail="Username and password required")
    if len(req.password) < 4:
        raise HTTPException(status_code=400, detail="Password too short")
        
    success = register_user(req.username, req.password)
    if not success:
        raise HTTPException(status_code=400, detail="Username already exists")
    
    return {"status": "success", "message": "User registered successfully"}

@router.post("/login")
def login(req: AuthRequest):
    if not verify_credentials(req.username, req.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    token = create_session(req.username)
    return {
        "status": "success", 
        "token": token,
        "username": req.username,
        "message": "Logged in successfully"
    }
