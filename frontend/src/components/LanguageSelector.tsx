/**
 * LanguageSelector — source and target language dropdowns.
 */

import { useEffect, useState } from "react";
import type { LanguageInfo } from "../types";
import "./LanguageSelector.css";

interface Props {
  sourceLanguage: string;
  targetLanguage: string;
  onSourceChange: (code: string) => void;
  onTargetChange: (code: string) => void;
  disabled?: boolean;
}

export function LanguageSelector({
  sourceLanguage,
  targetLanguage,
  onSourceChange,
  onTargetChange,
  disabled = false,
}: Props) {
  const [sourceLanguages, setSourceLanguages] = useState<LanguageInfo[]>([]);
  const [targetLanguages, setTargetLanguages] = useState<LanguageInfo[]>([]);

  useEffect(() => {
    fetch("/languages")
      .then((r) => r.json())
      .then((data) => {
        setSourceLanguages(data.source_languages);
        setTargetLanguages(data.target_languages);
      })
      .catch(console.error);
  }, []);

  return (
    <div className="language-selector">
      <div className="language-field">
        <label htmlFor="source-lang">Source Language</label>
        <select
          id="source-lang"
          value={sourceLanguage}
          onChange={(e) => onSourceChange(e.target.value)}
          disabled={disabled}
        >
          {sourceLanguages.map((l) => (
            <option key={l.code} value={l.code}>
              {l.name}
            </option>
          ))}
        </select>
      </div>

      <div className="language-arrow">→</div>

      <div className="language-field">
        <label htmlFor="target-lang">Target Language</label>
        <select
          id="target-lang"
          value={targetLanguage}
          onChange={(e) => onTargetChange(e.target.value)}
          disabled={disabled}
        >
          {targetLanguages.map((l) => (
            <option key={l.code} value={l.code}>
              {l.name}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
