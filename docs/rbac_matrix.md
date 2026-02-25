# RBAC Matrix

## Roles
- `guest`: unauthenticated user.
- `user`: base authenticated role.
- `manager`: extended analytical role.
- `admin`: full access, including user role management.

## Additional constraints
- All interview data is owner-scoped at repository level (`user_id` checks).
- Even with the right permission, a user cannot access non-owned interviews/reports/transcripts.

## Permission matrix

| Permission | guest | user | manager | admin |
|---|---:|---:|---:|---:|
| `upload:create` | - | + | + | + |
| `interview:read` | - | + | + | + |
| `interview:create` | - | + | + | + |
| `interview:update` | - | + | + | + |
| `interview:delete` | - | + | + | + |
| `interview:rebuild` | - | + | + | + |
| `job:read` | - | + | + | + |
| `qa:read` | - | + | + | + |
| `report:read` | - | + | + | + |
| `transcript:read` | - | + | + | + |
| `admin:model_runs:read` | - | - | + | + |
| `admin:users:role:update` | - | - | - | + |
