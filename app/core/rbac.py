from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    guest = "guest"
    user = "user"
    manager = "manager"
    admin = "admin"


class Permission(str, Enum):
    upload_create = "upload:create"
    interview_read = "interview:read"
    interview_create = "interview:create"
    interview_update = "interview:update"
    interview_delete = "interview:delete"
    interview_rebuild = "interview:rebuild"
    job_read = "job:read"
    qa_read = "qa:read"
    report_read = "report:read"
    transcript_read = "transcript:read"
    admin_model_runs_read = "admin:model_runs:read"
    admin_users_role_update = "admin:users:role:update"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.guest: frozenset(),
    Role.user: frozenset(
        {
            Permission.upload_create,
            Permission.interview_read,
            Permission.interview_create,
            Permission.interview_update,
            Permission.interview_delete,
            Permission.interview_rebuild,
            Permission.job_read,
            Permission.qa_read,
            Permission.report_read,
            Permission.transcript_read,
        }
    ),
    Role.manager: frozenset(
        {
            Permission.upload_create,
            Permission.interview_read,
            Permission.interview_create,
            Permission.interview_update,
            Permission.interview_delete,
            Permission.interview_rebuild,
            Permission.job_read,
            Permission.qa_read,
            Permission.report_read,
            Permission.transcript_read,
            Permission.admin_model_runs_read,
        }
    ),
    Role.admin: frozenset(set(Permission)),
}


def normalize_role(role: str | Role | None) -> Role:
    if isinstance(role, Role):
        return role
    if isinstance(role, str):
        try:
            return Role(role)
        except ValueError:
            return Role.user
    return Role.user


def permissions_for_role(role: str | Role | None) -> set[Permission]:
    return set(ROLE_PERMISSIONS.get(normalize_role(role), frozenset()))


def permission_values(role: str | Role | None) -> list[str]:
    return sorted(permission.value for permission in permissions_for_role(role))

