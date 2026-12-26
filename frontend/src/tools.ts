import { lazy, type ComponentType } from "react";

export interface Tool {
  path: string;
  name: string;
  /** What a person brings to it, in a few words. */
  takes: string;
  /** Where the body on the homepage moves while this tool is pointed at. */
  organ: string;
  Page: ComponentType;
  /** Extra route after the path, such as ":id?". */
  params?: string;
}

/**
 * Everything OpenHealth can do. Routes, navigation and the homepage are built from this list, so a new tool is one
 * entry here and one service in backend/app/tools.
 */
export const TOOLS: Tool[] = [
  { path: "/detect", name: "Disease detection", takes: "Scan or lab values", organ: "Lungs", Page: lazy(() => import("./pages/DetectPage").then((m) => ({ default: m.DetectPage }))) },
  { path: "/medicines", name: "Medicines", takes: "Name or photo of the pack", organ: "Liver", Page: lazy(() => import("./pages/MedicinesPage").then((m) => ({ default: m.MedicinesPage }))) },
  { path: "/ask", name: "Ask", takes: "Any health question", organ: "Brain", Page: lazy(() => import("./pages/AskPage").then((m) => ({ default: m.AskPage }))) },
  { path: "/food", name: "Food", takes: "What you are eating for", organ: "Stomach", Page: lazy(() => import("./pages/FoodPage").then((m) => ({ default: m.FoodPage }))), params: ":id?" },
  { path: "/first-aid", name: "First aid", takes: "What has happened", organ: "Heart", Page: lazy(() => import("./pages/FirstAidPage").then((m) => ({ default: m.FirstAidPage }))), params: ":id?" },
];
