# Deployment notes

## Local verification
1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Set a strong `SECRET_KEY`.
4. Run `python app.py`.
5. Verify `/health`, employee registration, login, profile upload, leave request, manager approval, admin role management, and audit logs.

## Before AWS deployment
- Replace JSON persistence with a managed database if running multiple tasks/instances.
- Store resumes in a private S3 bucket, not the local container filesystem.
- Use Secrets Manager or Parameter Store for secrets.
- Put the application behind HTTPS.
- Add CSRF protection, login throttling, security headers, centralized logging, and malware scanning for uploaded files.
- Build a Docker image, push it to ECR, then deploy to ECS.
