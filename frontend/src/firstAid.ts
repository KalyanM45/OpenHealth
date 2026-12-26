/**
 * First-aid steps, bundled with the app so they open even when the server does not answer.
 *
 * Based on current Resuscitation Council, Red Cross, NHS and WHO public guidance. Keep each step to one action.
 * Baby and child steps follow the 2025 guidelines of Resuscitation Council UK and the American Heart Association: thumbs or the
 * heel of one hand, no longer two fingers.
 * Ids are also used by backend/app/tools/ask.py.
 */
export interface Guide {
  id: string;
  name: string;
  /** How to recognise it. */
  signs: string;
  /** Whether to call an ambulance before anything else. */
  call: "now" | "if" | "rarely";
  callIf?: string;
  steps: string[];
  never?: string[];
  /** Other steps for a baby or child. They replace the ones above, so that nobody reads the wrong ones first. */
  young?: { name: string; signs?: string; steps: string[]; never?: string[] };
  /** What to do once the danger is over. */
  after?: string[];
  also?: { title: string; steps: string[] }[];
  /** Compressions need a rhythm. */
  beat?: boolean;
  words?: string;
}

/** The ones where seconds count, first on the page. */
export const URGENT = ["cpr", "choking", "bleeding", "heart-attack", "stroke"];

const PLAIN = new Set(
  "a an and are at has he her his i in is it my not of on or our she someone somebody something the their them they to was we with can cannot can't cant won't wont very much help please got get having from".split(
    " ",
  ),
);

