# College Management System

A beginner-friendly college administration web application built with Python Flask, SQLite, HTML and CSS.

## Features
- Admin login and logout
- Dashboard with student, faculty, course and attendance summaries
- Add, list and delete student records
- Add, list and delete faculty records
- Add, list and delete courses
- Record daily student attendance (duplicate entries are prevented)
- Record student fees and view outstanding balances
- SQLite database is created automatically on first run

## Requirements
- Python 3.9+
- pip

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## Demo login
- Username: `admin`
- Password: `admin123`

Change the demo credentials and `app.secret_key` before deploying publicly. This is an educational starter project; production use requires password hashing, CSRF protection, role-based permissions, input validation, and secure environment-based configuration.

## Main routes
- `/` – Dashboard
- `/students` – Student management
- `/faculty` – Faculty management
- `/courses` – Course management
- `/attendance` – Attendance management
- `/fees` – Fee management
