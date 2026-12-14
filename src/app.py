"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

import hashlib
import hmac
import json
import secrets
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(
    title="Mergington High School API",
    description="API for viewing activities and managing student signups",
)

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=current_dir / "static"), name="static")
teacher_credentials_file = current_dir / "teachers.json"
session_lifetime_seconds = 8 * 60 * 60
password_hash_iterations = 600_000
teacher_sessions: dict[str, tuple[str, float]] = {}


class LoginRequest(BaseModel):
    username: str
    password: str


def load_teacher_credentials() -> dict[str, dict[str, str]]:
    try:
        credentials = json.loads(teacher_credentials_file.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Unable to read teacher credentials from {teacher_credentials_file}"
        ) from error

    teachers = credentials.get("teachers") if isinstance(credentials, dict) else None
    if not isinstance(teachers, dict):
        raise RuntimeError(
            f"Teacher credentials in {teacher_credentials_file} "
            "must contain a 'teachers' object"
        )

    validated_teachers: dict[str, dict[str, str]] = {}
    for username, teacher in teachers.items():
        if not isinstance(username, str) or not isinstance(teacher, dict):
            raise RuntimeError("Teacher entries must map usernames to credential objects")
        salt = teacher.get("salt")
        password_hash = teacher.get("password_hash")
        if not isinstance(salt, str) or not isinstance(password_hash, str):
            raise RuntimeError(f"Invalid teacher credentials for {username!r}")
        try:
            salt_bytes = bytes.fromhex(salt)
            hash_bytes = bytes.fromhex(password_hash)
        except ValueError as error:
            raise RuntimeError(f"Invalid teacher credentials for {username!r}") from error
        if len(salt_bytes) < 16 or len(hash_bytes) != hashlib.sha256().digest_size:
            raise RuntimeError(f"Invalid teacher credentials for {username!r}")
        validated_teachers[username] = {
            "salt": salt,
            "password_hash": password_hash,
        }
    return validated_teachers


def require_teacher(request: Request) -> str:
    token = request.cookies.get("teacher_session")
    session = teacher_sessions.get(token) if token else None
    if session and session[1] > time.time():
        return session[0]
    if token:
        teacher_sessions.pop(token, None)
    raise HTTPException(status_code=401, detail="Teacher login required")

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.get("/auth/status")
def get_auth_status(request: Request):
    token = request.cookies.get("teacher_session")
    session = teacher_sessions.get(token) if token else None
    if session and session[1] > time.time():
        return {"authenticated": True, "username": session[0]}
    if token:
        teacher_sessions.pop(token, None)
    return {"authenticated": False}


@app.post("/auth/login")
def login(credentials: LoginRequest, request: Request, response: Response):
    teacher = load_teacher_credentials().get(credentials.username)
    if not isinstance(teacher, dict):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    salt = bytes.fromhex(teacher["salt"])
    expected_hash = bytes.fromhex(teacher["password_hash"])
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        credentials.password.encode(),
        salt,
        password_hash_iterations,
    )
    if not hmac.compare_digest(password_hash, expected_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = secrets.token_urlsafe(32)
    teacher_sessions[token] = (
        credentials.username,
        time.time() + session_lifetime_seconds,
    )
    response.set_cookie(
        "teacher_session",
        token,
        max_age=session_lifetime_seconds,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        path="/",
    )
    return {"authenticated": True, "username": credentials.username}


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get("teacher_session")
    if token:
        teacher_sessions.pop(token, None)
    response.delete_cookie("teacher_session", path="/", samesite="strict")
    return {"authenticated": False}


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(
    activity_name: str,
    email: str,
    _: str = Depends(require_teacher),
):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str,
    email: str,
    _: str = Depends(require_teacher),
):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
