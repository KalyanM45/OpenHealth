/**
 * First-aid steps, bundled with the app so they open even when the server does not answer.
 *
 * Based on current Resuscitation Council, Red Cross, NHS and WHO public guidance. Keep each step to one action.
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
  also?: { title: string; steps: string[] }[];
  /** Compressions need a rhythm. */
  beat?: boolean;
  organ: string;
  words?: string;
}

export const GUIDES: Guide[] = [
  {
    id: "cpr",
    name: "Not breathing (CPR)",
    signs: "Does not respond, and is not breathing or only gasping.",
    call: "now",
    organ: "Heart",
    words: "cardiac arrest collapsed unconscious stopped heart",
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
    also: [
      {
        title: "For a child or baby",
        steps: [
          "Give 5 rescue breaths first.",
          "Push down a third of the depth of the chest: one hand for a child, two fingers or two thumbs for a baby.",
          "Carry on with 30 pushes to 2 breaths. If you are alone, do this for 1 minute before you call.",
        ],
      },
    ],
  },
  {
    id: "choking",
    name: "Choking",
    signs: "Cannot speak, cough or breathe. May hold their throat or turn blue.",
    call: "if",
    callIf: "the blockage does not clear after three rounds, or they pass out",
    organ: "Throat",
    words: "food stuck throat heimlich",
    steps: [
      "If they can cough, tell them to keep coughing. Do nothing else.",
      "If they cannot, lean them forward and give up to 5 sharp blows between the shoulder blades with the heel of your hand.",
      "If that fails, stand behind them. Put a fist just above the belly button, hold it with your other hand, and pull sharply in and up, up to 5 times.",
      "Keep switching: 5 back blows, 5 pulls.",
      "If they pass out, start CPR.",
    ],
    never: ["Do not reach into the mouth for something you cannot see."],
    also: [
      {
        title: "For a baby under 1",
        steps: [
          "Lay the baby face down along your forearm, head lower than the chest, and give up to 5 back blows.",
          "Turn the baby over and give up to 5 pushes with two fingers in the centre of the chest.",
          "Never squeeze a baby's belly.",
        ],
      },
      { title: "Pregnant, or too large to reach round", steps: ["Pull on the centre of the chest instead of the belly."] },
      { title: "If you are alone", steps: ["Push your belly hard against the back of a chair or a counter edge."] },
    ],
  },
  {
    id: "bleeding",
    name: "Heavy bleeding",
    signs: "Blood that spurts, soaks through a dressing or will not stop.",
    call: "now",
    organ: "Blood",
    words: "cut wound blood",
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
    organ: "Heart",
    words: "chest pain",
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
    organ: "Brain",
    words: "face droop slurred speech",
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
    organ: "Throat",
    words: "anaphylaxis epipen bee sting peanut",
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
    organ: "Brain",
    words: "fit epilepsy convulsion",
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
    callIf: "it is larger than their hand, deep, white or charred, or on the face, hands, feet or genitals",
    organ: "Skin",
    words: "scald hot water fire",
    steps: [
      "Hold the burn under cool running water for 20 minutes. This still helps up to 3 hours later.",
      "Take off rings, watches and clothing near it, unless stuck to the skin.",
      "Cover it loosely with cling film or a clean plastic bag.",
      "Keep the rest of the body warm.",
    ],
    never: ["No ice, butter, oil or toothpaste.", "Do not burst blisters."],
  },
  {
    id: "poisoning",
    name: "Poisoning or overdose",
    signs: "Swallowed, breathed in or touched something harmful, or took too much medicine. They may still look well.",
    call: "now",
    organ: "Liver",
    words: "overdose bleach tablets swallowed",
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
    organ: "Pancreas",
    words: "hypo diabetes insulin hypoglycaemia",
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
    organ: "Skin",
    words: "sun hot heat exhaustion",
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
    organ: "Feet",
    words: "bitten venom",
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
    organ: "Heart",
    words: "electricity current",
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
    organ: "Lungs",
    words: "water pool",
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
    organ: "Bones",
    words: "fracture broken arm leg",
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
    organ: "Blood",
    words: "dizzy passed out",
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
    organ: "Throat",
    words: "nose blood",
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
    organ: "Knees",
    words: "twisted ankle",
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
    organ: "Skin",
    words: "insect wasp",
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
    organ: "Feet",
    words: "cold numb",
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
    organ: "Feet",
    words: "shoe rubbing",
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
    /^America\/(New_York|Detroit|Chicago|Denver|Boise|Phoenix|Los_Angeles|Anchorage|Juneau|Toronto|Vancouver|Edmonton|Winnipeg|Regina|Halifax|St_Johns|Indiana|Kentucky)/.test(zone) ||
    zone === "Pacific/Honolulu"
  )
    return "911";
  return "112";
}
