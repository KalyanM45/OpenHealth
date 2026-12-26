from fastapi import APIRouter

from app.api.deps import ContainerDep
from app.tools.food import DietPlan, DietSummary

router = APIRouter(prefix="/food", tags=["food"])


@router.get("")
def list_diets(container: ContainerDep) -> list[DietSummary]:
    return container.food.summaries()


@router.get("/{diet_ids}")
def get_diet(diet_ids: str, container: ContainerDep, without: str = "") -> DietPlan:
    """`diet_ids` and `without` take several names with commas between them: /food/heart,diabetes?without=fish"""
    return container.food.plan_for(diet_ids, without)
