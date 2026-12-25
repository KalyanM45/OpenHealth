from fastapi import APIRouter

from app.api.deps import ContainerDep
from app.tools.food import DietPlan, DietSummary

router = APIRouter(prefix="/food", tags=["food"])


@router.get("")
def list_diets(container: ContainerDep) -> list[DietSummary]:
    return container.food.summaries()


@router.get("/{diet_id}")
def get_diet(diet_id: str, container: ContainerDep) -> DietPlan:
    return container.food.plan_for(diet_id)
