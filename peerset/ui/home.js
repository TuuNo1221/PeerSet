"use strict";
// Preserve shared report and watchlist bookmarks created before the home page.
const homeQuery = new URLSearchParams(location.search);
if (homeQuery.has("sector")) {
  location.replace(document.documentElement.dataset.sectorRoute + location.search + location.hash);
} else if (homeQuery.has("ticker") || homeQuery.has("id")) {
  location.replace(document.querySelector(".home-single form").action + location.search + location.hash);
} else {
  const example = document.getElementById("example-open");
  const base = example.getAttribute("href");
  function updateExample() {
    const flash = document.querySelector('input[name="example-theme"]:checked').value === "flash";
    example.href = flash ? base + "&theme=flash" : base;
    document.getElementById("example-verdict").textContent = PeerUI.text(flash ?
      "Sandisk is the more focused flash-storage pick." : "Micron is the closer fit for AI working memory.");
    document.getElementById("example-evidence").textContent = PeerUI.text(flash ?
      "Both sell flash storage. Sandisk concentrates on it, while Micron also sells working memory." :
      "Micron sells the fast working memory AI processors use. Sandisk focuses on storing data.");
  }
  document.querySelector(".example-switch").addEventListener("change", updateExample);
  document.addEventListener("peerset:language", updateExample);
  window.addEventListener("pageshow", updateExample);
  const input = document.getElementById("home-symbols");
  input.addEventListener("input", () => input.setCustomValidity(""));
  document.getElementById("home-shortlist").addEventListener("submit", event => {
    const symbols = input.value.trim().toUpperCase().split(/[\s,，]+/).filter(Boolean);
    if (symbols.length < 2 || symbols.length > 3 || new Set(symbols).size !== symbols.length) {
      event.preventDefault();
      input.setCustomValidity(PeerUI.text("Choose two or three different companies."));
      input.reportValidity();
    }
  });
}
