"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const D = JSON.parse($("report").textContent);
  const demo = D.mode === "Exercise";
  const all = D.rows,
    S = D.summary,
    map = new Map(all.map((r) => [r.id, r]));
  const children = new Map();
  for (const r of all) {
    if (r.parent) {
      if (!children.has(r.parent)) children.set(r.parent, []);
      children.get(r.parent).push(r.id);
    }
  }
  const paths = {
    download: "M12 3v12m-5-5 5 5 5-5 M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
    printer: "M6 9V3h12v6 M6 17H3V9h18v8h-3 M6 14h12v7H6z M17 11.5h1",
    shield: "M12 2 21 6v6c0 5-6 9-9 10-3-1-9-5-9-10V6z M8 12l3 3 5-6",
    arrow: "m9 6 6 6-6 6",
    find: "M19 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0zm-2.5 6.5 5 5",
    alert: "M12 3 1.5 21h21z M12 9v5 M12 17v.2",
    check: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M7.5 12l3 3 6-6",
    minus: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M8 12h8",
    file: "M5 3h9l5 5v13H5z M13 3v6h6 M9 13h6 M9 16.5h4",
    delta: "M8 4h8l5 8-5 8H8l-5-8z M12 8v5 M12 16v.1",
    chain: "M10 7 12 5a5 5 0 1 1 7 7l-3 3M14 17l-2 2a5 5 0 1 1-7-7l3-3 M8 16l8-8",
    tree: "M9 2h6v5H9z M2 16h6v5H2z M16 16h6v5h-6z M12 7v4 M5 16v-5h14v5",
    box: "M3 4h18v5H3zM5 9v11h14V9 M10 13h4",
    copy: "M8 8h12v13H8z M15 5V3H3v13h2",
    x: "m6 6 12 12M6 18 18 6",
    up: "M12 20V4m-5 5 5-5 5 5",
    down: "M12 4v16m-5-5 5 5 5-5",
    expand: "m6 9 6 6 6-6",
    info: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M12 11v5 M12 7.5v.3",
    time: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M12 6v6l4 2",
    more: "M6 12h.1 M12 12h.1 M18 12h.1",
  };
  const icon = (name) =>
    `<svg class="ic" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85"><path d="${paths[name]}"/></svg>`;
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const spec = {
    Clear: ["Cleared", "Clear", "check"],
    Changed: ["Changed", "Changed", "delta"],
    Missing: ["Missing", "Missing", "minus"],
    Custody: ["Custody issues", "Custody issue", "chain"],
    Lineage: ["Source holds", "Source hold", "tree"],
    Unreadable: ["Unreadable", "Unreadable", "alert"],
    Unlisted: ["Unlisted", "Unlisted", "file"],
    Reference: ["Reference holds", "Reference hold", "alert"],
  };
  const badge = (r) => `<span class="badge ${r.finding}"><i></i>${spec[r.finding][1]}</span>`;
  const time = (t) =>
    new Date(t).toLocaleString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
      timeZone: "UTC",
    }) + " UTC";
  const shortSize = (n) => (n === null ? "—" : n.toLocaleString("en-US") + " B");
  const numberByFinding = {};
  for (const r of all) numberByFinding[r.finding] = (numberByFinding[r.finding] || 0) + 1;
  const first =
    all.find((r) => r.finding !== "Clear" && children.has(r.id)) ||
    all.find((r) => r.finding !== "Clear") ||
    all[0];
  let selected = first.id,
    filter = S.review ? "Review" : "All",
    ascending = true,
    page = 0;
  const PAGE = 100;
  const matches = (r) =>
    filter === "All" || (filter === "Review" ? r.finding !== "Clear" : r.finding === filter);
  const activeSearch = () => $("search").value.trim().toLowerCase();
  function summary() {
    const stats = Object.entries(spec).filter(
      ([k]) => numberByFinding[k] || ["Clear", "Changed", "Missing", "Custody", "Lineage"].includes(k),
    );
    $("summary").innerHTML = stats
      .map(
        ([k, [name, , glyph]]) =>
          `<button class="metric ${k}" data-filter="${k}" aria-pressed="${filter === k}" ${numberByFinding[k] ? "" : "disabled"}><span class="glyph">${icon(glyph)}</span><span class="stat"><strong>${numberByFinding[k] || 0}</strong><span>${name}</span></span></button>`,
      )
      .join("");
    $("summary")
      .querySelectorAll("button")
      .forEach(
        (b) => (b.onclick = () => setFilter(filter === b.dataset.filter ? "All" : b.dataset.filter)),
      );
  }
  function setFilter(next) {
    filter = next;
    page = 0;
    $("search").value = "";
    draw();
  }
  function draw(anchor = false) {
    const word = activeSearch();
    let visible = all.filter(
      (r) =>
        matches(r) &&
        (!word ||
          [r.id, r.file, r.source, r.group, r.expected, r.observed, r.finding].some(
            (v) => v && v.toLowerCase().includes(word),
          )),
    );
    if (!ascending) visible.reverse();
    if (anchor) page = Math.max(0, Math.floor(visible.findIndex((r) => r.id === selected) / PAGE));
    const pages = Math.max(1, Math.ceil(visible.length / PAGE));
    if (page >= pages) page = 0;
    const slice = visible.slice(page * PAGE, page * PAGE + PAGE);
    if (!slice.some((r) => r.id === selected)) selected = slice[0]?.id ?? null;
    $("review").setAttribute("aria-pressed", filter === "Review" ? "true" : "false");
    $("all").setAttribute("aria-pressed", filter === "All" ? "true" : "false");
    $("sort").innerHTML = (demo ? "Evidence" : "File") + icon(ascending ? "up" : "down");
    const rows = $("rows");
    rows.innerHTML =
      slice
        .map(
          (r) => `<button class="grid row" aria-pressed="${selected === r.id}">
  <span class="key"><span class="fileicon">${icon("file")}</span><span><strong dir="auto">${esc(r.id)}</strong>${demo ? `<small>${esc(r.group)}</small>` : ""}</span></span>
  <span class="category">${esc(demo ? r.source : shortSize(r.size))}</span>${badge(r)}${icon("arrow")}</button>`,
        )
        .join("") || '<div class="empty">No records match this view.</div>';
    rows.querySelectorAll("button").forEach(
      (b, i) =>
        (b.onclick = () => {
          selected = slice[i].id;
          rows
            .querySelectorAll("button")
            .forEach((e) => e.setAttribute("aria-pressed", String(b === e)));
          inspect();
          if (matchMedia("(max-width: 900px)").matches)
            $("inspector").scrollIntoView({ block: "start" });
        }),
    );
    rows.scrollTop = 0;
    if (anchor) {
      const b = rows.querySelector('[aria-pressed="true"]');
      if (b) rows.scrollTop = b.offsetTop - rows.clientHeight / 2 + b.offsetHeight / 2;
    }
    $("count").innerHTML =
      pages > 1
        ? `<button id="last" ${page ? "" : "disabled"}>Prev</button> ${page + 1} / ${pages} <button id="next" ${page + 1 < pages ? "" : "disabled"}>Next</button> · ${visible.length} files`
        : `Showing ${visible.length} of ${all.length} files`;
    if ($("last")) {
      $("last").onclick = () => {
        page--;
        draw();
      };
      $("next").onclick = () => {
        page++;
        draw();
      };
    }
    $("reset").disabled = filter === "All" && !word && ascending && page === 0;
    summary();
    inspect();
  }
  function jump(id) {
    if (!map.has(id)) return;
    selected = id;
    if (!matches(map.get(id)) || activeSearch()) {
      filter = "All";
      $("search").value = "";
    }
    draw(true);
    $("inspector").focus({ preventScroll: true });
  }
  function explain(r) {
    switch (r.finding) {
      case "Changed":
        return "The measured bytes differ from the reference. Preserve both versions for comparison.";
      case "Missing":
        return "The listed file was absent at audit time. Confirm the path and obtain a documented copy.";
      case "Lineage":
        return (
          "This file passed its own checks. Its source " +
          r.blocked_by +
          " needs review before you rely on it."
        );
      case "Clear":
        return r.parent
          ? "The file, custody record and declared source path passed their checks."
          : "File and custody checks passed. No parent was declared.";
      case "Custody":
        return r.custody_error + ". Request the original log from the custodian.";
      case "Unreadable":
        return r.error + ". Inspect the working copy before retrying.";
      case "Unlisted":
        return "The file appears in the folder and has no entry in the reference inventory.";
      default:
        return "The supplied checkpoint differs from the reference file. Confirm which receipt is trusted.";
    }
  }
  function hashbox(name, hash) {
    return `<div class="digest"><span>${esc(name)}</span>${hash ? `<code>${esc(hash)}</code><button class="icon" aria-label="Copy ${esc(name)}" data-copy="${esc(hash)}">${icon("copy")}</button>` : "<em>Unavailable</em>"}</div>`;
  }
  let timer;
  function say(message) {
    $("toast").hidden = false;
    $("toast").textContent = message;
    clearTimeout(timer);
    timer = setTimeout(() => ($("toast").hidden = true), 2800);
  }
  function copies(container) {
    container.querySelectorAll("[data-copy]").forEach(
      (b) =>
        (b.onclick = async () => {
          try {
            await navigator.clipboard.writeText(b.dataset.copy);
            say("SHA-256 copied");
          } catch {
            const s = window.getSelection();
            s.selectAllChildren(b.previousElementSibling);
            say("Digest selected. Press Ctrl+C or ⌘C to copy.");
          }
        }),
    );
  }

  function graph(r) {
    const line = [r.id];
    let up = r;
    while (up.parent) {
      line.unshift(up.parent);
      up = map.get(up.parent);
      if (line.length > 3) break;
    }
    if (line.length > 3) line.splice(0, 1);
    let last = line.at(-1);
    while (line.length < 3 && children.get(last)?.length === 1) {
      last = children.get(last)[0];
      line.push(last);
    }
    const extra = (children.get(last) || []).filter((k) => !line.includes(k));
    const node = (id) => {
      const v = map.get(id);
      return `<button class="node ${v.finding}" data-jump="${esc(id)}" title="${esc(id)}" aria-current="${v === r}"><strong dir="auto">${esc(id)}</strong><small>${v.parent ? "Derived" : "Source"} · ${spec[v.finding][1]}</small></button>`;
    };
    const dups = D.duplicates[r.observed] || [];
    const relatives = (ids, label) =>
      ids.length
        ? `<details class="related"><summary>${esc(label)} (${ids.length}) ${icon("expand")}</summary><div>${ids.map((id) => `<button data-jump="${esc(id)}">${esc(id)}</button>`).join("")}</div></details>`
        : "";
    return `<section class="part"><h3>${icon("tree")}Provenance<span class="meta">${r.lineage === "Unlisted" ? "Unlisted" : r.depth ? "Depth " + r.depth : "Origin"}</span></h3>
  ${
    r.lineage === "Unlisted"
      ? "<p>No source was recorded in this manifest.</p>"
      : !r.parent && !children.has(r.id)
        ? "<p>No parent or derivative was declared.</p>"
        : `${line[0] !== r.root ? `<button class="text" data-jump="${esc(r.root)}">Go to origin · ${esc(r.root)}</button>` : ""}<div class="nodes">${line.map(node).join(`<span class="connector">${icon("arrow")}</span>`)}</div>${relatives(extra, "Direct derivatives of " + last)}`
  }
  ${relatives(
    dups.filter((id) => id !== r.id),
    "Other files with identical bytes",
  )}</section>`;
  }
  function custody(r) {
    const events = r.events.length ? r.events : r.expected ? D.events : [];
    return `<details class="part custody" ${r.custody === "Missing" || r.custody === "Broken" ? "open" : ""}>
  <summary>${icon("chain")}Chain of custody<span class="meta ${r.custody === "Valid" ? "good" : "bad"}">${esc(r.custody)}${events.length ? " · " + events.length + " events" : ""}</span>${icon("expand")}</summary>
  ${
    events.length
      ? `<p>${demo ? "Per-file history" : "Folder history"} · Times in UTC</p>
  <ol>${events
    .map(
      (
        e,
      ) => `<li><strong>${esc(e.action)}</strong> ${esc(e.actor)}${e.actor !== e.holder ? " → " + esc(e.holder) : ""}<time>${esc(e.at.replace("T", " ").replace("Z", ""))}</time>
  <details class="event"><summary>Event ${e.seq} links ${icon("expand")}</summary>${hashbox("Previous", e.prev)}${hashbox("Event", e.hash)}</details></li>`,
    )
    .join("")}</ol>`
      : `<p>${esc(r.custody_error || "No custody history for unlisted files.")}</p>`
  }
  ${r.head ? hashbox("Head", r.head) : ""}</details>`;
  }
  function inspect() {
    const r = map.get(selected),
      pane = $("inspector");
    if (!r) {
      pane.innerHTML = '<div class="empty">Select a file to inspect its checks.</div>';
      return;
    }
    pane.innerHTML = `<div class="detail">
   <div class="line"><h2 dir="auto">${esc(r.id)}</h2>${badge(r)}</div>
   <div class="path" dir="auto">${demo ? esc(r.file) + " &nbsp;·&nbsp; " : ""}${esc(r.source)} &nbsp;·&nbsp; ${shortSize(r.size)}</div>
   <div class="reason ${r.finding}">${icon(spec[r.finding][2])}<span>${esc(explain(r))}</span></div>
   </div>
   <section class="part hashes">
    <h3>${icon("shield")}SHA-256 comparison<span class="meta ${r.content === "Matched" ? "good" : "bad"}">${esc(r.content)}</span></h3>
    <div class="pair">${hashbox("Expected", r.expected)}${hashbox("Observed", r.observed)}</div>
    ${r.expected ? `<div class="test"><button id="compare" class="text">${icon("find")}Check a local copy</button><input type="file" id="pick" hidden><span>32 MiB limit</span></div><div id="result" role="status"></div>` : ""}
   </section>${graph(r)}${custody(r)}
   ${r.note ? `<details class="part"><summary>${icon("file")}Exercise note${icon("expand")}</summary><p>${esc(r.note)}</p></details>` : ""}`;
    pane.querySelectorAll("[data-jump]").forEach((b) => (b.onclick = () => jump(b.dataset.jump)));
    copies(pane);
    const pick = $("pick"),
      res = $("result"),
      compare = $("compare");
    if (pick) {
      compare.onclick = () => {
        pick.value = "";
        pick.click();
      };
      pick.onchange = async () => {
        const f = pick.files[0];
        if (!f) return;
        if (f.size > 32 * 1024 * 1024) {
          res.textContent =
            "This file exceeds the browser limit. Use the Python audit for larger files.";
          return;
        }
        compare.disabled = true;
        try {
          const bytes = await crypto.subtle.digest("SHA-256", await f.arrayBuffer());
          const actual = Array.from(new Uint8Array(bytes), (b) => b.toString(16).padStart(2, "0")).join(
            "",
          );
          const good = actual === r.expected;
          res.innerHTML = `<b class="${good ? "good" : "bad"}">${good ? "Matches reference" : "Different from reference"}</b> · ${esc(f.name)}${hashbox("Local", actual)}<small>This comparison leaves the saved report unchanged.</small>`;
          copies(res);
        } catch {
          res.textContent =
            "Unable to read or hash the file here. Try a local browser with Web Crypto or use the Python audit.";
        } finally {
          compare.disabled = false;
        }
      };
    }
  }
  function printed() {
    const flagged = all.filter((r) => r.finding !== "Clear");
    $("printview").innerHTML =
      `<h2>${S.clear} clear · ${S.review} for review</h2><p>${S.matched} of ${S.listed} listed files matched their content checks. ${S.custody_faults} files have custody issues. ${S.lineage_holds} additional files depend on a flagged source.</p>
 <p>${esc(D.anchor.subject)} · ${D.anchor.matched ? "Reference matched" : "Checkpoint mismatch"}</p>${hashbox("Expected", D.anchor.expected)}${hashbox("Observed", D.anchor.observed)}
 ${flagged.map((r) => `<article><strong>${esc(r.file)} · ${spec[r.finding][1]}</strong><p>${esc(explain(r))}</p><p>Custody · ${esc(r.custody)} ${r.finding === "Custody" ? "" : esc(r.custody_error)}<br>Declared parent · ${esc(r.parent || "None")}</p>${hashbox("Expected", r.expected)}${hashbox("Observed", r.observed)}</article>`).join("")}`;
  }
  document
    .querySelectorAll("[data-icon]")
    .forEach((b) => b.insertAdjacentHTML("afterbegin", icon(b.dataset.icon)));
  document.title = "Forensic Lens · " + D.case_id;
  $("caseId").textContent = "Case " + D.case_id;
  $("mode").textContent = demo ? "Synthetic exercise" : "Folder audit";
  $("date").textContent = time(D.created);
  $("reference").innerHTML =
    icon(D.anchor.matched ? "shield" : "alert") +
    (D.anchor.matched ? "Checkpoint matched" : "Checkpoint mismatch") +
    icon("arrow");
  $("reference").className = D.anchor.matched ? "good" : "bad";
  $("reference").onclick = () => {
    $("body").innerHTML =
      `<p>${demo ? "The reference is the bundled teaching manifest. Its checkpoint is part of the exercise." : "The reference is the exact receipt file. Confirm that the expected SHA-256 came from an independent record."}</p>${hashbox("Expected", D.anchor.expected)}${hashbox("Observed", D.anchor.observed)}
 ${demo ? "" : hashbox("Manifest", D.manifest_sha256)}
 <p>${S.matched} of ${S.listed} listed files matched their bytes. ${S.origins} origins and ${S.derived} derivatives passed all checks.</p>
 <p>A match establishes consistency with a checkpoint. It cannot authenticate a person or establish intent.</p>`;
    copies($("body"));
    $("modal").showModal();
  };
  $("close").onclick = () => $("modal").close();
  $("issues").innerHTML = D.issues.map((t) => `<p>${esc(t)}</p>`).join("");
  $("review").querySelector("span").textContent = S.review;
  $("all").querySelector("span").textContent = all.length;
  $("glass").innerHTML = icon("find");
  $("second").textContent = demo ? "Source" : "Size";
  $("all").onclick = () => setFilter("All");
  $("review").onclick = () => setFilter("Review");
  $("search").oninput = () => {
    page = 0;
    draw();
  };
  $("sort").onclick = () => {
    ascending = !ascending;
    page = 0;
    draw();
  };
  $("reset").onclick = () => {
    ascending = true;
    setFilter("All");
  };
  $("version").textContent = "Forensic Lens v" + D.version;
  $("notice").innerHTML =
    icon("info") +
    `<span>${demo ? "This exercise uses fictional records. " : ""}Findings describe recorded data and file integrity. Verify custody claims separately. ${S.duplicate_groups ? S.duplicate_groups + " groups have identical bytes." : ""}</span>`;
  $("export").onclick = () => {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(D, null, 2) + "\n"], { type: "application/json" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "Forensic-Lens-" + D.case_id + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
  };
  $("print").onclick = () => window.print();
  window.addEventListener("beforeprint", printed);
  draw(true);
})();
