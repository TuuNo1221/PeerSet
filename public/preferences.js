"use strict";

const PeerUI = (() => {
  const systemNight = matchMedia("(prefers-color-scheme: dark)");
  const supported = ["en", "zh-Hant", "zh-Hans"];
  function read(key) {
    try {
      return localStorage.getItem("peerset." + key);
    } catch {
      return null;
    }
  }
  function save(key, value) {
    try {
      localStorage.setItem("peerset." + key, value);
    } catch {
      /* Private storage can be unavailable. */
    }
  }
  function browserLanguage() {
    for (const tag of navigator.languages || [navigator.language]) {
      if (/^zh/i.test(tag))
        return /Hant|TW|HK|MO/i.test(tag) ? "zh-Hant" : "zh-Hans";
      if (/^en/i.test(tag)) return "en";
    }
    return "en";
  }
  let lang = supported.includes(read("language"))
    ? read("language")
    : browserLanguage();
  let theme = ["day", "night"].includes(read("theme"))
    ? read("theme")
    : "system";
  const bindings = new WeakMap();
  const patterns = Object.keys(messages)
    .filter((key) => key.includes("{0}"))
    .map((key) => {
      const parts = key
        .split(/\{\d+\}/)
        .map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      return [key, new RegExp("^" + parts.join("(.+?)") + "$")];
    });
  function text(value) {
    if (lang === "en" || !value) return value;
    const index = lang === "zh-Hant" ? 0 : 1;
    const key = String(value).trim().replace(/\s+/g, " ");
    if (Object.hasOwn(messages, key)) return messages[key][index];
    // Server-generated explanations retain the original industry and source terms.
    const sentences = key.split(
      /(?<=\.) (?=Market cap is |Same listing market\.|Listed in |Both profiles mention |Shared profile terms: )/,
    );
    if (sentences.length > 1) return sentences.map(text).join("");
    if (key.includes(" · ")) return key.split(" · ").map(text).join(" · ");
    for (const [template, pattern] of patterns) {
      const match = pattern.exec(key);
      if (match)
        return messages[template][index].replace(/\{(\d+)\}/g, (_, i) => {
          const arg = match[Number(i) + 1];
          return (
            messages[arg]?.[index] ??
            messages[arg.charAt(0).toUpperCase() + arg.slice(1)]?.[index] ??
            arg
          );
        });
    }
    return value;
  }
  function bind(owner, key, current, write) {
    let record = bindings.get(owner);
    if (!record) {
      record = {};
      bindings.set(owner, record);
    }
    const prev = record[key];
    const original = prev && current === prev.display ? prev.original : current;
    const match = original.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const display = match[1] + text(match[2]) + match[3];
    record[key] = { original, display };
    if (display !== current) write(display);
  }
  function translate(root = document.body) {
    if (!root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const n = walker.currentNode;
      if (
        n.nodeValue.trim() &&
        !n.parentElement.closest("script,style,[translate=no]")
      )
        bind(n, "text", n.nodeValue, (v) => (n.nodeValue = v));
    }
    for (const el of [
      root,
      ...root.querySelectorAll("[aria-label],[placeholder],[title]"),
    ]) {
      for (const key of ["aria-label", "placeholder", "title"]) {
        if (el.hasAttribute(key))
          bind(el, key, el.getAttribute(key), (v) => el.setAttribute(key, v));
      }
    }
  }
  function themePaint() {
    const dark =
      theme === "night" || (theme === "system" && systemNight.matches);
    document.documentElement.dataset.theme = dark ? "night" : "day";
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute("content", dark ? "#181818" : "#2A5CE6");
    document.dispatchEvent(new Event("peerset:theme"));
  }
  document.documentElement.lang = lang;
  themePaint();
  systemNight.addEventListener("change", () => {
    if (theme === "system") themePaint();
  });
  document.addEventListener("DOMContentLoaded", () => {
    const settings = document.querySelector(".desk-settings");
    document.addEventListener("pointerdown", event => {
      if (settings?.open && !settings.contains(event.target)) settings.open = false;
    });
    document.addEventListener("keydown", event => {
      if (event.key === "Escape" && settings?.open) {
        settings.open = false;
        settings.querySelector("summary").focus();
      }
    });
    const language = document.getElementById("language"),
      mode = document.getElementById("theme");
    const title = document.title;
    function apply() {
      document.documentElement.lang = lang;
      document.title = text(title);
      language.value = lang;
      mode.value = theme;
      translate();
    }
    language.onchange = () => {
      lang = language.value;
      save("language", lang);
      apply();
      document.dispatchEvent(new Event("peerset:language"));
    };
    mode.onchange = () => {
      theme = mode.value;
      save("theme", theme);
      themePaint();
    };
    apply();
  });
  return {
    text,
    translate,
    get locale() {
      return lang;
    },
  };
})();
