import os
import asyncio
import traceback
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from database import engine, Base, AsyncSessionLocal
import crud
from ai_service import generate_artifact, AIResponse
from models import Session as DBSession
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="iGate SiteBuilder")

# Add CORS middleware just in case
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CRITICAL_SCORE_THRESHOLD = int(os.getenv("CRITICAL_SCORE_THRESHOLD", 50))

@app.on_event("startup")
async def startup():
    print("STARTUP: Initializing database...")
    retries = 5
    while retries > 0:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            print("STARTUP: Database connected and tables created.")
            break
        except Exception as e:
            print(f"STARTUP ERROR: Database connection failed. Retrying in 5 seconds... ({retries} retries left)")
            retries -= 1
            await asyncio.sleep(5)

@app.get("/")
async def get():
    print("ROUTE: Serving index.html")
    return FileResponse("index.html")

@app.get("/app.js")
async def get_js():
    print("ROUTE: Serving app.js")
    return FileResponse("app.js")

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: int):
    await websocket.accept()
    print(f"WS: Client connected to session {session_id}")
    
    try:
        while True:
            # Re-open session for each message cycle to avoid poisoned transactions
            async with AsyncSessionLocal() as db:
                try:
                    session = await crud.get_session(db, session_id)
                    if not session:
                        session = await crud.create_session(db, session_id=session_id, title=f"Session {session_id}")
                        print(f"WS: Created new session {session.id}")
                except Exception as e:
                    print(f"WS ERROR during session lookup: {str(e)}")
                    await websocket.send_json({"error": f"Session error: {str(e)}"})
                    # Wait for next message or disconnect
                    data = await websocket.receive_text()
                    continue

                data = await websocket.receive_text()
                print(f"WS: Received prompt for session {session.id}: {data[:50]}...")
                
                # 1. Save user prompt to DB
                try:
                    await crud.create_message(db, session.id, "user", {"text": data})
                    print(f"WS: Saved user message to DB.")
                except Exception as e:
                    print(f"WS ERROR saving user message: {str(e)}")
                    await websocket.send_json({"error": f"Database error: {str(e)}"})
                    continue

                # Immediately inform user that AI is starting
                await websocket.send_json({
                    "status": "processing",
                    "message": "Agent is thinking...",
                    "attempt": 0
                })

                refinement_attempts = 0
                refinement_feedback = None
                
                while refinement_attempts < 3:
                    print(f"WS: Starting loop iteration. Attempt: {refinement_attempts}")
                    
                    # 2. Retrieve history for context
                    try:
                        history_objs = await crud.get_message_history(db, session.id)
                        history = [{"role": m.role, "content": m.content} for m in history_objs]
                        print(f"WS: History retrieved ({len(history)} messages).")
                    except Exception as e:
                        print(f"WS ERROR history retrieval: {str(e)}")
                        break

                    # 3. Call Gemini
                    try:
                        print(f"WS: Calling AI generate_artifact for session {session.id}...")
                        ai_response: AIResponse = await generate_artifact(history, refinement_feedback)
                        print(f"WS: AI responded successfully.")
                    except Exception as e:
                        print(f"WS ERROR calling AI: {str(e)}")
                        traceback.print_exc()
                        await websocket.send_json({"error": f"AI Error: {str(e)}"})
                        break
                    
                    # 4. Save AI response to DB
                    try:
                        ai_data = ai_response.model_dump()
                        await crud.create_message(db, session.id, "agent", ai_data)
                        print(f"WS: Saved AI response to DB.")
                    except Exception as e:
                        print(f"WS ERROR saving AI response: {str(e)}")
                    
                    # 5. Stream to WebSocket
                    try:
                        response_payload = ai_response.model_dump()
                        response_payload["attempt_count"] = refinement_attempts
                        await websocket.send_json(response_payload)
                        print(f"WS: Response sent to client.")
                    except Exception as e:
                        print(f"WS ERROR sending response: {str(e)}")
                        break
                    
                    # 6. Critic Loop Logic
                    if ai_response.is_review_phase:
                        if ai_response.critical_score < CRITICAL_SCORE_THRESHOLD and refinement_attempts < 2:
                            refinement_attempts += 1
                            refinement_feedback = ai_response.analysis_feedback
                            print(f"WS: Refinement triggered. Score: {ai_response.critical_score}")
                            await websocket.send_json({
                                "status": "refining",
                                "message": f"Critique Score: {ai_response.critical_score}. Refining design (Attempt {refinement_attempts}/2)...",
                                "score": ai_response.critical_score
                            })
                            continue
                        else:
                            print(f"WS: Finished review phase.")
                            break
                    
                    if ai_response.needs_interrupt:
                        print(f"WS: Interrupted for user feedback.")
                        break
                    
                    print(f"WS: Iteration complete, breaking loop.")
                    break

    except WebSocketDisconnect:
        print(f"WS: Client #{session_id} disconnected.")
    except Exception as e:
        print(f"WS UNEXPECTED ERROR: {str(e)}")
        traceback.print_exc()
