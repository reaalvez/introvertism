from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.academic import (
    CourseCreate,
    CourseRead,
    OfferingCreate,
    OfferingRead,
    ProgramCreate,
    ProgramRead,
    SectionCreate,
    SectionRead,
)

router = APIRouter(prefix="/catalog", tags=["Academic Catalog"])


@router.get("/programs", response_model=list[ProgramRead], summary="List academic programs")
def list_programs() -> list[ProgramRead]:
    raise NotImplementedDomainError("GET /api/v1/catalog/programs")


@router.post("/programs", response_model=ProgramRead, summary="Create academic program")
def create_program(payload: ProgramCreate) -> ProgramRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/catalog/programs")


@router.get("/courses", response_model=list[CourseRead], summary="List courses")
def list_courses() -> list[CourseRead]:
    raise NotImplementedDomainError("GET /api/v1/catalog/courses")


@router.post("/courses", response_model=CourseRead, summary="Create course")
def create_course(payload: CourseCreate) -> CourseRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/catalog/courses")


@router.get("/sections", response_model=list[SectionRead], summary="List sections / cohorts")
def list_sections() -> list[SectionRead]:
    raise NotImplementedDomainError("GET /api/v1/catalog/sections")


@router.post("/sections", response_model=SectionRead, summary="Create section / cohort")
def create_section(payload: SectionCreate) -> SectionRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/catalog/sections")


@router.get("/offerings", response_model=list[OfferingRead], summary="List course offerings and meeting requirements")
def list_offerings() -> list[OfferingRead]:
    raise NotImplementedDomainError("GET /api/v1/catalog/offerings")


@router.post("/offerings", response_model=OfferingRead, summary="Create course offering with meeting requirements")
def create_offering(payload: OfferingCreate) -> OfferingRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/catalog/offerings")
