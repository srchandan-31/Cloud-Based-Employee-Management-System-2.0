# Cloud-Based Employee Management System 2.0

A starter employee-management application built with Python Flask and JSON file storage. It includes employee registration/login, role-based dashboards, profile and resume upload, leave requests, manager approvals, admin user-role management, audit logs, and a health endpoint.

## Requirements
- Python 3.10+
- pip

## Run locally (Windows PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY="replace-with-a-long-random-secret"
python app.py
```
Open http://127.0.0.1:5000

## Demo accounts
| Role | Username | Password |
|---|---|---|
| Admin | admin | Admin@123 |
| Manager | manager | Manager@123 |
| Employee | employee | Employee@123 |

Change demo passwords and SECRET_KEY before any shared or deployed use. Demo accounts are for local testing only.

## Features
- Employee self-registration (new accounts receive Employee role)
- Login/logout with password hashing
- Employee profile and resume upload (PDF/DOC/DOCX, max 5 MB)
- Employee leave requests
- Manager/Admin leave approval and rejection
- Admin user listing and role changes
- Admin audit log
- `/health` endpoint for health checks

## Data files
The app creates `data/users.json`, `data/leaves.json`, and `data/audit_logs.json` automatically. Resume files are stored in `uploads/resumes/`.

This JSON storage is suitable for a learning/demo environment only. It is not safe for concurrent multi-instance production workloads. For a real enterprise deployment, use a managed database, private object storage, centralized secrets, CSRF protection, rate limiting, malware scanning for uploads, and centralized logs.

## Important security notes
- Set a strong random `SECRET_KEY` using an environment variable.
- Change all demo passwords before deployment.
- Do not commit real user data, uploaded resumes, secrets, or `.env` files.
- Use HTTPS in deployed environments.
- Keep resume storage private and authorize every download.
- The starter uses role checks but is not a production-ready security baseline.
