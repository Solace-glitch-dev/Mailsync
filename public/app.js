import { initializeApp } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-app.js";
import { getDatabase, ref, onValue } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-database.js";

const firebaseConfig = {
  apiKey: "AIzaSyDd8fkwQeOOC1Gd0kopwPX23vluL4mhDGg",
  authDomain: "mailsync-bd07e.firebaseapp.com",
  databaseURL: "https://mailsync-bd07e-default-rtdb.asia-southeast1.firebasedatabase.app",
  projectId: "mailsync-bd07e",
  storageBucket: "mailsync-bd07e.firebasestorage.app",
  messagingSenderId: "154739555388",
  appId: "G-SZB2F2W3BF"
};

const app = initializeApp(firebaseConfig);
const db = getDatabase(app);

// Rotating images per tag stored in public/images/
const TAG_IMAGES = {
  event: ["images/event-1.png", "images/event-2.png"],
  competition: ["images/competition-1.png", "images/competition-2.png", "images/competition-3.png"],
  scholarship: ["images/scholarship-1.jpeg", "images/scholarship-2.jpeg", "images/scholarship-3.jpg"],
  tournament: [
    "images/tournament1.png",
    "images/tournament.jpeg",
    "images/e-gaming.jpeg",
    "images/e-gaming2.jpeg",
    "images/e-gaming3.jpeg",
    "images/e-gaming4.jpeg",
    "images/FirstPlace.jpeg"
  ],
  hackathon: ["images/hackathon.jpg", "images/hackathon2.jpg", "images/abstract_hackathon.jpg"],
  other: ["images/other-1.png", "images/other-2.png", "images/other-3.png" , "images/other-4.png"]
};

// DOM Elements
const eventsGrid = document.getElementById("events-grid");
const syncStatus = document.getElementById("sync-status");
const currentDateEl = document.getElementById("current-date");
const searchInput = document.getElementById("search-input");
const filterTag = document.getElementById("filter-tag");
const filterVenue = document.getElementById("filter-venue");
const sortOrder = document.getElementById("sort-order");
const activeTabLabel = document.getElementById("active-tab-label");
const navButtons = document.querySelectorAll(".nav-item");

// Modal Elements
const modal = document.getElementById("detail-modal");
const modalClose = document.getElementById("modal-close");
const calendarButton = document.getElementById("add-to-calendar");
const calendarStatus = document.getElementById("calendar-status");

let allEvents = [];
let mailEvents = null; // from "VerifiedData" (null until first load)
let societyEvents = []; // from "Society Events"
let activeTab = "home"; // "home" | "recent" | "old"
let selectedEvent = null;

function parseCalendarDate(value) {
  if (typeof value !== "string") return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (year < 1 || month < 1 || month > 12) return null;

  const leapYear = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const daysInMonth = [31, leapYear ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (day < 1 || day > daysInMonth[month - 1]) return null;

  return { year, month, day, compact: `${match[1]}${match[2]}${match[3]}` };
}

function parseCalendarTime(value) {
  if (typeof value !== "string") return null;
  const match = /^(\d{2}):(\d{2})$/.exec(value);
  if (!match) return null;
  const hour = Number(match[1]);
  const minute = Number(match[2]);
  if (hour > 23 || minute > 59) return null;
  return { hour, minute };
}

function isIanaTimeZone(value) {
  if (
    typeof value !== "string" ||
    !(value === "UTC" || /^[A-Za-z0-9._+-]+\/[A-Za-z0-9._+-]+(?:\/[A-Za-z0-9._+-]+)*$/.test(value))
  ) {
    return false;
  }
  try {
    new Intl.DateTimeFormat("en-US", { timeZone: value });
    return true;
  } catch {
    return false;
  }
}

function getWallClockParts(instant, timeZone) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23"
  }).formatToParts(new Date(instant));
  return Object.fromEntries(parts.filter((part) => part.type !== "literal").map((part) => [part.type, Number(part.value)]));
}

