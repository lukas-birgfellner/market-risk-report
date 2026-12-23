/*
 * German / English switch for the static pages.
 * Load it synchronously in <head>, so that the language is known before the first paint.
 *
 *   <h1 data-en="Hello">Hallo</h1>       German is in the page, English replaces it
 *   <img alt="Bild" data-alt-en="Image">  same for alt texts, titles and labels
 *   t("Hallo", "Hello")                   for text that scripts create
 *
 * Order: ?lang=de|en in the address, then the stored choice, then the browser language.
 */
(function () {
  "use strict";
  const params = new URLSearchParams(location.search);
  let stored = null;
  try { stored = localStorage.getItem("sfLang"); } catch (e) { /* storage blocked */ }
  let lang = params.get("lang") || stored || ((navigator.language || "").toLowerCase().startsWith("de") ? "de" : "en");
  if (lang !== "de" && lang !== "en") lang = "en";
  try { localStorage.setItem("sfLang", lang); } catch (e) { /* not essential */ }

  const root = document.documentElement;
  root.lang = lang;
  root.classList.add("l-" + lang);
  const locale = lang === "en" ? "en-GB" : "de-DE";

  const I18N = {
    lang, locale,
    t: (de, en) => (lang === "en" ? en : de),
    set(next) {
      try { localStorage.setItem("sfLang", next); } catch (e) { /* not essential */ }
      const url = new URL(location.href);
      url.searchParams.set("lang", next);
      location.href = url.toString();
    },
  };
  window.I18N = I18N;
  window.t = I18N.t;

  function apply() {
    if (lang === "en") {
      document.querySelectorAll("[data-en]").forEach((el) => { el.innerHTML = el.dataset.en; });
      document.querySelectorAll("[data-alt-en]").forEach((el) => { el.alt = el.dataset.altEn; });
      document.querySelectorAll("[data-label-en]").forEach((el) => { el.setAttribute("aria-label", el.dataset.labelEn); });
      const title = document.querySelector('meta[name="title-en"]');
      if (title) document.title = title.content;
    }
    const bar = document.querySelector(".topbar-in");
    if (bar && !bar.querySelector(".langsw")) {
      const box = document.createElement("div");
      box.className = "langsw no-print";
      box.setAttribute("role", "group");
      box.setAttribute("aria-label", lang === "en" ? "Language" : "Sprache");
      for (const code of ["de", "en"]) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = code.toUpperCase();
        button.setAttribute("aria-pressed", String(code === lang));
        button.addEventListener("click", () => { if (code !== lang) I18N.set(code); });
        box.appendChild(button);
      }
      bar.appendChild(box);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", apply);
  else apply();
})();
