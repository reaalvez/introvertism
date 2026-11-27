from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.resources import RoomClosureCreate, RoomCreate, RoomRead

router = APIRouter(prefix="/rooms", tags=["Rooms & Facilities"])


@router.get("", response_model=list[RoomRead], summary="List campus rooms")
def list_rooms() -> list[RoomRead]:
    raise NotImplementedDomainError("GET /api/v1/rooms")


@router.post("", response_model=RoomRead, summary="Create campus room")
def create_room(payload: RoomCreate) -> RoomRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/rooms")


@router.post("/{room_id}/unavailability", response_model=MessageResponse, summary="Record room closure or external booking")
def add_room_unavailability(room_id: int, payload: RoomClosureCreate) -> MessageResponse:
    _ = (room_id, payload)
    raise NotImplementedDomainError("POST /api/v1/rooms/{room_id}/unavailability")
