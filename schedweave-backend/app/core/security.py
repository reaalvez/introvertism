from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    """Roles aligned with both frontend shell and PRD §5 / §7.1."""

    ADMINISTRATOR = "Administrator"
    REGISTRAR = "Registrar"
    COORDINATOR = "Coordinator"
    FACULTY = "Faculty"
    RESEARCHER = "Researcher"
    STUDENT = "Student"
    SYSTEM_ADMIN = "SystemAdmin"


ALL_ADMIN_PAGES: tuple[str, ...] = (
    "dashboard",
    "terms",
    "catalog",
    "faculty",
    "rooms",
    "constraints",
    "generate",
    "workspace",
    "repair",
    "diagnostics",
    "analytics",
    "benchmarks",
    "portal",
)

ROLE_ALLOWED_PAGES: dict[Role, tuple[str, ...]] = {
    Role.ADMINISTRATOR: ALL_ADMIN_PAGES,
    Role.REGISTRAR: ("dashboard", "terms", "catalog", "workspace", "analytics"),
    Role.COORDINATOR: ALL_ADMIN_PAGES,
    Role.FACULTY: ("portal",),
    Role.RESEARCHER: ("dashboard", "analytics", "benchmarks"),
    Role.STUDENT: ("workspace",),
    Role.SYSTEM_ADMIN: ("dashboard",),
}


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Server-side authenticated actor attached to requests after token/session verification."""

    user_id: int
    auth_subject: str
    email: str
    display_name: str
    avatar: str
    role: Role
    department_ids: tuple[int, ...] = ()
    faculty_id: int | None = None

    def has_any_role(self, *roles: Role) -> bool:
        return self.role in roles

    def can_access_department(self, department_id: int) -> bool:
        if self.role in (Role.ADMINISTRATOR, Role.REGISTRAR, Role.SYSTEM_ADMIN):
            return True
        return department_id in self.department_ids


def get_allowed_pages(role: Role) -> tuple[str, ...]:
    return ROLE_ALLOWED_PAGES[role]