/** "burned", "burning" and "burns" are one word. */
const root = (word: string) => (word.length > 4 ? word.replace(/(ing|ed|es|s|e)$/, "") : word);
const roots = (text: string) =>
  text
    .toLowerCase()
    .replace(/’/g, "'")
    .split(/[^a-z']+/)
    .filter((w) => w && !PLAIN.has(w))
    .map(root);

/** Guides that fit everyday words, best first: "hot oil", "hit his head", "can't breathe". */
export function guidesFor(text: string): Guide[] {
  const asked = [...new Set(roots(text))];
  if (!asked.length) return [];
  const score = (g: Guide) => {
    const [name, words, signs] = [g.name, g.words ?? "", g.signs].map(roots);
    const has = (list: string[], word: string) => list.some((w) => w === word || (word.length > 2 && w.startsWith(word)));
    return asked.reduce((sum, word) => sum + (has(name, word) ? 4 : has(words, word) ? 3 : word.length > 3 && has(signs, word) ? 1 : 0), 0);
  };
  const found = GUIDES.map((g) => ({ g, points: score(g) })).filter((f) => f.points > 0);
  return found.sort((a, b) => b.points - a.points).map((f) => f.g);
}

/** The address of a guide, with the steps for babies open when a baby was mentioned. */
export const aidPath = (g: Guide, asked = "") => `/first-aid/${g.id}${g.young && /\b(baby|babies|infant|newborn|toddler)\b/i.test(asked) ? "?young" : ""}`;

export const GUIDES: Guide[] = [
  {
    id: "cpr",
    name: "Not breathing (CPR)",
    signs: "Does not respond, and is not breathing or only gasping.",
    call: "now",
    words: "cardiac arrest collapsed unconscious stopped heart breathing breathe breath pulse lifeless baby child",
    beat: true,
    steps: [
      "Call for an ambulance on speaker. Send someone for a defibrillator (AED).",
      "Lay them flat on their back on something firm.",
      "Put the heel of one hand in the centre of the chest and your other hand on top. Lock your elbows.",
      "Push straight down 5 to 6 cm, 100 to 120 times a minute. Let the chest come all the way back up each time.",
      "If you are trained, give 2 breaths after every 30 pushes. If not, just keep pushing.",
      "When the defibrillator arrives, switch it on and do what it says.",
      "Do not stop until they breathe normally, help takes over, or you cannot go on. Swap every 2 minutes if you can.",
    ],
    young: {
      name: "Child or baby",
      steps: [
        "Call for an ambulance on speaker. Send someone for a defibrillator (AED).",
        "Lay them flat on something firm. Lift the chin and tilt a child's head back a little. Keep a baby's head level.",
        "Give 5 rescue breaths, one second each. With a baby, cover the mouth and nose with your mouth.",
        "Push the centre of the chest down by a third of its depth, 100 to 120 times a minute. Child: one or two hands. Baby: both thumbs, with your hands round the chest.",
        "After every 30 pushes, give 2 breaths. If you cannot give breaths, just keep pushing.",
        "When the defibrillator arrives, switch it on and do what it says.",
        "Do not stop until they breathe normally, help takes over, or you cannot go on.",
      ],
    },
  },
  {
    id: "choking",
    name: "Choking",
    signs: "Cannot speak, cough or breathe. May hold their throat or turn blue.",
    call: "if",
    callIf: "the blockage does not clear after three rounds, or they pass out",
    words: "choke food stuck throat heimlich breathe breathing breath baby child swallowed",
    steps: [
      "If they can cough, tell them to keep coughing. Do nothing else.",
      "If they cannot, lean them forward and give up to 5 sharp blows between the shoulder blades with the heel of your hand.",
      "If that fails, stand behind them. Put a fist just above the belly button, hold it with your other hand, and pull sharply in and up, up to 5 times.",
      "Keep switching: 5 back blows, 5 pulls.",
      "If they pass out, start CPR.",
    ],
    never: ["Do not reach into the mouth for something you cannot see."],
    young: {
      name: "Baby under 1",
      signs: "Cannot cry, cough or breathe. May turn blue.",
      steps: [
        "If the baby is crying or coughing hard, let them cough. Watch closely.",
        "If not, lay the baby face down along your forearm, head lower than the chest. Give up to 5 firm blows between the shoulder blades with the heel of your hand.",
        "If that fails, turn the baby face up. Give up to 5 sharp pushes in the centre of the chest with the heel of one hand.",
        "Keep switching: 5 back blows, 5 chest pushes.",
        "If the baby goes limp or stops responding, start CPR.",
      ],
      never: ["Never squeeze a baby's belly.", "Do not reach into the mouth for something you cannot see."],
    },
    also: [
      { title: "Pregnant, or too large to reach round", steps: ["Pull on the centre of the chest instead of the belly."] },
      { title: "If you are alone", steps: ["Push your belly hard against the back of a chair or a counter edge."] },
    ],
  },
  {
    id: "bleeding",
    name: "Heavy bleeding",
    signs: "Blood that spurts, soaks through a dressing or will not stop.",
    call: "now",
    words: "cut wound blood knife stab deep gash dog cat animal bite",
    steps: [
      "Press hard on the wound with a clean cloth, or your hand if there is nothing else.",
      "Keep pressing without lifting to look. If blood soaks through, add more cloth on top.",
      "Lay them down and keep them warm.",
      "Once it slows, bandage firmly over the cloth.",
      "If an arm or leg keeps bleeding heavily and you have a tourniquet, tighten it 5 to 7 cm above the wound, not over a joint, until the bleeding stops. Note the time.",
    ],
    never: ["Do not pull out anything stuck in the wound. Press on either side of it."],
  },
  {
    id: "heart-attack",
    name: "Heart attack",
    signs: "Pressure or pain in the chest, which may spread to the arm, jaw or back. Sweating, sickness, short of breath.",
    call: "now",
    words: "chest pain tight pressure",
    steps: [
      "Call for an ambulance. Do not drive them yourself unless there is no other way.",
      "Sit them down, leaning back with knees bent. Loosen tight clothes.",
      "Ask if they are allergic to aspirin or have been told not to take it. If not, let them slowly chew one 300 mg aspirin.",
      "If they have their own angina spray or tablets, help them use it.",
      "Stay with them. If they stop breathing, start CPR.",
    ],
  },
  {
    id: "stroke",
    name: "Stroke",
    signs: "Face drooping on one side, an arm that drifts down, slurred speech. Any one of these is enough.",
    call: "now",
    words: "face droop slurred speech numb arm weak",
    steps: [
      "Call for an ambulance straight away, even if it passes.",
      "Note the time it started, or when they were last well. Treatment depends on it.",
      "Lay them on their side if they are drowsy or being sick.",
      "Stay with them and keep them calm.",
    ],
    never: ["Do not give food, drink or aspirin. They may not swallow safely, and some strokes are bleeds."],
  },
  {
    id: "allergy",
    name: "Severe allergic reaction",
    signs: "Swollen lips, tongue or throat, trouble breathing, a sudden rash, faintness, after food, a sting or a medicine.",
    call: "now",
    words: "anaphylaxis epipen bee sting peanut allergic swelling swollen tongue lips breathe breathing breath rash hives",
    steps: [
      "Use their adrenaline pen if they have one: press it hard into the outer thigh, through clothes if needed.",
      "Call for an ambulance and say “anaphylaxis”.",
      "Lay them flat with legs raised. If breathing is hard, let them sit up. Do not let them stand or walk.",
      "If they are no better after 5 minutes, use a second pen.",
      "If they stop breathing, start CPR.",
    ],
  },
  {
    id: "seizure",
    name: "Seizure",
    signs: "Shaking, stiffening or staring, and not responding.",
    call: "if",
    callIf: "it lasts over 5 minutes, repeats, is their first, happens in water or pregnancy, or they are hurt",
    words: "fit fitting epilepsy epileptic convulsion shaking",
    steps: [
      "Look at the clock and time it.",
      "Move hard or sharp things away. Put something soft under their head.",
      "When the shaking stops, roll them onto their side.",
      "Stay until they are fully awake, and tell them what happened.",
    ],
    never: ["Do not hold them down.", "Do not put anything in their mouth."],
  },
  {
    id: "burns",
    name: "Burns and scalds",
    signs: "Red, blistered, white or charred skin after heat, steam, chemicals or electricity.",
    call: "if",
    callIf: "it is larger than their hand, deep, white or charred, on the face or genitals, or from chemicals or electricity",
    words: "burnt scald hot water oil pan stove iron fire steam chemical",
    steps: [
      "Hold the burn under cool running water for 20 minutes. This still helps up to 3 hours later.",
      "Take off rings, watches and clothing near it, unless stuck to the skin.",
      "Cover it loosely with cling film or a clean plastic bag.",
      "Keep the rest of the body warm.",
    ],
    never: ["No ice, butter, oil or toothpaste.", "Do not burst blisters."],
    after: [
      "Take paracetamol or ibuprofen for the pain, as the packet says.",
      "Have it seen by a doctor if it blisters on a hand, foot or joint.",
      "See a doctor if the pain gets worse, or it turns hot, swollen or leaks pus.",
    ],
  },
  {
    id: "head-injury",
    name: "Hit on the head",
    signs: "A blow to the head. There may be a bump, a headache or feeling dazed.",
    call: "if",
    callIf:
      "they were knocked out, are hard to wake, have a seizure, are confused, see or speak badly, have a dent in the skull, or clear fluid comes from an ear or the nose",
    words: "hit head bump bang bumped banged knocked concussion fell fall",
    steps: [
      "Sit them down and keep them still. If the neck may be hurt, do not move them.",
      "Hold a wrapped cold pack on the bump for up to 20 minutes.",
      "Press gently on a cut with a clean cloth, unless something is stuck in it or the skull feels soft.",
      "If they are sick, or are not themselves, have them seen at a hospital today.",
      "Make sure someone stays with them for the first 48 hours.",
    ],
    never: ["Do not let them drive, drink alcohol or play sport today."],
    after: ["Take paracetamol for the headache, not ibuprofen or aspirin.", "See a doctor if it still bothers them after 2 weeks."],
  },
  {
    id: "poisoning",
    name: "Poisoning or overdose",
    signs: "Swallowed, breathed in or touched something harmful, or took too much medicine. They may still look well.",
    call: "now",
    words: "overdose bleach tablets pills swallowed drank poison chemical",
    steps: [
      "Move them to fresh air if it was a gas or fumes, without breathing it in yourself.",
      "Call for an ambulance or your poison centre, even if they feel fine.",
      "Keep the packet or bottle, and tell them what, how much and when.",
      "If they are drowsy, lay them on their side.",
      "For chemicals on skin or in eyes, rinse with running water for 20 minutes.",
    ],
    never: ["Do not make them sick.", "Do not give anything to eat or drink unless the poison centre says so."],
  },
  {
    id: "low-sugar",
    name: "Low blood sugar",
    signs: "Shaky, sweating, confused, hungry or bad-tempered, in someone with diabetes.",
    call: "if",
    callIf: "they pass out, cannot swallow, or are no better after 15 minutes",
    words: "hypo diabetes diabetic insulin hypoglycaemia shaky",
    steps: [
      "Give something sugary at once: a small glass of juice or normal fizzy drink, or 4 to 5 glucose tablets.",
      "Wait 10 to 15 minutes. If they are no better, give the same again.",
      "Once they feel better, give a snack such as bread or a biscuit.",
    ],
    never: ["Give nothing by mouth to someone who is not awake."],
  },
  {
    id: "heatstroke",
    name: "Heatstroke",
    signs: "Very hot, confused, headache, may stop sweating or collapse.",
    call: "now",
    words: "sun sunstroke hot heat exhaustion overheated",
    steps: [
      "Move them somewhere cool and take off outer clothing.",
      "Cool them fast: pour or sponge on cold water and fan them, or use cold water up to the neck.",
      "Put cold packs in the armpits, groin and on the neck.",
      "If they are fully awake, give small sips of water.",
      "Keep cooling until help comes.",
    ],
  },
  {
    id: "snake-bite",
    name: "Snake bite",
    signs: "Puncture marks, pain or swelling. Assume it is venomous.",
    call: "now",
    words: "bitten bit bite venom",
    steps: [
      "Move away from the snake. Remember its colour if you saw it, but do not chase it.",
      "Keep the person still and calm. Moving spreads venom.",
      "Take off rings, watches and tight clothing.",
      "Splint the bitten arm or leg so that it cannot move, and carry them.",
      "Get to a hospital that has antivenom. Note the time of the bite.",
    ],
    never: ["Do not cut the bite, suck it, ice it or tie a tight band round the limb."],
  },
  {
    id: "electric-shock",
    name: "Electric shock",
    signs: "Contact with a live wire or appliance.",
    call: "now",
    words: "electrocuted electricity current socket wire",
    steps: [
      "Do not touch them yet. Switch the power off at the mains.",
      "If you cannot, stand on something dry and push the source away with a dry wooden or plastic object.",
      "Stay at least 20 metres away from high-voltage lines.",
      "Once it is safe, check their breathing. If they are not breathing, start CPR.",
      "Cool any burns under running water. Every shock needs a medical check.",
    ],
  },
  {
    id: "drowning",
    name: "Drowning",
    signs: "Pulled from water and not responding, or coughing and short of breath.",
    call: "now",
    words: "drown drowned water pool sea",
    steps: [
      "Get them out only if you can do it safely. Throw or reach something to them first.",
      "If they are not breathing, tilt the head back and give 5 rescue breaths.",
      "Then start CPR: 30 pushes to 2 breaths.",
      "If they are breathing, lay them on their side and keep them warm.",
      "Everyone who needed help needs a hospital check, even if they feel fine.",
    ],
  },
  {
    id: "fracture",
    name: "Broken bone",
    signs: "Pain, swelling, an odd shape, or cannot put weight on it.",
    call: "if",
    callIf: "bone shows, it bleeds heavily, or it may be the head, neck, back, hip or thigh",
    words: "fracture fractured broke broken bone arm leg wrist finger ankle hip",
    steps: [
      "Keep it still in the position you found it. Support it with your hands, cushions or clothing.",
      "Stop any bleeding by pressing around the bone, not on it.",
      "Put a wrapped cold pack on it for up to 20 minutes.",
      "Get them to hospital.",
    ],
    never: ["Do not try to straighten it.", "Do not move someone with a neck or back injury unless they are in danger."],
  },
  {
    id: "fainting",
    name: "Fainting",
    signs: "Pale, dizzy, then briefly passes out.",
    call: "if",
    callIf: "they do not wake within 1 minute, are pregnant, hurt, or had chest pain",
    words: "faint dizzy passed out blackout collapsed unconscious",
    steps: [
      "Lay them down and raise their legs.",
      "Loosen tight clothing and give them air.",
      "When they wake, let them sit up slowly.",
      "If they do not wake, check their breathing. If they are not breathing normally, start CPR.",
    ],
  },
  {
    id: "nosebleed",
    name: "Nosebleed",
    signs: "Blood from one or both nostrils.",
    call: "if",
    callIf: "it lasts over 30 minutes, is very heavy, or followed a blow to the head",
    words: "nose nosebleed blood bleeding",
    steps: [
      "Sit up and lean forward, not back.",
      "Pinch the soft part of the nose, just above the nostrils, for 10 to 15 minutes without letting go. Breathe through your mouth.",
      "Spit out any blood.",
      "Do not blow or pick your nose for the rest of the day.",
    ],
  },
  {
    id: "sprain",
    name: "Sprain",
    signs: "A twisted joint that is painful, swollen or bruised.",
    call: "rarely",
    words: "twisted twist ankle knee wrist swollen",
    steps: [
      "Rest it, and take off anything tight before it swells.",
      "Put a wrapped cold pack on it for up to 20 minutes, every 2 to 3 hours.",
      "Bandage it firmly, but not so tight that toes or fingers tingle.",
      "Raise it on a pillow.",
      "Start moving it gently after 2 to 3 days. If you cannot put weight on it, have it X-rayed.",
    ],
  },
  {
    id: "bee-sting",
    name: "Bee or wasp sting",
    signs: "Sharp pain, then a red swollen patch.",
    call: "if",
    callIf: "lips, tongue or throat swell, breathing is hard, or they feel faint",
    words: "stung sting insect wasp bee hornet",
    steps: [
      "Remove the sting quickly by scraping it sideways with a fingernail or card.",
      "Wash with soap and water.",
      "Hold a cold cloth on it for 10 minutes or more.",
      "Watch for an allergic reaction for the next hour.",
    ],
  },
  {
    id: "frostbite",
    name: "Frostbite",
    signs: "Cold, numb, pale or waxy skin, usually fingers, toes, nose or ears.",
    call: "if",
    callIf: "skin stays white, hard or numb, or they are shivering, confused or drowsy",
    words: "cold numb frozen fingers toes snow",
    steps: [
      "Get them indoors and out of wet clothes.",
      "Warm the area in water at 37 to 39°C for about 30 minutes, only if it cannot freeze again.",
      "Wrap it loosely in clean, dry cloth and keep fingers and toes apart.",
      "Do not walk on frostbitten feet if you can avoid it.",
    ],
    never: ["Do not rub it, or warm it with a fire or heater."],
  },
  {
    id: "blister",
    name: "Blister",
    signs: "A small pocket of fluid from rubbing.",
    call: "rarely",
    words: "shoe rubbing rubbed heel",
    steps: [
      "Leave it whole. The skin over it keeps germs out.",
      "Cover it with a soft plaster or padded dressing.",
      "If it bursts by itself, wash it, let the fluid drain and cover it. Do not peel the skin.",
      "See a doctor if it turns hot, red or fills with pus.",
    ],
  },
];

/** The ambulance number where the person seems to be, from the clock's time zone. 112 also works on most mobiles worldwide. */
export function emergencyNumber(zone = Intl.DateTimeFormat().resolvedOptions().timeZone): string {
  if (/^Europe\/(London|Belfast|Jersey|Guernsey|Isle_of_Man)$/.test(zone)) return "999";
  if (/^(Australia\/|Antarctica\/Macquarie)/.test(zone)) return "000";
  if (zone === "Pacific/Auckland") return "111";
  if (
    /^(US|Canada)\//.test(zone) ||
    /^America\/(New_York|Detroit|Chicago|Denver|Boise|Phoenix|Los_Angeles|Anchorage|Juneau|Toronto|Vancouver|Edmonton|Winnipeg|Regina|Halifax|St_Johns|Indiana|Kentucky)/.test(
      zone,
    ) ||
    zone === "Pacific/Honolulu"
  )
    return "911";
  return "112";
}
