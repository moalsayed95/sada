/**
 * App — root component with routing.
 */

import { Routes, Route } from "react-router-dom";
import { LandingPage } from "./pages/LandingPage";
import { TranslationPage } from "./pages/TranslationPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/translate" element={<TranslationPage />} />
    </Routes>
  );
}
