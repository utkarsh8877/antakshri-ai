import React, { useState } from "react";
import { flushSync } from "react-dom";
import { isDark, switchTheme } from "../lib/theme.js";
import { MoonIcon, SunIcon } from "./Icons.jsx";

export default function ThemeButton() {
  const [dark, setDark] = useState(isDark);

  function toggle() {
    switchTheme(!dark, () => flushSync(() => setDark(!dark)));
  }

  return (
    <button type="button" className="link-btn" onClick={toggle} aria-label="Dark mode" aria-pressed={dark} title={dark ? "Light mode" : "Dark mode"}>
      {dark ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}
