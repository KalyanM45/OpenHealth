/** Which parts of the body each condition or topic looks at, and from where. */
export type Sex = "male" | "female";

export interface OrganView {
  /** Meshes shown solid. Everything else turns to glass. */
  show: string[];
  /** Radians around the body: 0 is the front, positive goes to the person's left. */
  turn?: number;
  /** Radians above the horizon. */
  lift?: number;
  /** Closer than 1 fills more of the screen. */
  room?: number;
  sex?: Sex;
  /** For parts without a mesh of their own: height from the crown (0) to the soles (1), and how much to frame, in metres. */
  spot?: [height: number, metres: number];
  /** Metres to the person's left of the middle, for a spot. */
  aside?: number;
}

export const VIEWS: Record<string, OrganView> = {
  Scalp: { show: ["skin"], turn: 0.5, lift: 0.45, spot: [0.06, 0.3] },
  Brain: { show: ["brain"], turn: 0.75, lift: 0.22 },
  "Nervous system": { show: ["brain", "cord"], turn: 2.5, lift: 0.1 },
  Eyes: { show: ["eyes", "iris", "pupil"], turn: 0.3, lift: 0.05, room: 1.2 },
  Ears: { show: ["skin"], turn: 1.35, spot: [0.075, 0.26] },
  Teeth: { show: ["teeth"], turn: 0.4, lift: 0.08, room: 1.6 },
  Throat: { show: ["mouth", "tonsils", "larynx"], turn: 0.9 },
  Thyroid: { show: ["larynx"], turn: 0.4, room: 1.7 },
  Lungs: { show: ["lungs", "airway"], turn: 0.3, lift: 0.05 },
  Heart: { show: ["heart", "heart-arteries", "heart-veins"], turn: 0.25, lift: 0.08, room: 1.3, spot: [0.255, 0.2] },
  Breast: { show: ["breast"], turn: 0.55, sex: "female", room: 1.3 },
  Liver: { show: ["liver", "gallbladder"], turn: -0.3, lift: 0.1 },
  Pancreas: { show: ["pancreas"], turn: 0.15, lift: 0.12, room: 1.7 },
  Kidneys: { show: ["kidneys"], turn: Math.PI - 0.35, lift: 0.08, room: 1.1 },
  Spine: { show: ["spine", "cord"], turn: 2.45, lift: 0.05 },
  Bowel: { show: ["colon", "small-bowel"], turn: 0.25, lift: 0.08 },
  Stomach: { show: ["small-bowel", "pancreas"], turn: 0.25, lift: 0.08 },
  Appendix: { show: ["colon"], turn: -0.4, lift: 0.05 },
  Ovaries: { show: ["ovaries", "uterus"], turn: 0.2, lift: 0.3, sex: "female", room: 1.4 },
  Womb: { show: ["uterus"], turn: 0.7, lift: 0.25, sex: "female", room: 1.5 },
  Cervix: { show: ["uterus"], turn: 1.2, lift: 0.1, sex: "female", room: 1.4 },
  Prostate: { show: ["prostate", "bladder"], turn: 0.7, lift: 0.2, room: 1.6 },
  Bladder: { show: ["bladder", "kidneys"], turn: 0.3, lift: 0.1 },
  Blood: { show: ["arteries", "veins", "heart", "heart-arteries", "heart-veins"], turn: 0.3, spot: [0.27, 0.62] },
  Skin: { show: ["skin"], turn: 0.75, lift: 0.12, spot: [0.23, 0.46], aside: 0.17 },
  Knees: { show: ["legs"], turn: 0.5, spot: [0.72, 0.5] },
  Bones: { show: ["legs", "pelvis", "spine"], turn: 0.45, spot: [0.6, 1.0] },
  Feet: { show: ["skin"], turn: 0.7, lift: 0.3, spot: [0.955, 0.62] },
  Nails: { show: ["skin"], turn: 0.3, lift: 0.7, spot: [0.965, 0.6] },
};

