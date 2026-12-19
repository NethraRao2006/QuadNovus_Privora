# ConsentTrace

ConsentTrace coordinates privacy requests across the synthetic PS6 seed app and records an operation-level audit trail.

The existing `seed_app/app.py` remains the original seed service. The ConsentTrace Flask API runs separately and uses its SQLite database, JSON files and logs as its demonstration data locations. The demo customer is the seed app's documented judging user, Ananya Kulkarni (`user_402`).

## Local demonstration

Requirements: Python 3.10+, Node.js 20+, and npm.

1. Install backend dependencies:

   ```powershell
   python -m pip install -r backend\requirements.txt
   ```

2. Start the API (PowerShell):

   ```powershell
   $env:CONSENTTRACE_STORAGE = "sqlite_demo"
   $env:CONSENTTRACE_DEMO_MODE = "true"
   python backend\app.py
   ```

   The API binds to `127.0.0.1:5000` in demo mode. The local demo login is intentionally restricted to the administrator, auditor, and seed customer roles.

3. Start the frontend in another terminal:

   ```powershell
   Set-Location frontend
   npm install
   npm run dev
   ```

   Open `http://localhost:5173`. Select an administrator, customer, or auditor role from the sign-in screen.

4. Optional: the original seed API can be started with `python seed_app\app.py` on port 8000. Its promotional SMS endpoint now fails closed unless the customer has active `promotional_messages` consent in the ConsentTrace state store. Do not expose this deliberately minimal seed API to an untrusted network.

### End-to-end demo

- As a customer, open **Your privacy**, withdraw promotional-message consent, submit an erasure request, and follow its status.
- As an administrator, open the request and process its location-by-location operations. The external provider remains a manual action; add a provider confirmation note to resolve it.
- As an auditor, inspect the audit trail and export the sanitized CSV evidence.
- The seed app's built-in adapters operate on the copied synthetic seed data. Erasure removes or sanitizes matching user data in the seed SQLite database, cache, analytics JSON, backup/export JSON, and logs. A completed request redacts its customer reference and consent records; audit events never include contact details.

To reset the synthetic data after running an erasure, stop the API and run `python backend\reset_demo.py`. This reset is available only in local SQLite demo mode and is restricted to the bundled synthetic data.

## Firebase configuration

For a deployed Firebase-backed environment:

1. Create a Firebase project, enable email/password Authentication, Firestore, and Cloud Storage.
2. Apply the root `firestore.rules` and `storage.rules`. Direct client access is denied; sensitive operations must go through Flask.
3. Set `CONSENTTRACE_STORAGE=firestore`, `CONSENTTRACE_DEMO_MODE=false`, a strong `CONSENTTRACE_SECRET_KEY`, `GOOGLE_APPLICATION_CREDENTIALS`, and `FIREBASE_STORAGE_BUCKET` in the backend environment. Use Application Default Credentials or a secret manager; never check in a service-account key.
4. Set the Firebase web-app values in `frontend/.env.local` as `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, and `VITE_FIREBASE_APP_ID`. Set `VITE_API_URL` to the Flask API origin and configure `CORS_ORIGINS` accordingly.
5. Assign Firebase custom claims (`role`: `admin` or `auditor`) from a trusted provisioning process. Customer self-registration requires a verified email that matches an existing seed customer; the API assigns only the `customer` role and corresponding customer ID. The API rejects unrecognized roles and verifies every Firebase ID token with Firebase Admin SDK.
6. Deploy the API behind HTTPS and a production WSGI server. Firebase Admin credentials must remain server-side.

Firestore stores businesses, data locations, consent records, erasure requests, deletion operations, and append-only audit events. Evidence reports are stored in the configured Firebase Storage bucket and served through an authenticated Flask endpoint. The built-in third-party adapter is explicitly a manual demonstration workflow, not a live vendor integration.

## Tests and build

```powershell
python -m pytest backend\tests -q
Set-Location frontend
npm run build
```
