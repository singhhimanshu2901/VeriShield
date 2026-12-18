const API_URL = "https://verishield.onrender.com/api/analyze";

function detectPlatform(url) {
  try {
    const hostname = new URL(url).hostname.replace(/^www\./, "").toLowerCase();
    if (hostname.includes("instagram.com")) return "instagram";
    if (hostname.includes("facebook.com")) return "facebook";
    if (hostname.includes("x.com") || hostname.includes("twitter.com")) return "x";
    if (hostname.includes("linkedin.com")) return "linkedin";
    if (hostname.includes("github.com")) return "github";
    const parts = hostname.split(".");
    if (parts.length >= 2) return parts[parts.length - 2];
    return hostname || "website";
  } catch {
    return "website";
  }
}

// Yeh function directly open tab ke real DOM se data uthayega
function extractVisibleProfileData() {
  const title = document.title || "";
  const metaDesc =
    document.querySelector('meta[name="description"]')?.content ||
    document.querySelector('meta[property="og:description"]')?.content ||
    "";

  const bodyText = (document.body?.innerText || "").slice(0, 4000);

  // Best-effort follower / following extraction from visible text
  const parseCount = (regex) => {
    const m = bodyText.match(regex);
    if (!m) return null;
    let raw = m[1].replace(/,/g, "").trim().toUpperCase();
    let mult = 1;
    if (raw.endsWith("K")) { mult = 1000; raw = raw.slice(0, -1); }
    else if (raw.endsWith("M")) { mult = 1000000; raw = raw.slice(0, -1); }
    const num = parseFloat(raw);
    return Number.isNaN(num) ? null : Math.round(num * mult);
  };

  const followers =
    parseCount(/([\d.,]+[KMBkmb]?)\s+followers?/i) ||
    parseCount(/followers?\s*([\d.,]+[KMBkmb]?)/i);

  const following =
    parseCount(/([\d.,]+[KMBkmb]?)\s+following/i) ||
    parseCount(/following\s*([\d.,]+[KMBkmb]?)/i);

  return {
    title,
    bio: metaDesc || bodyText.slice(0, 500),
    followers,
    following,
  };
}

document.addEventListener("DOMContentLoaded", async () => {
  const siteInfo = document.getElementById("site-info");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab && tab.url) siteInfo.textContent = tab.url;
});

document.getElementById("scanBtn").addEventListener("click", async () => {
  const btn = document.getElementById("scanBtn");
  const loader = document.getElementById("loader");
  const resultBox = document.getElementById("result");
  const errorBox = document.getElementById("errorBox");

  resultBox.classList.add("hidden");
  errorBox.classList.add("hidden");
  loader.classList.remove("hidden");
  btn.disabled = true;

  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.url || !tab.url.startsWith("http")) {
      throw new Error("Please open a public profile page first.");
    }

    const platform = detectPlatform(tab.url);

    // Live DOM extraction directly inside the open tab
    const injection = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: extractVisibleProfileData,
    });
    const domData = injection?.[0]?.result || null;

    const resp = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        platform,
        search_type: "profile_link",
        value: tab.url,
        dom_data: domData,
      }),
    });

    if (!resp.ok) {
      const errData = await resp.json().catch(() => ({}));
      throw new Error(errData.detail || `Server error (${resp.status})`);
    }

    const data = await resp.json();

    const scorePct = (Number(data.tier1_score || 0) * 100).toFixed(1);
    document.getElementById("scoreVal").textContent = `${scorePct}%`;
    document.getElementById("platformVal").textContent = data.platform || platform;
    document.getElementById("actionVal").textContent = (data.recommended_action || "--").replace(/_/g, " ");

    const badge = document.getElementById("threatBadge");
    const threat = (data.threat_type || "unknown").toLowerCase();
    badge.textContent = threat.replace(/_/g, " ");
    if (threat === "clean") {
      badge.className = "threat-badge clean";
    } else if (threat === "moderate_risk") {
      badge.className = "threat-badge moderate";
    } else {
      badge.className = "threat-badge risk";
    }

    const evidenceList = document.getElementById("evidenceList");
    evidenceList.innerHTML = "";
    const points =
      data.evidence_points && data.evidence_points.length
        ? data.evidence_points
        : ["No suspicious indicators detected."];
    points.forEach((pt) => {
      const li = document.createElement("li");
      li.textContent = pt;
      evidenceList.appendChild(li);
    });

    resultBox.classList.remove("hidden");
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.classList.remove("hidden");
  } finally {
    loader.classList.add("hidden");
    btn.disabled = false;
  }
});