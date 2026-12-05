"use strict";
// Preserve shared report and watchlist bookmarks created before the home page.
const homeQuery = new URLSearchParams(location.search);
if (homeQuery.has("sector")) {
  location.replace((window.PeerWeb ? "sector.html" : "/sector") + location.search + location.hash);
} else if (homeQuery.has("ticker") || homeQuery.has("id")) {
  location.replace((window.PeerWeb ? "desk.html" : "/compare") + location.search + location.hash);
}
