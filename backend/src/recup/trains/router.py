import uuid

from fastapi import APIRouter, Response, status

from recup.core.deps import CipherDep, CurrentUser, SessionDep
from recup.trains import service
from recup.trains.schemas import ClaimIn, TrainsOut, TripFields, TripIn, TripOut

router = APIRouter(prefix="/me/trains", tags=["trains"])


@router.get("")
async def list_trips(user: CurrentUser, session: SessionDep, cipher: CipherDep) -> TrainsOut:
    """Tes trajets, ce que chaque compagnie te doit, et où en sont tes demandes."""
    return await service.list_trips(session, cipher, user.id)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_trip(body: TripIn, user: CurrentUser, session: SessionDep, cipher: CipherDep) -> TripOut:
    """Ajouter un trajet à la main (sans email)."""
    return await service.create_trip(session, cipher, user.id, body)


@router.patch("/{trip_id}")
async def update_trip(
    trip_id: uuid.UUID, body: TripFields, user: CurrentUser, session: SessionDep, cipher: CipherDep
) -> TripOut:
    """Compléter ou corriger un trajet : marque du train, prix payé, retard à l'arrivée..."""
    return await service.update_trip(session, cipher, user.id, trip_id, body)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_trip(trip_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Response:
    await service.delete_trip(session, user.id, trip_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{trip_id}/claim")
async def set_claim(
    trip_id: uuid.UUID, body: ClaimIn, user: CurrentUser, session: SessionDep, cipher: CipherDep
) -> TripOut:
    """Où en est ta demande : envoyée, réponse reçue, argent versé, refusée."""
    return await service.set_claim(session, cipher, user.id, trip_id, body)


@router.delete("/{trip_id}/claim")
async def clear_claim(
    trip_id: uuid.UUID, user: CurrentUser, session: SessionDep, cipher: CipherDep
) -> TripOut:
    """Annuler le suivi d'une demande notée par erreur."""
    return await service.clear_claim(session, cipher, user.id, trip_id)
