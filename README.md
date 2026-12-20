# ConsentTrace

### Making consent manageable. Making data erasure traceable.

ConsentTrace coordinates privacy requests across the synthetic PS6 seed application and maintains an operation-level audit trail of the actions performed across registered data locations.

It provides a central interface for managing customer consent, submitting and processing data-erasure requests, monitoring operation outcomes, and reviewing audit evidence.

The project demonstrates how a privacy request can be coordinated across multiple data locations rather than treating deletion from a single database as the entire process.

---

## Table of Contents

1. [Project Overview](#-project-overview)
2. [The Problem](#-the-problem)
3. [Key Features](#-key-features)
4. [User Roles](#-user-roles)
5. [System Architecture](#-system-architecture)
6. [How ConsentTrace Works](#-how-consenttrace-works)
7. [Data Erasure Workflow](#-data-erasure-workflow)
8. [Technology Stack](#-technology-stack)
9. [Project Structure](#-project-structure)
10. [Local Installation and Setup](#-local-installation-and-setup)
11. [End-to-End Demonstration](#-end-to-end-demonstration)
12. [Data Locations and Erasure Handling](#-data-locations-and-erasure-handling)
13. [Firebase Configuration](#-firebase-configuration)
14. [Testing and Build](#-testing-and-build)
15. [Security and Limitations](#-security-and-limitations)
16. [Resetting Demo Data](#-resetting-demo-data)

---

## 📌 Project Overview

ConsentTrace is a privacy-request coordination system designed to demonstrate how customer consent and data-erasure requests can be managed across multiple registered data locations.

When a customer submits an erasure request, data may exist in different places, including databases, caches, application logs, analytics records, backups, exports, and external service providers.

ConsentTrace coordinates operations across its registered locations, records the outcome of each operation, and maintains an audit trail that can be reviewed by an administrator or auditor.

The project uses the synthetic PS6 seed application as its demonstration environment.

- The existing `seed_app/app.py` remains the original seed service.
- The ConsentTrace Flask API runs separately.
- The local demonstration uses SQLite, JSON files, and logs as its demonstration data locations.
- The demo customer is the seed application's documented judging user, Ananya Kulkarni (`user_402`).

---

## ⚠️ The Problem

Customer data is not necessarily stored in one place.

An application may maintain information across:

- Main databases
- Cached customer information
- Application logs
- Analytics records
- Backups and exported files
- External third-party services

Deleting a customer's record from the main database does not automatically remove other copies of that information.

This creates a challenge when an organisation receives a privacy or data-erasure request.

**ConsentTrace addresses this challenge by coordinating operations across registered data locations and maintaining an operation-level record of their outcomes.**

---

## ✨ Key Features

### 1. Consent Management
- View customer consent records.
- Manage optional consent purposes.
- Withdraw promotional-message consent.
- Keep essential consent purposes locked from withdrawal through the interface.

### 2. Data-Erasure Requests
- Submit customer erasure requests.
- View and process requests through the administrator interface.
- Coordinate operations across registered data locations.
- Track the status of individual operations and requests.

### 3. Location-Based Operations
- Maintain registered data-location information.
- Use location-specific adapters to handle operations.
- Support deletion or sanitisation in the built-in synthetic seed-data locations.
- Identify external-provider operations that require manual confirmation.

### 4. Audit Trail
- Record operation-level events.
- Track the action, location, result, timestamp, and actor role.
- Maintain append-only audit events.
- Allow auditors to inspect the audit trail and export sanitised CSV evidence.

### 5. Role-Based Access
- Separate customer, administrator, and auditor experiences.
- Apply role checks to sensitive operations.
- Verify Firebase ID tokens in the Firebase-backed environment.

### 6. Demonstration and Storage Modes
- Run a local SQLite demonstration.
- Configure Firebase Authentication, Firestore, and Cloud Storage for a deployed environment.
- Reset bundled synthetic demonstration data in local SQLite demo mode.

---

## 👥 User Roles

ConsentTrace provides three role-based interfaces.

| Role | Responsibilities |
|---|---|
| Customer | Manage optional consent, submit erasure requests, and track request status. |
| Administrator | View and process requests, manage location-by-location operations, and record external-provider confirmations. |
| Auditor | Inspect the audit trail and export sanitised CSV evidence. |

### Customer
Customers can access the **Your Privacy** section to manage optional consent permissions, submit an erasure request, and follow its progress.

### Administrator
Administrators can review requests and process their registered data-location operations. If an operation requires external-provider confirmation, the administrator can add a confirmation note to resolve the manual action.

### Auditor
Auditors can review recorded operations and inspect the audit trail to understand the actions and outcomes associated with privacy requests.

---

## 🏗️ System Architecture

The following diagram represents the main components and their relationships in ConsentTrace.

```mermaid
flowchart TD
    U[Customer / Administrator / Auditor]

    U --> UI[React + Vite Frontend]

    UI --> API[Python Flask REST API]

    AUTH[Firebase Authentication] -. Identity verification in Firebase-backed environment .-> API

    API --> PS[Privacy Service]

    PS --> OR[Request Coordination and Operation Handling]

    OR --> AD[Location-Specific Adapters]

    AD --> DB[Main Seed Database]
    AD --> CA[Cache]
    AD --> LG[Application Logs]
    AD --> AN[Analytics Records]
    AD --> BK[Backups and Exports]
    AD --> TP[Third-Party Provider]

    API --> STORE[Storage Layer]

    STORE --> SQL[SQLite Demo Mode]
    STORE --> FS[Firestore Deployment Mode]

    API --> EV[Evidence Reports]
    EV --> CS[Firebase Cloud Storage]
```

### Architecture Components

| Component | Responsibility |
|---|---|
| React + Vite Frontend | Provides the user interface for customers, administrators, and auditors. |
| Flask REST API | Handles application requests and backend operations. |
| Firebase Authentication | Supports identity verification in the Firebase-backed environment. |
| Privacy Service | Handles consent and privacy-request operations. |
| Location-Specific Adapters | Perform operations against registered data locations. |
| SQLite | Provides storage for the local demonstration. |
| Firestore | Provides application data storage in the Firebase-backed environment. |
| Firebase Cloud Storage | Stores evidence reports in the configured deployment environment. |

**Storage modes:** The local demonstration uses SQLite. The Firebase-backed environment uses Firestore and Firebase Cloud Storage. These are alternative environment configurations, not two databases that every request must use simultaneously.

---

## 🔄 How ConsentTrace Works

ConsentTrace follows a coordinated process:

1. A user accesses the application through the frontend.
2. The Flask API handles the requested operation.
3. The privacy service validates and manages the privacy request.
4. Registered data locations are handled through their corresponding adapters.
5. Each operation produces an outcome.
6. The backend records operation results and audit events.
7. The request status is made available for tracking and review.

The system distinguishes between operations that can be handled by its built-in adapters and operations that require manual action.

---

## 🔍 Data Erasure Workflow

The following flow illustrates the processing of a customer erasure request.

```mermaid
flowchart TD
    A[Customer submits erasure request]

    B[Flask API receives request]

    C[Validate request and user permissions]

    D[Create erasure request]

    E[Administrator opens and processes request]

    F[Identify registered data locations]

    G[Location-specific adapter handles operation]

    H[Record operation outcome]

    I{Operation requires external confirmation?}

    J[Administrator adds provider confirmation note]

    K[Update request and operation status]

    L[Record audit event]

    M[Customer tracks request status]

    N[Auditor reviews audit trail and exports evidence]

    A --> B --> C --> D --> E --> F --> G --> H --> I

    I -->|Yes| J --> K
    I -->|No| K

    K --> L
    L --> M
    L --> N
```

### Understanding the Workflow

**Step 1 — Request Submission**

The customer submits an erasure request through the privacy interface.

**Step 2 — Request Validation**

The backend validates the request and the user's permissions before creating the request.

**Step 3 — Operation Processing**

The administrator opens the request and processes its registered data-location operations.

**Step 4 — Location-Specific Handling**

The corresponding adapter handles the operation for each supported location.

**Step 5 — Outcome Recording**

The backend records the outcome of each operation. Operations that require external-provider action are not falsely represented as completed.

**Step 6 — Audit and Tracking**

The request status and operation history can be reviewed by the customer, administrator, and auditor according to their roles.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| React | Frontend user interface |
| Vite | Frontend development and build tooling |
| Tailwind CSS | Frontend styling |
| Python | Backend programming language |
| Flask | Backend REST API |
| Firebase Authentication | Authentication in the Firebase-backed environment |
| Cloud Firestore | Application data storage in the Firebase-backed environment |
| Firebase Cloud Storage | Evidence report storage |
| SQLite | Local demonstration storage |
| Pytest | Backend testing |
| npm | Frontend dependency management |

---

## 📁 Project Structure

The following is a simplified view of the main project directories and files.

```text
QuadNovus_Privora/
│
├── backend/
│   ├── adapters/
│   │   └── seed_data.py
│   │
│   ├── routes/
│   │
│   ├── services/
│   │   └── privacy_service.py
│   │
│   ├── tests/
│   │   ├── conftest.py
│   │   └── test_privacy_workflows.py
│   │
│   ├── app.py
│   ├── config.py
│   ├── firebase_config.py
│   ├── store.py
│   ├── reset_demo.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Shared.jsx
│   │   │   ├── Shell.jsx
│   │   │   ├── SignIn.jsx
│   │   │   └── StatCard.jsx
│   │   │
│   │   ├── context/
│   │   │   └── AuthContext.jsx
│   │   │
│   │   ├── pages/
│   │   │   ├── Audit.jsx
│   │   │   ├── Consents.jsx
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Inventory.jsx
│   │   │   ├── RequestDetails.jsx
│   │   │   └── Requests.jsx
│   │   │
│   │   ├── services/
│   │   │   ├── api.js
│   │   │   └── firebase.js
│   │   │
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   │
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
│
├── seed_app/
│   ├── data/
│   ├── logs/
│   ├── app.py
│   ├── seed.py
│   ├── shop.db
│   └── README.txt
│
├── firestore.rules
├── storage.rules
├── .env.example
├── .gitignore
└── README.md
```

*This is a simplified structure highlighting the principal application files and directories.*

---

## 🚀 Local Installation and Setup

### Prerequisites

Make sure the following are installed:

- Python 3.10 or above
- Node.js 20 or above
- npm

### 1. Clone the Repository

```bash
git clone https://github.com/NethraRao2006/QuadNovus_Privora.git
```

Navigate into the project directory:

```bash
cd QuadNovus_Privora
```

### 2. Install Backend Dependencies

From the project root, run:

```powershell
python -m pip install -r backend\requirements.txt
```

### 3. Start the ConsentTrace Backend

In PowerShell, run:

```powershell
$env:CONSENTTRACE_STORAGE = "sqlite_demo"
$env:CONSENTTRACE_DEMO_MODE = "true"
python backend\app.py
```

The API runs locally at:

```text
http://127.0.0.1:5000
```

The local demonstration login is intentionally restricted to the administrator, auditor, and seed customer roles.

### 4. Start the Frontend

Open another terminal and navigate to the frontend directory:

```powershell
Set-Location frontend
```

Install the frontend dependencies:

```powershell
npm install
```

Start the development server:

```powershell
npm run dev
```

Open the application at:

```text
http://localhost:5173
```

Select an administrator, customer, or auditor role from the sign-in screen.

### 5. Optional: Start the Original Seed API

The original seed application can also be started separately:

```powershell
python seed_app\app.py
```

It runs on port `8000`.

Its promotional SMS endpoint fails closed unless the customer has active `promotional_messages` consent in the ConsentTrace state store.

Do not expose this deliberately minimal seed API to an untrusted network.

---

## 🧪 End-to-End Demonstration

After starting the backend and frontend, the following workflow can be demonstrated.

### Customer Workflow

1. Sign in using the customer role.
2. Open **Your Privacy**.
3. View the available consent purposes.
4. Withdraw promotional-message consent.
5. Submit an erasure request.
6. Track the request status.

### Administrator Workflow

1. Sign in using the administrator role.
2. Open the submitted request.
3. Review its registered data-location operations.
4. Process the location-by-location operations.
5. For the external provider, add a provider confirmation note to resolve the manual action.

### Auditor Workflow

1. Sign in using the auditor role.
2. Open the audit trail.
3. Review recorded operation events.
4. Export the sanitised CSV evidence.

---

## 🗄️ Data Locations and Erasure Handling

The local demonstration uses built-in adapters to operate on copied synthetic seed application data.

| Registered Data Location | Demonstration Handling |
|---|---|
| Main Database | Removes matching user data from the seed SQLite database. |
| Cache | Removes matching cached customer information. |
| Application Logs | Sanitises matching personal information in log records. |
| Analytics | Removes matching user references from analytics JSON records. |
| Backups and Exports | Removes matching user data from backup and export JSON files. |
| Third-Party Providers | Requires manual confirmation from the external provider. |

### Third-Party Provider Handling

External service providers are not directly controlled by the built-in demonstration adapter.

The third-party adapter returns a `manual_action_required` result and asks for confirmation that deletion has been completed with the external provider.

The administrator can then record a provider confirmation note to resolve the manual action.

This is a demonstration workflow, not a live integration with external vendors.

### Audit Records

ConsentTrace records operation-level information, including:

- Request and operation references
- Data location
- Action and result
- Timestamp
- Actor role
- Evidence reference

Audit events do not include customer contact details.

When a request is completed, the associated customer reference and consent records are redacted as described by the demonstration workflow.

---

## 🔥 Firebase Configuration

For a deployed Firebase-backed environment, configure the following services.

### 1. Create a Firebase Project

In the Firebase Console:

1. Create a Firebase project.
2. Enable Email/Password Authentication.
3. Enable Cloud Firestore.
4. Enable Cloud Storage.

### 2. Configure Security Rules

Apply the repository's root-level:

- `firestore.rules`
- `storage.rules`

Direct client access is denied by these rules. Sensitive operations must go through the Flask backend.

### 3. Configure Backend Environment Variables

Set the following variables in the backend environment:

```env
CONSENTTRACE_STORAGE=firestore
CONSENTTRACE_DEMO_MODE=false
CONSENTTRACE_SECRET_KEY=your_strong_secret_key
GOOGLE_APPLICATION_CREDENTIALS=path_to_service_account_credentials
FIREBASE_STORAGE_BUCKET=your_firebase_storage_bucket
```

Use Application Default Credentials or a secret manager for credentials. Never commit a service-account key to the repository.

### 4. Configure Frontend Firebase Variables

Create `frontend/.env.local` and add:

```env
VITE_FIREBASE_API_KEY=your_firebase_api_key
VITE_FIREBASE_AUTH_DOMAIN=your_firebase_auth_domain
VITE_FIREBASE_PROJECT_ID=your_firebase_project_id
VITE_FIREBASE_APP_ID=your_firebase_app_id

VITE_API_URL=your_flask_api_origin
```

Configure `CORS_ORIGINS` in the backend to match the frontend origin.

### 5. Configure User Roles

Firebase custom claims must be assigned through a trusted provisioning process.

- `admin` and `auditor` roles are assigned through trusted provisioning.
- Customer self-registration requires a verified email matching an existing seed customer.
- The API assigns only the `customer` role and the corresponding customer ID during customer registration.
- Unrecognised roles are rejected.
- Firebase ID tokens are verified using the Firebase Admin SDK.

### 6. Deployment

For deployment:

- Run the Flask API behind HTTPS.
- Use a production WSGI server.
- Keep Firebase Admin credentials on the server side.
- Configure the Firebase project and storage bucket appropriately.

### Firebase Data Storage

In the Firebase-backed environment:

**Cloud Firestore** stores:

- Businesses
- Data locations
- Consent records
- Erasure requests
- Deletion operations
- Append-only audit events

**Firebase Cloud Storage** stores evidence reports in the configured bucket. Reports are served through an authenticated Flask endpoint.

---

## ✅ Testing and Build

### Run Backend Tests

From the project root:

```powershell
python -m pytest backend\tests -q
```

### Build the Frontend

Navigate to the frontend directory:

```powershell
Set-Location frontend
```

Run the production build:

```powershell
npm run build
```

---

## 🔐 Security and Limitations

ConsentTrace demonstrates privacy-request coordination within its registered demonstration environment.

The following limitations are important:

- The local demonstration uses synthetic seed application data.
- The built-in adapters operate on the copied synthetic seed data and registered demonstration locations.
- External third-party provider deletion is a manual confirmation workflow.
- The system does not automatically access or delete information from arbitrary external services.
- Actual deployment requires Firebase configuration, secure credentials, HTTPS, and a production WSGI server.
- The local demonstration login is intentionally restricted to its supported roles.

ConsentTrace should not be interpreted as a universal mechanism that can independently discover or delete personal information from every external platform.

---

## ♻️ Resetting Demo Data

After running an erasure demonstration, the bundled synthetic data can be reset.

1. Stop the running ConsentTrace API.
2. Make sure the application is using local SQLite demo mode.
3. Run:

```powershell
python backend\reset_demo.py
```

The reset operation is restricted to the bundled synthetic data and is available only in local SQLite demo mode.

---

## 🎯 Project Goal

ConsentTrace demonstrates a more traceable approach to privacy-request handling.

By coordinating operations across registered data locations, recording their outcomes, and providing an audit trail, it aims to make consent management and data-erasure workflows more transparent and manageable.

**Consent should be meaningful. Data-erasure requests should be traceable.**
