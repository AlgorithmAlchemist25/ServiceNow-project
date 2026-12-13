# Frontend setup

## Requirements and install

Use a supported Node.js release for the pinned Next.js version (Node 20.9 or newer; the implementation check used Node 24).

From the repository root:

```powershell
npm ci
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
npm run dev
```

Open `http://localhost:3000`. The UI reads only `NEXT_PUBLIC_API_BASE_URL` from the public environment. Never put backend secrets or storage keys in `NEXT_PUBLIC_*` variables.

## Session behavior

Login calls FastAPI and then retrieves `/api/auth/me`. The bearer token stays in in-memory React state and is not written to local storage, session storage, or a cookie. A hard page reload clears the session and requires a new login. API `401` responses clear the client session; logout also revokes the current JWT in the backend.

The backend is authoritative for every role, ownership, department, and visibility decision. Frontend route guards are a usability aid only. Student registration remains disabled until the university provides an identity verification source.

## Checks

```powershell
npm test
npm exec -- tsc --noEmit
npm run lint
npm run build
```

The unit suite currently targets the centralized API client. Full browser workflows require the backend and a configured disposable database/storage test setup; they have not been run in a real browser against production services.
