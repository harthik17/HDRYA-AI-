# Flask + MySQL backend

1. Install Python 3.10+ and MySQL 8+. Create a database:
   ```sql
   CREATE DATABASE ai_student_buddy CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
2. Open a terminal in `backend/`, create and activate a virtual environment:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies and configure environment:
   ```powershell
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
   Edit `.env`: set your MySQL username/password (`DATABASE_URL`), strong `SECRET_KEY` and `JWT_SECRET_KEY`. Optionally set `GOOGLE_CLIENT_ID` for Google Sign-In and `AI_API_KEY` for AI features. For quick local testing without MySQL, you can set `DATABASE_URL=sqlite:///ai_student_buddy.db`. Never put secrets in frontend JavaScript or commit `.env`.
4. Start MySQL, then run:
   ```powershell
   python app.py
   ```
   The API runs at `http://127.0.0.1:5000`. Tables and schema column updates are applied automatically on startup.
5. Serve `frontend/` with VS Code Live Server on port 5500 (`http://127.0.0.1:5500/index.html`).

## API endpoints

All endpoints except health, `/api/auth/config`, register, login, and `/api/auth/google` require `Authorization: Bearer <access_token>`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/auth/config` | Public auth config (Google client ID availability) |
| POST | `/api/auth/register` | Create email account |
| POST | `/api/auth/login` | Email login |
| POST | `/api/auth/google` | Google Sign-In ID token verification |
| GET/PATCH | `/api/auth/me` | Profile, theme, study preferences & notifications |
| POST | `/api/auth/change-password` | Change password |
| GET/DELETE | `/api/auth/sessions` / `/api/auth/sessions/<id>` | List or revoke active login sessions |
| DELETE | `/api/auth/account` | Delete account and all user data |
| POST | `/api/auth/logout` | Revoke current JWT token |
| GET | `/api/dashboard` | Dashboard counts, today's tasks, deadlines, activity & focus |
| GET/POST/PATCH/DELETE | `/api/subjects` | Manage subjects |
| GET/POST/PATCH/DELETE | `/api/tasks` | Study tasks, assignments, exams, priorities & reminders |
| GET/POST | `/api/planner/timetables` / `/api/planner/ai-timetable` | Saved & AI-generated daily/weekly timetables |
| GET | `/api/planner/pdf` | Download daily or weekly study timetable PDF |
| GET/POST | `/api/assistant/sessions` | List/create AI Study Assistant chat sessions |
| GET/DELETE | `/api/assistant/sessions/<id>` | Load chat history or delete session |
| POST | `/api/assistant/ask` | Multi-turn AI tutor question & answer |
| GET | `/api/assistant/sessions/<id>/pdf` | Download AI chat conversation PDF |
| GET/POST/PATCH/DELETE | `/api/notes` | Smart notes CRUD, pinning, search & subject filter |
| POST | `/api/notes/generate` | Generate study notes from topic |
| POST | `/api/notes/<id>/ai-process` | Summarize, explain, key points, revision points & flashcards |
| GET | `/api/notes/<id>/pdf` | Download notes, summaries, revision material & flashcards PDF |
| GET/POST | `/api/focus/sessions` | List/save Pomodoro & custom focus sessions |
| GET | `/api/focus/report/pdf` | Download focus session report PDF |
| GET/POST/PATCH/DELETE | `/api/resources` | Upload files or save links organized by subject |
| GET | `/api/resources/<id>/file` | Preview or download uploaded resource file |
| POST | `/api/resources/<id>/summarize` | Generate AI summary from uploaded document or link |
| GET | `/api/resources/<id>/summary/pdf` | Download AI document summary PDF |
| GET | `/api/career/plan` | Get saved career guidance plan |
| POST | `/api/career/recommend` | Generate & save career paths, skill gaps, roadmap, projects & certs |
| POST | `/api/career/resume-review` | AI resume guidance |
| POST | `/api/career/interview-prep` | Generate Technical & HR interview prep Q&A |
| GET | `/api/career/pdf` | Download career roadmap & interview prep PDF |

## Running automated tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v -rs tests
```
