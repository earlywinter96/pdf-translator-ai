"use client";

import { useEffect, useRef, useState } from "react";
import { Check, Monitor, Moon, Sun } from "lucide-react";

const choices = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System default", icon: Monitor },
] as const;

function applyTheme(choice: string) {
  const dark = choice === "dark" || (choice === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  document.documentElement.dataset.preference = choice;
}

export default function ThemeSwitcher() {
  const [selected, setSelected] = useState<string | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const system = window.matchMedia("(prefers-color-scheme: dark)");
    function syncSystem() {
      if (document.documentElement.dataset.preference === "system") applyTheme("system");
    }
    function syncTabs(event: StorageEvent) {
      if (event.key !== "lipi-theme" && event.key !== null) return;
      applyTheme(choices.find(item => item.value === event.newValue)?.value ?? "system");
      setSelected(null);
    }
    system.addEventListener("change", syncSystem);
    window.addEventListener("storage", syncTabs);
    return () => {
      system.removeEventListener("change", syncSystem);
      window.removeEventListener("storage", syncTabs);
    };
  }, []);

  useEffect(() => {
    if (!selected) return;
    function closeOutside(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setSelected(null);
    }
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [selected]);

  return (
    <div ref={root} className="relative ml-auto md:ml-4"
      onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setSelected(null); }}
      onKeyDown={event => {
        if (event.key === "Escape") {
          setSelected(null);
          trigger.current?.focus();
        }
      }}
    >
      <button ref={trigger} type="button" title="Change theme" aria-label="Change theme"
        aria-expanded={!!selected} aria-controls={selected ? "theme-choices" : undefined}
        className="grid h-10 w-10 place-items-center rounded-lg border border-white/15 text-slate-200 hover:bg-cyan-400/10"
        onClick={() => setSelected(selected ? null : document.documentElement.dataset.preference || "system")}>
        <Sun className="theme-sun" size={19} aria-hidden="true" />
        <Moon className="theme-moon" size={19} aria-hidden="true" />
      </button>
      {selected && (
        <div id="theme-choices" role="group" aria-label="Appearance"
          className="absolute right-0 top-12 w-48 rounded-xl border border-white/10 bg-slate-900 p-1.5 shadow-xl">
          {choices.map(({ value, label, icon: Icon }) => (
            <button type="button" key={value} aria-pressed={selected === value}
              className="flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm hover:bg-white/5 aria-pressed:bg-cyan-400/10 aria-pressed:text-cyan-300"
              onClick={() => {
                applyTheme(value);
                try { localStorage.setItem("lipi-theme", value); } catch { /* Keep the choice for this page. */ }
                setSelected(null);
                trigger.current?.focus();
              }}>
              <Icon size={17} aria-hidden="true" />{label}
              {selected === value && <Check size={16} className="ml-auto" aria-hidden="true" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
