import { Link, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import { Notice } from "./components/ui";
import { ConditionPage } from "./pages/ConditionPage";
import { HomePage } from "./pages/HomePage";
import { ModelsPage } from "./pages/ModelsPage";
import { RecordsPage } from "./pages/RecordsPage";
import { ResultPage } from "./pages/ResultPage";
import { TOOLS } from "./tools";

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<HomePage />} />
        {TOOLS.map(({ path, params, Page }) => (
          <Route key={path} path={params ? `${path}/${params}` : path} element={<Page />} />
        ))}
        <Route path="check/:id" element={<ConditionPage />} />
        <Route path="result/:id" element={<ResultPage />} />
        <Route path="records" element={<RecordsPage />} />
        <Route path="models" element={<ModelsPage />} />
        <Route
          path="*"
          element={
            <Notice title="There is no page here">
              <Link to="/">Back to the start</Link>
            </Notice>
          }
        />
      </Route>
    </Routes>
  );
}