function utcMillisFromParts(year, month, day, hour, minute, second = 0) {
  const value = new Date(0);
  value.setUTCFullYear(year, month - 1, day);
  value.setUTCHours(hour, minute, second, 0);
  return value.getTime();
}

function wallTimeToUtc(date, time, timeZone) {
  const desired = {
    year: date.year,
    month: date.month,
    day: date.day,
    hour: time.hour,
    minute: time.minute,
    second: 0
  };
  const wallAsUtc = utcMillisFromParts(date.year, date.month, date.day, time.hour, time.minute);
  const offsets = new Set();

  // Collect offsets on both sides of any nearby DST transition.
  for (let hours = -48; hours <= 48; hours += 3) {
    const sample = wallAsUtc + hours * 60 * 60 * 1000;
    const local = getWallClockParts(sample, timeZone);
    const localAsUtc = utcMillisFromParts(local.year, local.month, local.day, local.hour, local.minute, local.second);
    offsets.add(localAsUtc - Math.floor(sample / 1000) * 1000);
  }

  const matches = [];
  for (const offset of offsets) {
    const candidate = wallAsUtc - offset;
    const actual = getWallClockParts(candidate, timeZone);
    if (Object.keys(desired).every((key) => actual[key] === desired[key])) matches.push(candidate);
  }

  if (matches.length === 0) return { error: "This local time does not exist in the selected timezone because of a daylight-saving transition." };
  if (matches.length > 1) return { error: "This local time occurs twice in the selected timezone because of a daylight-saving transition." };
  return { instant: matches[0] };
}

function getCalendarEligibility(eventObj) {
  const date = parseCalendarDate(eventObj?.EventDate);
  if (!date) return { error: "Calendar export is unavailable because this event has no valid actual event date." };

  const startTime = eventObj?.StartTime;
  if (startTime === "-1") return { date, mode: "all-day" };
  const time = parseCalendarTime(startTime);
  if (!time) return { error: "Calendar export is unavailable because the event start time is invalid." };

  const rawTimeZone = eventObj?.TimeZone;
  if (rawTimeZone == null) return { date, time, mode: "floating" };
  if (typeof rawTimeZone !== "string") {
    return { error: "Calendar export is unavailable because the timezone value is invalid." };
  }
  if (rawTimeZone === "-1" || !rawTimeZone.trim()) return { date, time, mode: "floating" };
  if (!isIanaTimeZone(rawTimeZone)) {
    return { error: "Calendar export is unavailable because the stated timezone is not a supported IANA timezone identifier." };
  }

  try {
    const converted = wallTimeToUtc(date, time, rawTimeZone);
    if (converted.error) return { error: converted.error };
    return { date, time, mode: "utc", instant: converted.instant };
  } catch {
    return { error: "Calendar export is unavailable because this timezone cannot be handled by this browser." };
  }
}

function escapeIcsText(value) {
  return String(value ?? "")
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "")
    .replace(/\\/g, "\\\\")
    .replace(/\r\n|\r|\n/g, "\\n")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,");
}

function foldIcsLine(line) {
  const encoder = new TextEncoder();
  const folded = [];
  let current = "";
  let bytes = 0;
  for (const character of line) {
    const characterBytes = encoder.encode(character).length;
    if (bytes + characterBytes > 75) {
      folded.push(current);
      current = " ";
      bytes = 1;
    }
    current += character;
    bytes += characterBytes;
  }
  folded.push(current);
  return folded.join("\r\n");
}