/** Real tissue colours. */
export const TISSUE: Record<string, { color: string; wet: number; vein: number; fat?: number }> = {
  skin: { color: "#c99a80", wet: 0.1, vein: 0.03 },
  breast: { color: "#dcae8e", wet: 0.3, vein: 0.1 },
  brain: { color: "#d6a596", wet: 0.55, vein: 0.12 },
  eyes: { color: "#ece5dc", wet: 1, vein: 0.03 },
  iris: { color: "#54402c", wet: 0.9, vein: 0.35 },
  pupil: { color: "#0a0808", wet: 1, vein: 0 },
  cord: { color: "#e3cfae", wet: 0.3, vein: 0.05 },
  teeth: { color: "#efe8d8", wet: 0.8, vein: 0.02 },
  mouth: { color: "#bd6f68", wet: 0.7, vein: 0.12 },
  tonsils: { color: "#b5564f", wet: 0.7, vein: 0.12 },
  larynx: { color: "#d9bda2", wet: 0.45, vein: 0.08 },
  airway: { color: "#d8b9a4", wet: 0.4, vein: 0.06 },
  lungs: { color: "#c98580", wet: 0.4, vein: 0.2 },
  heart: { color: "#7a2c26", wet: 0.7, vein: 0.2, fat: 0.75 },
  arteries: { color: "#a02823", wet: 0.55, vein: 0.08 },
  veins: { color: "#4a5f86", wet: 0.5, vein: 0.08 },
  "heart-arteries": { color: "#97403a", wet: 0.5, vein: 0.12, fat: 0.25 },
  "heart-veins": { color: "#56647f", wet: 0.5, vein: 0.1, fat: 0.2 },
  liver: { color: "#64251d", wet: 0.85, vein: 0.1 },
  gallbladder: { color: "#687a3c", wet: 0.8, vein: 0.12 },
  pancreas: { color: "#d2a26d", wet: 0.5, vein: 0.18 },
  spleen: { color: "#5f1f2a", wet: 0.75, vein: 0.12 },
  kidneys: { color: "#702c23", wet: 0.7, vein: 0.14, fat: 0.2 },
  bladder: { color: "#d3a283", wet: 0.6, vein: 0.1 },
  "small-bowel": { color: "#cf8f7c", wet: 0.7, vein: 0.14 },
  colon: { color: "#bd7f69", wet: 0.65, vein: 0.14, fat: 0.35 },
  prostate: { color: "#c08a70", wet: 0.5, vein: 0.12 },
  ovaries: { color: "#dcb39c", wet: 0.6, vein: 0.12 },
  uterus: { color: "#bb6a60", wet: 0.65, vein: 0.12 },
  spine: { color: "#e2d6ba", wet: 0.15, vein: 0.1 },
  pelvis: { color: "#e2d6ba", wet: 0.15, vein: 0.1 },
  legs: { color: "#e2d6ba", wet: 0.15, vein: 0.1 },
};

/** Which organ a click on each mesh means. */
export const ORGAN_OF: Record<string, string> = {
  brain: "Brain",
  cord: "Spine",
  eyes: "Eyes",
  iris: "Eyes",
  pupil: "Eyes",
  teeth: "Teeth",
  mouth: "Throat",
  tonsils: "Throat",
  larynx: "Thyroid",
  airway: "Lungs",
  lungs: "Lungs",
  heart: "Heart",
  "heart-arteries": "Heart",
  "heart-veins": "Heart",
  arteries: "Blood",
  veins: "Blood",
  breast: "Breast",
  liver: "Liver",
  gallbladder: "Liver",
  pancreas: "Pancreas",
  kidneys: "Kidneys",
  "small-bowel": "Bowel",
  colon: "Bowel",
  prostate: "Prostate",
  ovaries: "Ovaries",
  uterus: "Womb",
  spine: "Spine",
  pelvis: "Bones",
  legs: "Knees",
};
