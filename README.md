# iGate SiteBuilder 🚀

iGate SiteBuilder is an AI-driven, "Live-Preview Artifact Generating Agent" (similar to Manus.im or Claude Artifacts). It uses a **ReAct + Critic** loop to autonomously design, build, and self-correct landing pages based on user prompts.

## ✨ Key Features

- **Split-Pane Interface:** Real-time "thought process" logs on the left and a live-rendering iframe on the right.
- **Human-in-the-Loop (HITL):** The agent is programmed to pause after its initial draft and ask for your feedback before proceeding.
- **Autonomous Critic Loop:** The agent evaluates its own UI/UX work. If the score is below the threshold, it triggers a self-correction cycle (up to 2 attempts).
- **Context Memory:** Every interaction is persisted in a PostgreSQL database, serving as long-term memory so the agent never loses track of your original requirements.
- **Interactive Loading States:** Realistic building experience with sequential thought logging and iframe overlays.
- **Tech Stack:** FastAPI, SQLAlchemy (Async), PostgreSQL, Google Gemini 2.0 Flash, and Vanilla JS/Bootstrap 5.

---

## 📂 File Structure

```text
.
├── main.py              # FastAPI application & WebSocket logic
├── ai_service.py        # Gemini API integration & Pydantic schemas
├── database.py          # SQLAlchemy engine & async session setup
├── models.py            # DB Schema (Sessions & Messages)
├── crud.py              # Database helper operations
├── index.html           # Frontend structure & CSS
├── app.js               # Frontend logic & WebSocket client
├── Dockerfile           # Backend container config
├── docker-compose.yml   # Multi-container orchestration (Web + DB)
├── requirements.txt     # Python dependencies
├── .env.example         # Template for environment variables
└── README.md            # This documentation
```

---

## 🛠️ Installation & Setup

### Prerequisites
- [Docker](https://www.docker.com/products/docker-desktop/) and Docker Compose installed.
- A [Google Gemini API Key](https://aistudio.google.com/app/apikey).

### Step 1: Clone and Configure
1. Create a `.env` file in the root directory:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and paste your Gemini API Key:
   ```text
   GEMINI_API_KEY=your_actual_key_here
   CRITICAL_SCORE_THRESHOLD=50
   ```

### Step 2: Launch the Application
Run the following command to build and start the services:
```bash
docker-compose up --build
```
The application will be available at: **[http://localhost:8000](http://localhost:8000)**.

---

## 🧪 Unit Testing

This project includes a suite of unit tests to ensure the reliability of the database operations and AI response models.

### How to Run Tests
1. **Local Environment:**
   If you have a Python environment set up locally:
   ```bash
   pip install -r requirements.txt
   pytest
   ```
2. **Inside Docker:**
   You can also run tests inside the running `web` container:
   ```bash
   docker-compose exec web pytest
   ```

The tests cover:
- **CRUD Operations:** Validating session creation, message persistence, and history retrieval.
- **AI Service:** Ensuring the `AIResponse` Pydantic model correctly validates and coerces data from the Gemini API.

---

## 🚀 How to Use

1. **Submit a Prompt:** Enter a description of the landing page you want (e.g., *"Build a dark-themed landing page for a Jeddah-based tech consultancy called ABC Online"*).
2. **Watch the Agent Work:** On the left, you'll see the agent's step-by-step thoughts. On the right, a loading overlay will show the build progress.
3. **Interact:** After the initial draft is ready, the agent will pause and ask: *"Is this draft okay, or should I refine anything?"* Type your feedback in the chat.
4. **Final Critique:** Once you're happy, the agent enters its **Review Phase**, scores the work, and automatically fixes any issues it identifies.
5. **Preview:** Interact with the final responsive landing page directly in the right-hand preview pane.

---

## ⚠️ Troubleshooting

- **Connection Error:** If you see "System: Disconnected," check that the Docker containers are running (`docker ps`).
- **AI Error:** Ensure your `GEMINI_API_KEY` is valid and hasn't reached its rate limit. Check the backend logs (`docker-compose logs web`) for specific error details.
- **Database Error:** The `db` service takes a few seconds to start. The `web` service has a built-in retry mechanism to wait for the database.
