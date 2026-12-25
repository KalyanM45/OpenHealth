import { lazy, type ComponentType } from "react";

export interface Tool {
  path: string;
  name: string;
  /** Shown on the homepage body while the tool is pointed at. Without one, the whole body. */
  organ?: string;
  Page: ComponentType;
  /** Extra route after the path, such as ":id?". */
  params?: string;
}

/**
 * Everything OpenHealth can do. Routes, navigation, homepage and search are built from this list, so a new tool is one
 * entry here and one service in backend/app/tools.
 */
export const TOOLS: Tool[] = [
  { path: "/detect", name: "Disease detection", Page: lazy(() => import("./pages/DetectPage").then((m) => ({ default: m.DetectPage }))) },
  { path: "/medicines", name: "Medicines", organ: "Liver", Page: lazy(() => import("./pages/MedicinesPage").then((m) => ({ default: m.MedicinesPage }))) },
  { path: "/ask", name: "Ask", organ: "Brain", Page: lazy(() => import("./pages/AskPage").then((m) => ({ default: m.AskPage }))) },
  { path: "/food", name: "Food", organ: "Bowel", Page: lazy(() => import("./pages/FoodPage").then((m) => ({ default: m.FoodPage }))), params: ":id?" },
  { path: "/first-aid", name: "First aid", organ: "Heart", Page: lazy(() => import("./pages/FirstAidPage").then((m) => ({ default: m.FirstAidPage }))), params: ":id?" },
];
