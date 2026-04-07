import os
import asyncio
import traceback
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.responses import HTMLResponse, FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from database import engine, Base, AsyncSessionLocal
import crud
from ai_service import generate_artifact, AIResponse
from models import Session as DBSession
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="iGate SiteBuilder")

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
            print(f"DETAILS: {str(e)}")
            retries -= 1
            await asyncio.sleep(5)
    if retries == 0:
        print("STARTUP ERROR: Could not connect to the database. Exiting.")
        raise Exception("Database connection failed")

@app.get("/")
async def get():
    return FileResponse("index.html")

@app.get("/app.js")
async def get_js():
    return FileResponse("app.js")

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: int):
    await websocket.accept()
    print(f"WS: Client connected to session {session_id}")
    
    async with AsyncSessionLocal() as db:
        # Ensure session exists or create it
        try:
            session = await crud.get_session(db, session_id)
            if not session:
                session = await crud.create_session(db, session_id=session_id, title=f"Session {session_id}")
                print(f"WS: Created new session {session.id}")
        except Exception as e:
            print(f"WS ERROR during session setup: {str(e)}")
            await websocket.close()
            return

        try:
            while True:
                data = await websocket.receive_text()
                print(f"WS: Received prompt for session {session.id}: {data[:50]}...")
                
                # 1. Save user prompt to DB (Wrap in dict for JSON column consistency)
                try:
                    user_msg = await crud.create_message(db, session.id, "user", {"text": data})
                    print(f"WS: Saved user message to DB.")
                except Exception as e:
                    print(f"WS ERROR saving user message: {str(e)}")
                    traceback.print_exc()
                    await websocket.send_json({"error": f"Database error saving message: {str(e)}"})
                    continue

                refinement_attempts = 0
                refinement_feedback = None
                
                while refinement_attempts < 3:
                    # 2. Retrieve history for context
                    try:
                        history_objs = await crud.get_message_history(db, session.id)
                        history = [{"role": m.role, "content": m.content} for m in history_objs]
                        print(f"WS: Retrieved {len(history)} messages for history.")
                    except Exception as e:
                        print(f"WS ERROR retrieving history: {str(e)}")
                        break

                    # Inform user that AI is thinking
                    await websocket.send_json({
                        "status": "processing",
                        "message": "Agent is thinking...",
                        "attempt": refinement_attempts
                    })

                    # 3. Call Gemini
                    try:
                        print(f"WS: Calling Gemini for session {session.id} (Attempt {refinement_attempts})...")
                        ai_response: AIResponse = await generate_artifact(history, refinement_feedback)
                        print(f"WS: Gemini responded successfully.")
                    except Exception as e:
                        print(f"WS ERROR calling AI service: {str(e)}")
                        traceback.print_exc()
                        await websocket.send_json({"error": f"AI Service Error: {str(e)}"})
                        break
                    
                    # 4. Save AI response to DB
                    try:
                        # Use model_dump() for Pydantic v2
                        ai_data = ai_response.model_dump()
                        await crud.create_message(db, session.id, "agent", ai_data)
                        print(f"WS: Saved AI response to DB.")
                    except Exception as e:
                        print(f"WS ERROR saving AI response: {str(e)}")
                        # We continue even if DB save fails to show the user the result
                    
                    # 5. Stream to WebSocket
                    try:
                        response_payload = ai_response.model_dump()
                        response_payload["attempt_count"] = refinement_attempts
                        await websocket.send_json(response_payload)
                        print(f"WS: Streamed response to client.")
                    except Exception as e:
                        print(f"WS ERROR streaming to client: {str(e)}")
                        break
                    
                    # 6. Critic Loop Logic
                    if ai_response.is_review_phase:
                        if ai_response.critical_score < CRITICAL_SCORE_THRESHOLD and refinement_attempts < 2:
                            refinement_attempts += 1
                            refinement_feedback = ai_response.analysis_feedback
                            print(f"WS: Triggering refinement. Score: {ai_response.critical_score}")
                            await websocket.send_json({
                                "status": "refining",
                                "message": f"Critique Score: {ai_response.critical_score}. Refining design (Attempt {refinement_attempts}/2)...",
                                "score": ai_response.critical_score
                            })
                            continue
                        else:
                            print(f"WS: Review phase complete. Final Score: {ai_response.critical_score}")
                            break
                    
                    if ai_response.needs_interrupt:
                        print(f"WS: Agent needs interrupt: {ai_response.interrupt_question}")
                        break
                    
                    break

        except WebSocketDisconnect:
            print(f"WS: Client #{session_id} disconnected.")
        except Exception as e:
            print(f"WS UNEXPECTED ERROR for session {session_id}: {str(e)}")
            traceback.print_exc()
