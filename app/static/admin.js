// homeapps-hub configuration page.
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // The chosen Nutrislice school. Search results only change it when a school is clicked.
  const nsSelected = $("#ns-selected");
  const school = {
    district: nsSelected.dataset.district || "",
    slug: nsSelected.dataset.slug || "",
    name: nsSelected.dataset.name || "",
  };
  let allSchools = [];
  let searchDistrict = "";

  function setStatus(el, text, kind) {
    el.textContent = text || "";
    el.className = "status" + (kind ? " " + kind : "");
  }

  async function getJSON(url) {
    const resp = await fetch(url, { headers: { Accept: "application/json" } });
    const data = await resp.json().catch(() => ({ ok: false, error: "Unexpected response from the server." }));
    if (!resp.ok || !data.ok) throw new Error(data.error || "Request failed.");
    return data;
  }

  // ----- School menus on/off -----
  const menusBody = $("#menus-body");
  function syncMenusEnabled() {
    menusBody.classList.toggle("off", !$("#m_enabled").checked);
  }
  $("#m_enabled").addEventListener("change", syncMenusEnabled);
  syncMenusEnabled();

  // ----- Step 1: find the district's schools -----
  const nsStatus = $("#ns-status");
  const findBtn = $("#ns-find");

  async function findSchools() {
    const q = $("#ns-district").value.trim();
    findBtn.disabled = true;
    setStatus(nsStatus, "Looking up schools…");
    try {
      const data = await getJSON("/api/nutrislice/schools?q=" + encodeURIComponent(q));
      allSchools = data.schools;
      searchDistrict = data.district;
      $("#ns-district").value = data.district;
      $("#ns-search").hidden = false;
      setStatus(nsStatus, `Found ${data.schools.length} schools in “${data.district}”. Type part of your school's name, then pick it.`, "ok");
      const hint = data.school_hint && allSchools.find((s) => s.slug === data.school_hint);
      if (hint) {
        $("#ns-filter").value = hint.name;
      }
      renderResults();
      $("#ns-filter").focus();
    } catch (err) {
      allSchools = [];
      searchDistrict = "";
      $("#ns-search").hidden = true;
      setStatus(nsStatus, err.message, "error");
    } finally {
      findBtn.disabled = false;
    }
  }
  findBtn.addEventListener("click", findSchools);
  $("#ns-district").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); findSchools(); }
  });

  function renderResults() {
    const list = $("#ns-results");
    const words = $("#ns-filter").value.toLowerCase().split(/\s+/).filter(Boolean);
    const matches = allSchools.filter((s) => words.every((w) => s.name.toLowerCase().includes(w)));
    list.replaceChildren();
    matches.slice(0, 50).forEach((s) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = s.name;
      btn.addEventListener("click", () => chooseSchool(searchDistrict, s));
      li.appendChild(btn);
      list.appendChild(li);
    });
    const more = document.createElement("li");
    more.className = "more";
    if (!matches.length) {
      more.textContent = "No schools match. Try fewer letters.";
      list.appendChild(more);
    } else if (matches.length > 50) {
      more.textContent = `${matches.length - 50} more… keep typing to narrow the list.`;
      list.appendChild(more);
    }
  }
  $("#ns-filter").addEventListener("input", renderResults);

  // ----- Step 2: load the chosen school's menus -----
  function fillMenuSelect(select, types, keyword, current) {
    select.replaceChildren(new Option("None", ""));
    types.forEach((t) => select.appendChild(new Option(t.name, t.slug)));
    const pick = types.find((t) => t.slug === current) || types.find((t) => t.name.toLowerCase().includes(keyword));
    select.value = pick ? pick.slug : "";
  }

  async function loadSchoolMenus(district, slug, keepCurrent) {
    setStatus(nsStatus, "Loading this school's menus…");
    const data = await getJSON(`/api/nutrislice/school?district=${encodeURIComponent(district)}&slug=${encodeURIComponent(slug)}`);
    const types = data.school.menu_types;
    fillMenuSelect($("#ns-breakfast"), types, "breakfast", keepCurrent ? $("#ns-breakfast").value : "");
    fillMenuSelect($("#ns-lunch"), types, "lunch", keepCurrent ? $("#ns-lunch").value : "");
    if (!types.length) {
      setStatus(nsStatus, "This school has no active menus on Nutrislice right now.", "error");
    } else {
      setStatus(nsStatus, `Loaded ${types.length} menu${types.length === 1 ? "" : "s"}. Check the breakfast and lunch choices, then save.`, "ok");
    }
    return data.school;
  }

  async function chooseSchool(district, s) {
    try {
      const info = await loadSchoolMenus(district, s.slug, false);
      school.district = district;
      school.slug = info.slug;
      school.name = info.name;
      $("#ns-school-name").textContent = info.name;
      $("#ns-district-label").textContent = district;
      $("#ns-selected").hidden = false;
      $("#ns-search").hidden = true;
      if (!$("#m_enabled").checked) {
        $("#m_enabled").checked = true;
        syncMenusEnabled();
      }
    } catch (err) {
      setStatus(nsStatus, err.message, "error");
    }
  }

  // Refresh the saved school's menu choices so the dropdowns list every option.
  if (school.district && school.slug) {
    loadSchoolMenus(school.district, school.slug, true)
      .then(() => setStatus(nsStatus, ""))
      .catch((err) => setStatus(nsStatus, "Couldn't refresh the saved school's menus: " + err.message, "error"));
  }

  // ----- Save -----
  function collect() {
    const selected = (sel) => sel.options[sel.selectedIndex] || { value: "", text: "" };
    const breakfast = selected($("#ns-breakfast"));
    const lunch = selected($("#ns-lunch"));
    return {
      palette: ($("input[name=palette]:checked") || {}).value,
      parents_title: $("#parents_title").value,
      kids_title: $("#kids_title").value,
      kids_enabled: $("#kids_enabled").checked,
      hostnames: {
        parents: $("#h_parents").value,
        kids: $("#h_kids").value,
        menus: $("#h_menus").value,
      },
      links: $$("tr[data-row]").map((tr) => ({
        active: $(".l-active", tr).checked,
        icon: $(".l-icon", tr).value,
        title: $(".l-title", tr).value,
        subtitle: $(".l-subtitle", tr).value,
        url: $(".l-url", tr).value,
        placement: $(".l-placement", tr).value,
        kids: $(".l-kids", tr).checked,
      })),
      menus: {
        enabled: $("#m_enabled").checked,
        title: $("#m_title").value,
        subtitle: $("#m_subtitle").value,
        icon: $("#m_icon").value,
        placement: $("#m_placement").value,
        kids: $("#m_kids").checked,
        district: school.district,
        school_slug: school.slug,
        school_name: school.name,
        breakfast_slug: breakfast.value,
        breakfast_name: breakfast.value ? breakfast.text : "",
        lunch_slug: lunch.value,
        lunch_name: lunch.value ? lunch.text : "",
      },
    };
  }

  // Where each validation error is shown.
  function fieldFor(key) {
    let m = key.match(/^links\.(\d+)\.(title|url)$/);
    if (m) return $(`tr[data-row="${m[1]}"] .l-${m[2]}`);
    m = key.match(/^hostnames\.(\w+)$/);
    if (m) return $("#h_" + m[1]);
    if (key === "menus.school") return $("#ns-district");
    if (key === "menus.meals") return $("#ns-breakfast");
    return null;
  }

  const saveStatus = $("#save-status");
  const saveBtn = $("#save");
  $("#config").addEventListener("submit", async (e) => {
    e.preventDefault();
    $$(".invalid").forEach((el) => el.classList.remove("invalid"));
    saveBtn.disabled = true;
    setStatus(saveStatus, "Saving…");
    try {
      const resp = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-HomeApps": "1" },
        body: JSON.stringify(collect()),
      });
      const data = await resp.json().catch(() => ({ ok: false, errors: { _: "Unexpected response from the server." } }));
      if (resp.ok && data.ok) {
        const notice = $(".notice");
        if (notice) notice.hidden = true;
        setStatus(saveStatus, "Saved. The live pages are updated.", "ok");
      } else {
        const errors = data.errors || {};
        Object.keys(errors).forEach((k) => {
          const el = fieldFor(k);
          if (el) el.classList.add("invalid");
        });
        const first = Object.keys(errors).map(fieldFor).find(Boolean);
        if (first) first.scrollIntoView({ behavior: "smooth", block: "center" });
        setStatus(saveStatus, "Not saved: " + Object.values(errors).join(" "), "error");
      }
    } catch (err) {
      setStatus(saveStatus, "Not saved: couldn't reach the configuration server.", "error");
    } finally {
      saveBtn.disabled = false;
    }
  });
})();
