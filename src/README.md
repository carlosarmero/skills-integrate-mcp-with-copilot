# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Teachers can sign up and unregister students after logging in
- Students can view activities and participants without logging in

## Teacher access

Teacher accounts are configured in `teachers.json`. Passwords are stored as
PBKDF2-SHA256 hashes rather than plaintext. To create a salt and hash, run:

```
python -c 'import getpass, hashlib, secrets; password=getpass.getpass("Teacher password: "); salt=secrets.token_bytes(16); print("{\"username\": \"teacher1\", \"salt\": \"%s\", \"password_hash\": \"%s\"}" % (salt.hex(), hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000).hex()))'
```

Add the printed values under the `teachers` object in `teachers.json`:

```
{
  "teachers": {
    "teacher1": {
      "salt": "generated-salt",
      "password_hash": "generated-password-hash"
    }
  }
}
```

Keep actual account credentials private and only configure trusted teachers.
Teacher sessions expire after eight hours and are held in memory, so a server
restart signs teachers out.

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Run the application:

   ```
   python app.py
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                             | Description                                                         |
| ------ | -------------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                        | Get all activities with their details and current participant count |
| GET    | `/auth/status`                                                       | Check whether the current browser is logged in as a teacher         |
| POST   | `/auth/login`                                                        | Log in with a teacher username and password                         |
| POST   | `/auth/logout`                                                       | Log out the current teacher                                         |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu`    | Teacher-only student signup                                         |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Teacher-only student unregister                                     |

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

All data is stored in memory, which means data will be reset when the server restarts.
