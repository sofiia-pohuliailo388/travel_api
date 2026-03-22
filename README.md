#  Traveliz — Travel Project Management API

A REST API for managing travel projects and places, powered by the **Art Institute of Chicago** as the third-party source for places. Includes a full frontend UI.

## Overview

Traveliz allows users to:
- Create **travel projects** with a name, description, and start date
- Add **places** (artworks from the Art Institute of Chicago) to each project
- Attach **personal notes** to each place
- **Mark places as visited** — when all places are visited, the project is automatically marked as completed
- Manage everything through a clean web UI or directly via the REST API

---

## Tech Stack

| Layer        | Technology                          |
|--------------|-------------------------------------|
| Framework    | Flask 3.x                           |
| Database     | SQLite (built-in, no setup needed)  |
| 3rd-party    | Art Institute of Chicago Public API |
| Frontend     | HTML/CSS/JS                         |
| Language     | Python 3.10+                        |

---

## Project Structure

```
travel_api/
├── app.py                  # Flask entry point, blueprints, error handlers
├── database.py             # SQLite schema & helpers
├── index.html              # Frontend UI
├── requirements.txt        # Python dependencies
├── start.bat               # Windows one-click launcher
├── routes/
│   ├── projects.py         # CRUD for travel projects
│   └── places.py           # CRUD for places within projects
└── services/
    └── artchicago.py       # Art Institute of Chicago API client


```
## Swagger

| `http://127.0.0.1:5000/docs` | 📖 Swagger UI |