function formatUtcDateTime(instant) {
  return new Date(instant).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

function makeCalendarUid() {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return `${Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("")}@mailsync.local`;
}

function makeCalendarFilename(subject) {
  const safeName = String(subject || "event")
    .replace(/[<>:"/\\|?*\u0000-\u001F]/g, "")
    .trim()
    .replace(/[. ]+$/g, "")
    .replace(/\s+/g, "-")
    .slice(0, 80);
  return `${safeName || "event"}.ics`;
}

function buildCalendarFile(eventObj, eligibility) {
  const date = eligibility.date;
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Mailsync//Calendar Export//EN",
    "CALSCALE:GREGORIAN",
    "BEGIN:VEVENT",
    `UID:${makeCalendarUid()}`,
    `DTSTAMP:${formatUtcDateTime(Date.now())}`,
    `SUMMARY:${escapeIcsText(eventObj.Subject || "Untitled Event")}`,
    `LOCATION:${escapeIcsText(eventObj.Venue && eventObj.Venue !== "-1" ? eventObj.Venue : "")}`,
    `DESCRIPTION:${escapeIcsText(eventObj.Summary || "")}`
  ];

  if (eligibility.mode === "all-day") {
    lines.push(`DTSTART;VALUE=DATE:${date.compact}`);
  } else if (eligibility.mode === "floating") {
    const hour = String(eligibility.time.hour).padStart(2, "0");
    const minute = String(eligibility.time.minute).padStart(2, "0");
    lines.push(`DTSTART:${date.compact}T${hour}${minute}00`);
  } else {
    lines.push(`DTSTART:${formatUtcDateTime(eligibility.instant)}`);
  }

  lines.push("END:VEVENT", "END:VCALENDAR");
  return `${lines.map(foldIcsLine).join("\r\n")}\r\n`;
}

currentDateEl.textContent = new Date().toLocaleDateString("en-US", {
  month: "short",
  day: "2-digit",
  year: "numeric"
});

function getDaysSinceVerified(verifiedAtStr) {
  if (!verifiedAtStr || verifiedAtStr === "-1") return 9999;

  const datePart = String(verifiedAtStr).slice(0, 10);
  const parsed = new Date(`${datePart}T00:00:00`);
  if (isNaN(parsed.getTime())) return 9999;

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  return Math.floor((today.getTime() - parsed.getTime()) / (1000 * 60 * 60 * 24));
}

function matchesTab(event, tab) {
  const days = getDaysSinceVerified(event.VerifiedAt);
  if (tab === "recent") return days <= 2;
  if (tab === "home") return days <= 7;
  if (tab === "old") return days > 7;
  return true;
}

function populateVenueDropdown(events) {
  const venues = new Set();
  events.forEach((ev) => {
    if (ev.Venue && ev.Venue !== "-1") {
      venues.add(ev.Venue.trim());
    }
  });

  const currentSelection = filterVenue.value;
  filterVenue.innerHTML = `<option value="all">Location: All</option>`;
  Array.from(venues)
    .sort()
    .forEach((venue) => {
      const opt = document.createElement("option");
      opt.value = venue;
      opt.textContent = venue;
      filterVenue.appendChild(opt);
    });
  filterVenue.value = venues.has(currentSelection) ? currentSelection : "all";
}

function updateTabCounts(events) {
  document.getElementById("count-home").textContent = events.filter((e) => matchesTab(e, "home")).length;
  document.getElementById("count-recent").textContent = events.filter((e) => matchesTab(e, "recent")).length;
  document.getElementById("count-old").textContent = events.filter((e) => matchesTab(e, "old")).length;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderEvents() {
  const query = searchInput.value.trim().toLowerCase();
  const selectedTag = filterTag.value;
  const selectedVenue = filterVenue.value;
  const sort = sortOrder.value;

  let filtered = allEvents.filter((ev) => {
    if (!matchesTab(ev, activeTab)) return false;
    if (selectedTag !== "all" && (ev.Tag || "other").toLowerCase() !== selectedTag) return false;
    if (selectedVenue !== "all" && (ev.Venue || "").trim() !== selectedVenue) return false;

    if (query) {
      const haystack = `${ev.Subject} ${ev.Summary} ${ev.Venue} ${ev.Tag}`.toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  });

  filtered.sort((a, b) => {
    if (sort === "newest") {
      return String(b.VerifiedAt || "").localeCompare(String(a.VerifiedAt || "")) || Number(b.uid) - Number(a.uid);
    }
    if (sort === "oldest") {
      return String(a.VerifiedAt || "").localeCompare(String(b.VerifiedAt || "")) || Number(a.uid) - Number(b.uid);
    }
    if (sort === "event-date") {
      const dateA = a.Date && a.Date !== "-1" ? a.Date : "9999-99-99";
      const dateB = b.Date && b.Date !== "-1" ? b.Date : "9999-99-99";
      return String(dateA).localeCompare(String(dateB));
    }
    return 0;
  });

  if (filtered.length === 0) {
    eventsGrid.innerHTML = `
      <div class="empty-state">
        <h3>No events found in this view</h3>
        <p>Try switching tabs or clearing your search and filter selections.</p>
      </div>`;
    return;
  }

  const tagCounters = {};

  eventsGrid.innerHTML = filtered
    .map((ev) => {
      const rawTag = (ev.Tag || "other").toLowerCase();
      const validTags = ["event", "competition", "scholarship", "tournament", "hackathon", "other"];
      const tagClass = validTags.includes(rawTag) ? rawTag : "other";

      // Rotate through image pool per tag; allow explicit ev.Image URL in DB to override
      const count = tagCounters[tagClass] || 0;
      tagCounters[tagClass] = count + 1;

      const pool = TAG_IMAGES[tagClass];
      const autoImage = pool[count % pool.length];
      const imageSrc = ev.Image && ev.Image !== "-1" ? ev.Image : autoImage;

      // Falls back cleanly to gradient banner + uppercase tag label if local image file isn't added yet
      const mediaHtml = `
        <img
          src="${escapeHtml(imageSrc)}"
          alt="${escapeHtml(ev.Subject || "Event image")}"
          loading="lazy"
          onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';"
        />
        <span class="card-media-placeholder" style="display:none;">${escapeHtml(rawTag)}</span>
      `;

      return `
        <article class="event-card" data-uid="${escapeHtml(ev.uid)}">
          <div class="card-media banner-${tagClass}">
            ${mediaHtml}
          </div>

          <div class="card-body">
            <h3 class="card-subject" title="${escapeHtml(ev.Subject || "Untitled Event")}">
              ${escapeHtml(ev.Subject || "Untitled Event")}
            </h3>
            <div class="card-tag-row">
              <span class="tag-pill tag-${tagClass}">${escapeHtml(rawTag)}</span>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

// Open details modal when clicking the event subject / card
eventsGrid.addEventListener("click", (e) => {
  const card = e.target.closest(".event-card");
  if (!card) return;

  const eventObj = allEvents.find((item) => String(item.uid) === card.dataset.uid);
  if (!eventObj) return;

  document.getElementById("modal-tag").textContent = eventObj.Tag || "other";
  document.getElementById("modal-subject").textContent = eventObj.Subject || "Untitled Event";
  document.getElementById("modal-venue").textContent = eventObj.Venue && eventObj.Venue !== "-1" ? eventObj.Venue : "TBA / Online";
  document.getElementById("modal-date").textContent = eventObj.Date && eventObj.Date !== "-1" ? eventObj.Date : "Date TBA";
  document.getElementById("modal-verified").textContent = eventObj.VerifiedAt || "N/A";
  document.getElementById("modal-summary").textContent = eventObj.Summary || "No details available.";

  // Society events show their host instead of the "Verified" line
  document.getElementById("modal-verified-row").hidden = Boolean(eventObj.Host);
  document.getElementById("modal-host-row").hidden = !eventObj.Host;
  document.getElementById("modal-host").textContent = eventObj.Host || "";

  selectedEvent = eventObj;
  const calendarEligibility = getCalendarEligibility(selectedEvent);
  calendarButton.disabled = Boolean(calendarEligibility.error);
  calendarStatus.textContent = calendarEligibility.error || "";

  modal.classList.remove("hidden");
});

calendarButton.addEventListener("click", () => {
  if (!selectedEvent) return;

  const eligibility = getCalendarEligibility(selectedEvent);
  if (eligibility.error) {
    calendarButton.disabled = true;
    calendarStatus.textContent = eligibility.error;
    return;
  }

  try {
    const calendarText = buildCalendarFile(selectedEvent, eligibility);
    const blob = new Blob([calendarText], { type: "text/calendar;charset=utf-8" });
    const objectUrl = URL.createObjectURL(blob);
    const downloadLink = document.createElement("a");
    downloadLink.href = objectUrl;
    downloadLink.download = makeCalendarFilename(selectedEvent.Subject);
    downloadLink.hidden = true;
    document.body.appendChild(downloadLink);
    downloadLink.click();
    downloadLink.remove();
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    calendarStatus.textContent = "Calendar file downloaded.";
  } catch {
    calendarStatus.textContent = "Calendar export failed in this browser. Please try another browser.";
  }
});

modalClose.addEventListener("click", () => modal.classList.add("hidden"));
modal.addEventListener("click", (e) => {
  if (e.target === modal) modal.classList.add("hidden");
});

const tabLabels = {
  home: "Latest Week Uploads (≤ 7 Days)",
  recent: "Recent Uploads (≤ 2 Days)",
  old: "Older Events (> 7 Days)"
};

navButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    navButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeTab = btn.dataset.tab;
    activeTabLabel.textContent = tabLabels[activeTab];
    renderEvents();
  });
});

[searchInput, filterTag, filterVenue, sortOrder].forEach((el) => {
  el.addEventListener("input", renderEvents);
  el.addEventListener("change", renderEvents);
});

// Render placeholder skeleton cards immediately while Firebase fetches data
function showSkeletons(count = 6) {
  eventsGrid.innerHTML = Array.from({ length: count })
    .map(
      () => `
        <div class="event-card skeleton-card" aria-hidden="true">
          <div class="skeleton-media skeleton-shimmer"></div>
          <div class="skeleton-body">
            <div class="skeleton-title skeleton-shimmer"></div>
            <div class="skeleton-tag skeleton-shimmer"></div>
          </div>
        </div>
      `
    )
    .join("");
}

showSkeletons(6);

function showAllEvents() {
  if (mailEvents === null) return; // keep skeleton / error state until the main data arrives

  allEvents = [...mailEvents, ...societyEvents];
  syncStatus.textContent = `● Live (${allEvents.length} total events)`;
  populateVenueDropdown(allEvents);
  updateTabCounts(allEvents);
  renderEvents();
}

// Convert a "Society Events" record into the shape the cards, filters and modal already use
function toSocietyEvent(key, val) {
  // Local "YYYY-MM-DDTHH:MM:SS", used by the tabs and the newest/oldest sort
  const created = new Date(Number(val.CreatedAt) || 0);
  const addedAt = new Date(created.getTime() - created.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 19);

  return {
    uid: `society-${key}`,
    Subject: String(val.Name ?? ""),
    Date: String(val.Time ?? "").slice(0, 10),
    // Used by "Add to Calendar"; "-1" means an all-day event
    EventDate: String(val.Time ?? "").slice(0, 10),
    StartTime: "-1",
    Venue: String(val.Venue ?? ""),
    Summary: String(val.Description ?? ""),
    Host: String(val.HostedBy ?? ""),
    // Events saved without a tag fall back to "other"
    Tag: Object.hasOwn(TAG_IMAGES, val.Tag) ? val.Tag : "other",
    VerifiedAt: addedAt
  };
}

const verifiedRef = ref(db, "VerifiedData");
onValue(
  verifiedRef,
  (snapshot) => {
    const data = snapshot.val() || {};
    mailEvents = Object.entries(data).map(([uid, val]) => ({
      uid,
      ...val
    }));
    showAllEvents();
  },
  (error) => {
    console.error("Firebase read failed:", error);
    syncStatus.textContent = "● Connection Error (Check DB Rules)";
    eventsGrid.innerHTML = `
      <div class="empty-state">
        <h3>Unable to load events</h3>
        <p>Please check your internet connection or Firebase Database rules and refresh.</p>
      </div>`;
  }
);

onValue(
  ref(db, "Society Events"),
  (snapshot) => {
    societyEvents = Object.entries(snapshot.val() || {})
      .filter(([, val]) => val && typeof val === "object")
      .map(([key, val]) => toSocietyEvent(key, val));
    showAllEvents();
  },
  (error) => console.error("Society Events read failed:", error)
);
