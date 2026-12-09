document.documentElement.classList.add("enhanced");
const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");
const themeToggle = document.getElementById("theme-toggle");
let themePreference;
try {
  themePreference = localStorage.getItem("taraz-theme");
} catch {
  // The switch still works for the current page when storage is disabled.
}

function applyTheme() {
  const dark = themePreference ? themePreference === "dark" : systemTheme.matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  themeToggle.setAttribute("aria-pressed", String(dark));
}

themeToggle.addEventListener("click", () => {
  themePreference = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try {
    localStorage.setItem("taraz-theme", themePreference);
  } catch {
    // Keep the current selection in memory.
  }
  applyTheme();
});
systemTheme.addEventListener("change", applyTheme);
applyTheme();


for (const input of document.querySelectorAll('input[type="file"]')) {
  const names = document.getElementById(input.id + "-names");
  const showNames = () => {
    names.textContent = Array.from(input.files, file => file.name).join("\n") || "فایلی انتخاب نشده است";
  };
  input.addEventListener("change", showNames);
  showNames();
}
for (const form of document.querySelectorAll("form[data-review]")) {
  const button = form.querySelector("button");
  const original = button.cloneNode(true);
  form.addEventListener("submit", () => {
    const action = new URL(form.action);
    action.searchParams.set("progress", "1");
    form.action = action.href;
    button.disabled = true;
    button.textContent = "در حال بررسی…";
  });
  window.addEventListener("pageshow", () => {
    if (button.disabled) {
      button.disabled = false;
      button.replaceChildren(...original.cloneNode(true).childNodes);
    }
  });
}
for (const time of document.querySelectorAll("time[datetime]")) {
  time.textContent = new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeStyle: "short" })
    .format(new Date(time.dateTime));
}
document.getElementById("print")?.addEventListener("click", () => window.print());
if (document.querySelector("[data-pending]")) {
  window.setTimeout(() => window.location.reload(), 1500);
}

const progressPanel = document.querySelector("[data-review-progress]");
if (progressPanel) {
  const bar = progressPanel.querySelector("progress");
  const percent = progressPanel.querySelector("[data-percent]");
  const steps = progressPanel.querySelectorAll("li");
  const status = progressPanel.querySelector('[role="status"]');
  const reportUrl = new URL(window.location.href);
  reportUrl.searchParams.delete("progress");
  const duration = 2000;
  const start = performance.now();
  const format = new Intl.NumberFormat("fa-IR", { style: "percent" });
  let reportReady = false;
  const timer = window.setInterval(() => {
    const elapsed = performance.now() - start;
    if (elapsed >= duration && reportReady) {
      window.clearInterval(timer);
      window.location.replace(reportUrl.href);
      return;
    }
    const estimate = Math.min(95, Math.max(5, Math.floor(100 * elapsed / duration)));
    bar.value = estimate;
    percent.textContent = format.format(estimate / 100);
    const current = Math.floor(estimate / 25);
    steps.forEach((step, index) => {
      if (index === current) step.setAttribute("aria-current", "step");
      else step.removeAttribute("aria-current");
    });
  }, 50);

  async function checkReport() {
    try {
      const result = await fetch(reportUrl.href, { method: "HEAD", cache: "no-store" });
      if (result.status === 200 || result.status === 404) {
        reportReady = true;
        return;
      }
      status.textContent = result.status === 202 ? "گزارش پس از آماده‌شدن باز می‌شود." : "در حال تلاش دوباره برای دریافت وضعیت…";
    } catch {
      status.textContent = "ارتباط برقرار نشد؛ وضعیت دوباره بررسی می‌شود.";
    }
    window.setTimeout(checkReport, 500);
  }
  checkReport();
}

const archiveQuery = document.getElementById("archive-query");
if (archiveQuery) {
  const count = document.querySelector("[data-archive-count]");
  const empty = document.querySelector("[data-archive-empty]");
  const numbers = new Intl.NumberFormat("fa-IR");
  const normalize = text => text.toLowerCase().replace(/ي/g, "ی").replace(/ك/g, "ک").replace(/[\s\u200c]+/g, " ").trim();
  const results = document.getElementById("archive-results");
  const records = Array.from(results.querySelectorAll(".record"), link => ({
    link,
    name: normalize(link.querySelector("bdi").textContent),
  }));

  const filterReports = () => {
    const query = normalize(archiveQuery.value);
    let visible = 0;
    for (const { link, name } of records) {
      link.hidden = !name.includes(query);
      if (!link.hidden) visible++;
    }
    count.textContent = numbers.format(visible) + " بررسی";
    empty.hidden = visible > 0;
  };
  archiveQuery.addEventListener("input", () => {
    filterReports();
    results.scrollTop = 0;
  });
  filterReports();
}
