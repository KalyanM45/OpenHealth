"""Which everyday foods suit a condition, worked out from USDA nutrient values rather than written by hand.

"High" and "source of" follow published per-100 g limits: the UK front-of-pack scheme for saturated fat, sugar and
salt, and EU nutrition-claim rules (15% and 30% of the daily reference intake) for vitamins, minerals and fibre.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.core.exceptions import DiseaseNotFoundError
from app.core.logging import get_logger
from app.tools.data import load

logger = get_logger("tools.food")

# name shown, unit, "source of" amount, "high" amount, all per 100 g
NUTRIENTS: dict[str, tuple[str, str, float, float]] = {
    "saturated": ("saturated fat", "g", 1.5, 5),
    "sugar": ("sugar", "g", 5, 22.5),
    "sodium": ("sodium", "mg", 120, 600),
    "fibre": ("fibre", "g", 3, 6),
    "potassium": ("potassium", "mg", 300, 600),
    "phosphorus": ("phosphorus", "mg", 105, 210),
    "iron": ("iron", "mg", 2.1, 4.2),
    "vitamin_c": ("vitamin C", "mg", 12, 24),
    "folate": ("folate", "µg", 30, 60),
    "calcium": ("calcium", "mg", 120, 240),
    "protein": ("protein", "g", 10, 20),
}
GROUPS = ["Vegetables", "Fruit", "Beans and lentils", "Grains", "Nuts and seeds", "Fish, meat and eggs", "Dairy"]
DRINKS = {"Cola", "Orange juice", "Coconut water"}
#: What people leave out, and the foods in the list that hold it.
LEFT_OUT = {
    "fish": {"Salmon", "Sardines, tinned", "Mackerel", "Tuna, tinned in water", "Prawns", "Cod"},
    "meat": {"Chicken breast", "Chicken liver", "Lean beef", "Fatty beef mince", "Lamb", "Bacon", "Sausage", "Ham", "Salami"},
    "eggs": {"Eggs", "Doughnut"},
    "dairy": {"Milk chocolate", "Pizza", "Doughnut"},
    "nuts": set(),
}
LEFT_OUT_GROUPS = {"dairy": "Dairy", "nuts": "Nuts and seeds"}
SUGARY_DRINK = 5  # g per 100 ml, where the UK drinks levy starts


@dataclass(frozen=True)
class Diet:
    id: str
    name: str
    aim: str
    want: tuple[str, ...]
    limit: tuple[str, ...]
    notes: tuple[str, ...]
    #: Stricter "too much" amounts than the general ones.
    caps: dict[str, float] = field(default_factory=dict)
    #: Foods to leave out for a reason the nutrients do not show.
    avoid: dict[str, str] = field(default_factory=dict)
    refined: bool = False
    #: Joined from several, one of which only limits. Then foods low in all that is limited are good too.
    low_is_good: bool = False


DIETS = [
    Diet(
        "heart", "Heart disease or high cholesterol", "Less saturated fat and salt, more fibre.",
        ("fibre",), ("saturated", "sodium", "sugar"),
        ("Swap butter and ghee for vegetable oils.", "Eat fish twice a week, one of them oily."),
    ),
    Diet(
        "blood-pressure", "High blood pressure", "Less salt, more potassium and fibre.",
        ("potassium", "fibre"), ("sodium", "saturated"),
        (
            "Most salt is already in bought food such as bread, sauces and snacks.",
            "Do not raise your potassium if you have kidney disease or take a potassium-sparing medicine, unless your doctor agrees.",
        ),
    ),
    Diet(
        "diabetes", "Diabetes", "Slower carbohydrate, more fibre, no sugary drinks.",
        ("fibre", "protein"), ("sugar", "saturated", "sodium"),
        (
            "Portion size matters as much as the food: carbohydrate raises blood sugar even in healthy foods.",
            "If you take insulin or tablets that can cause low blood sugar, keep something sugary with you.",
        ),
        refined=True,
    ),
    Diet(
        "kidney", "Chronic kidney disease", "Less salt, and often less potassium and phosphorus.",
        (), ("sodium", "potassium", "phosphorus"),
        (
            "Whether you need to limit potassium or phosphorus depends on your blood tests. Ask before cutting foods out.",
            "Boiling vegetables and throwing the water away removes some potassium.",
        ),
        caps={"potassium": 200, "phosphorus": 150},
    ),
    Diet(
        "liver", "Fatty liver", "Less sugar and saturated fat, more fibre.",
        ("fibre",), ("sugar", "saturated"),
        ("Losing weight slowly helps the liver most.", "Avoid alcohol."), refined=True,
    ),
    Diet(
        "anaemia", "Low iron", "More iron, with vitamin C to help absorb it.",
        ("iron", "vitamin_c"), (),
        ("Eat vitamin C with plant sources of iron.", "Keep tea and coffee for between meals: they block iron.",
         "Find out why your iron is low before relying on food alone."),
    ),
    Diet(
        "pregnancy", "Pregnancy", "More folate, iron and calcium.",
        ("folate", "iron", "calcium"), ("saturated", "sugar", "sodium"),
        ("Food is not enough for folate: take folic acid as your midwife or doctor advises.",
         "Cook meat, fish and eggs through, and avoid unpasteurised milk."),
        avoid={"Chicken liver": "too much vitamin A for pregnancy", "Salami": "cured meat can carry listeria and toxoplasma unless cooked"},
    ),
    Diet(
        "bones", "Weak bones", "More calcium and protein, less salt.",
        ("calcium", "protein"), ("sodium",),
        ("You also need vitamin D to use calcium. It comes mostly from sunlight or a supplement.",),
    ),
    Diet(
        "constipation", "Constipation", "More fibre.",
        ("fibre",), (),
        ("Add fibre slowly and drink more water with it.", "See a doctor if it lasts, or if there is blood or weight loss."),
    ),
]  # fmt: skip


class DietSummary(BaseModel):
    id: str
    name: str
    aim: str


class Food(BaseModel):
    name: str
    group: str
    #: What decided it, strongest first, e.g. "7.9 g fibre".
    why: list[str]
    fdc_id: int
    #: Everyday words that also find it, such as "fish" for salmon.
    tags: list[str] = []


class DietPlan(DietSummary):
    #: What was left out, such as "fish".
    without: list[str] = []
    notes: list[str]
    choose: list[Food]
    limit: list[Food]


class FoodService:
    """Sorts every food into "choose" or "limit" for a diet, with the nutrients that decided it."""

    def __init__(self, foods: list[dict] | None = None, diets: list[Diet] | None = None) -> None:
        self.foods = load("foods") if foods is None else foods
        self.diets = {d.id: d for d in (DIETS if diets is None else diets)}

    def summaries(self) -> list[DietSummary]:
        return [DietSummary(id=d.id, name=d.name, aim=d.aim) for d in self.diets.values()]

    def plan_for(self, diet_ids: str, without: str = "") -> DietPlan:
        """One plan for one or more conditions, such as "diabetes,heart". `without` names what someone does not eat."""
        try:
            chosen = [self.diets[i] for i in dict.fromkeys(diet_ids.split(","))]
        except KeyError:
            raise DiseaseNotFoundError("There is no food guide for that condition") from None
        left_out = [w for w in LEFT_OUT if w in without.split(",")]
        plan = self.plan(self.combine(chosen), left_out)
        logger.info("Food guide built", extra={"diet": plan.id, "choose": len(plan.choose), "limit": len(plan.limit)})
        return plan

    @staticmethod
    def combine(diets: list[Diet]) -> Diet:
        """The strictest limit of each wins, and a food that is wrong for one condition is wrong for all."""
        if len(diets) == 1:
            return diets[0]
        limit = tuple(dict.fromkeys(n for d in diets for n in d.limit))
        caps: dict[str, float] = {}
        for d in diets:
            for nutrient, cap in d.caps.items():
                caps[nutrient] = min(cap, caps.get(nutrient, cap))
        return Diet(
            id=",".join(d.id for d in diets),
            name=" + ".join(d.name for d in diets),
            aim=" ".join(d.aim for d in diets),
            want=tuple(dict.fromkeys(n for d in diets for n in d.want if n not in limit)),
            limit=limit,
            notes=tuple(dict.fromkeys(n for d in diets for n in d.notes)),
            caps=caps,
            avoid={food: why for d in diets for food, why in d.avoid.items()},
            refined=any(d.refined for d in diets),
            low_is_good=any(not d.want for d in diets),
        )

    @staticmethod
    def _tags(food: dict) -> list[str]:
        return [w for w, names in LEFT_OUT.items() if food["name"] in names or food["group"] == LEFT_OUT_GROUPS.get(w)]

    def plan(self, diet: Diet, without: Sequence[str] = ()) -> DietPlan:
        choose, limit = [], []
        for food in self.foods:
            tags = self._tags(food)
            if set(tags) & set(without):
                continue
            against, for_it = self._against(diet, food), self._in_favour(diet, food)
            reasons, into = (against, limit) if against else (for_it, choose)
            if reasons:
                reasons.sort(reverse=True)
                shown = Food(
                    name=food["name"], group=food["group"], fdc_id=food["fdc_id"], tags=tags, why=[text for _, text in reasons]
                )
                into.append((sum(score for score, _ in reasons), shown))
        # By food group, because 100 g of seeds and 100 g of spinach are not comparable portions.
        order = {g: i for i, g in enumerate(GROUPS)}
        ranked = [[f for _, f in sorted(side, key=lambda x: (order.get(x[1].group, 9), -x[0], x[1].name))] for side in (choose, limit)]
        return DietPlan(
            id=diet.id, name=diet.name, aim=diet.aim, notes=list(diet.notes), without=list(without), choose=ranked[0], limit=ranked[1]
        )

    def _against(self, diet: Diet, food: dict) -> list[tuple[float, str]]:
        """Reasons against a food, each with how far past the limit it is."""
        n, found = food["per100"], []
        if food["name"] == "Salted peanuts" and "sodium" in diet.limit:
            return [(1, "salted, so choose plain ones")]
        if food["name"] in diet.avoid:
            return [(99, diet.avoid[food["name"]])]
        for key in diet.limit:
            cap = diet.caps.get(key, NUTRIENTS[key][3])
            if key == "sugar" and food["name"] in DRINKS:
                cap = SUGARY_DRINK
            value = n.get(key, 0)
            # Nuts, seeds, oily fish and most plant oils: some saturated fat, but mostly the healthier kind.
            if key == "saturated" and value <= n.get("fat", 0) / 4:
                continue
            if value > cap:
                found.append((value / cap, self._amount(key, value)))
        carbs = n.get("carbohydrate", 0)
        if diet.refined and carbs > 20 and food["group"] == "Grains" and n.get("fibre", 0) < carbs * 0.06:
            found.append((1.5, f"refined: {n.get('fibre', 0):g} g fibre to {carbs:.0f} g carbohydrate"))
        return found

    def _in_favour(self, diet: Diet, food: dict) -> list[tuple[float, str]]:
        n = food["per100"]
        if n.get("saturated", 0) > max(NUTRIENTS["saturated"][3], n.get("fat", 0) / 4):
            return []  # never worth recommending, whatever else is in it
        if diet.want:
            hits = [(n.get(k, 0) / NUTRIENTS[k][3], self._amount(k, n.get(k, 0))) for k in diet.want if n.get(k, 0) >= NUTRIENTS[k][2]]
            # Spreads and sweets do not become a good choice through one nutrient.
            if food["group"] == "Drinks, sweets and snacks" and food["name"] != "Popcorn, plain":
                return []
            if hits or not diet.low_is_good:
                return hits
        if food["group"] == "Drinks, sweets and snacks":
            return []
        worst = max(diet.limit, key=lambda k: n.get(k, 0) / diet.caps.get(k, NUTRIENTS[k][3]))
        share = n.get(worst, 0) / diet.caps.get(worst, NUTRIENTS[worst][3])
        return [(1 - share, f"only {self._amount(worst, n.get(worst, 0))}")] if share <= 0.85 else []

    @staticmethod
    def _amount(key: str, value: float) -> str:
        name, unit, *_ = NUTRIENTS[key]
        return f"{round(value) if value >= 10 else round(value, 1):g} {unit} {name}"
