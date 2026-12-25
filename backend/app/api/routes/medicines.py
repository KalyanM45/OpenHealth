from typing import Annotated

from fastapi import APIRouter, Query, UploadFile

from app.api.deps import ContainerDep
from app.tools.medicines import MAX_PHOTO, Medicine, PhotoReading

router = APIRouter(prefix="/medicines", tags=["medicines"])


@router.get("")
async def look_up(name: Annotated[str, Query(min_length=2, max_length=80)], container: ContainerDep) -> Medicine:
    return await container.medicines.look_up(name)


@router.get("/names")
def suggest(q: Annotated[str, Query(min_length=2, max_length=60)], container: ContainerDep) -> list[str]:
    return container.medicines.names.suggest(q)


@router.post("/photo")
async def read_photo(file: UploadFile, container: ContainerDep) -> PhotoReading:
    # One byte past the limit is enough to know that a file is too large.
    return await container.medicines.read_photo(await file.read(MAX_PHOTO + 1))
