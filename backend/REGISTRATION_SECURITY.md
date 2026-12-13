# Student registration and university identity verification

## Current repository capabilities

The backend accepts an email address and an optional university identifier (such as a roll number). The repository contains no university single sign-on integration, authoritative student roster lookup, verified university mailbox workflow, or configured email delivery/verification provider. An email domain or a self-supplied roll number does not prove that the requester is the student who owns that identity.

## Safe temporary behavior

Until a real university verification path is configured:

- The public signup endpoint returns the same fixed `503` response for every valid request. It does not query identifiers, hash a submitted password, create a pending account, or create an active account.
- `users.is_identity_verified` defaults to false. Existing accounts remain false after migration; the migration does not infer verification from email domain, identifier format, prior login, or account age.
- A student with a false verification flag cannot log in. The authentication dependency also rejects previously issued student JWTs, so old tokens do not bypass the new gate. Staff and admin authentication is unchanged.
- Login failures for unknown, wrong-password, inactive, and unverified student accounts all use the same `401 Invalid credentials` response.

This temporarily pauses self-service student registration and restricts existing student access until each student has been reviewed. To restore access safely, an authorized university identity or IT operator must verify each student against the university's authoritative student system, record the review in the university's approved audit/change process, and enable verification only for that exact account. Do not bulk-mark existing users verified or rely solely on email domain or self-reported roll numbers. Until a controlled approval interface exists, make such a database change only through the university's existing privileged change process and verify exactly one target row before committing.

## Recommended staged workflow when infrastructure is available

1. Accept the registration request into a pending state that cannot receive a student JWT or access student APIs.
2. Perform verification through a university-controlled SSO/identity provider or an authoritative roster workflow. A self-supplied email and roll number are not proof.
3. Keep public responses generic for both new and existing email/identifier combinations. Avoid returning whether a pending or active account matched.
4. On a successful, authenticated provider callback or reviewed operator approval, atomically bind the verified institutional subject to the pending registration, activate the student, and mark the identity verified.
5. Issue the first student access token only after verification. Make retries idempotent and audit verification actor, source, and time.
6. Add expiry and cleanup for abandoned pending registrations without deleting existing student records.

No provider, email service, callback, or verification API is fabricated by this phase. That integration requires the university's approved identity source and operational ownership.
