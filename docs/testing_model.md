# Test Model and Quality Strategy

## 1. Critical User Scenarios

1. Authentication and session lifecycle.
- Register, login, token refresh, logout.
- Access protected routes with valid and invalid tokens.

2. Interview CRUD by authenticated user.
- Create interview from uploaded media key.
- List interviews with filters and pagination.
- Update title, delete interview, rebuild interview.

3. Upload workflows.
- Presigned single upload URL generation.
- Multipart upload start, part URL retrieval, completion.
- Validation for file size and part payload.

4. Analysis result retrieval.
- Load interview details and latest job.
- Load transcript, Q&A, mistakes, summary.
- Export transcript and report formats.

5. Admin-only workflows.
- Access to model runs for admin role.
- Forbidden response for non-admin users.

## 2. Key Business Rules and Constraints

1. Protected endpoints require authenticated user.
2. Users can access only their own interview-related entities.
3. Admin endpoints require `role == "admin"`.
4. Upload size is limited by `uploads_max_size_mb`.
5. Multipart completion requires at least one part.
6. Pagination and query params must pass schema validation.
7. Report/transcript format inputs must match allowed values.
8. Idempotency key conflicts return `409`.

## 3. High-Risk Areas

1. Authentication token extraction and refresh flows.
2. Role and ownership checks across endpoints.
3. File upload boundaries and malformed multipart payloads.
4. Response serialization contract mismatch (status codes, schema shape).
5. External integrations (S3, broker, LLM): network failures and timeouts.

## 4. Test Pyramid

1. Unit (`tests/unit`): repository/service logic, validation branches, formatters.
2. Integration (`tests/integration`): FastAPI routes via `TestClient` + dependency overrides.
3. E2E (`tests/e2e`): cross-endpoint user journey with mocked infrastructure dependencies.

## 5. Test Infrastructure

1. Dedicated test configuration via pytest markers and strict marker enforcement.
2. Isolated state per test through app factory and dependency override cleanup.
3. Mocked external dependencies (storage, broker, auth decode, repositories).
4. Deterministic fixtures and fake repositories for reproducible outcomes.

## 6. Quality Metrics

1. Minimum backend coverage target: 55% line coverage (`pytest-cov` gate).
2. Separated execution sets:
- `-m unit`
- `-m integration`
- `-m e2e`

3. Naming and structure rules:
- File names: `test_<module>.py`
- Test names: `test_<behavior>_<expected_result>`
- Domain-oriented folders under `tests/`

## 7. Final Verification Checklist

1. Critical auth + CRUD scenarios pass.
2. Authorization and role restrictions are verified.
3. Validation and boundary failures return expected HTTP codes.
4. External dependency behavior is controlled by mocks.
5. Test suite is reproducible locally with one command.
