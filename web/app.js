"use strict";

const form = document.querySelector("#search-form");
const input = document.querySelector("#search-input");
const submit = document.querySelector("#submit-search");
const examples = document.querySelector("#example-list");
const statusText = document.querySelector("#live-status");
const errorBox = document.querySelector("#request-error");
const results = document.querySelector("#results");
const relatedNotice = document.querySelector("#related-notice");
const resultList = document.querySelector("#result-list");
const showAll = document.querySelector("#show-all");
const resultTitle = document.querySelector("#results-title");
const resultPages = document.querySelector("#result-pages");
const previousPage = document.querySelector("#previous-page");
const nextPage = document.querySelector("#next-page");
const emptyState = document.querySelector("#empty-result");
const reviewDialog = document.querySelector("#review-dialog");
const reviewEvents = document.querySelector("#review-events");
const referenceDialog = document.querySelector("#reference-dialog");
const referenceInput = document.querySelector("#reference-query");
const referenceCategory = document.querySelector("#reference-category");
const referenceResults = document.querySelector("#reference-results");
const referenceStatus = document.querySelector("#reference-status");
const productDialog = document.querySelector("#product-dialog");
const productTitle = document.querySelector("#product-title");
const productDetails = document.querySelector("#product-details");
const number = new Intl.NumberFormat("en-US");
const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const reasonLabels = {
  unsupported_format: "Unsupported part-number format",
  unsupported_measurement: "Measurement could not be verified",
  unsupported_shoe_scale: "EU shoe size needed",
  ambiguous_request: "Conflicting specifications in the query",
  unverified_match: "Specification could not be confirmed",
  no_exact_match: "No exact catalog match",
};
let current = null;
let firstPage = null;
let dialectWords = {};
let expanded = false;
let request = null;
let referenceProducts = null;
let activeProduct = null;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The request could not be completed.");
  return data;
}

function markExample(id) {
  for (const button of examples.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.id === id));
  }
}

function openError(text) {
  errorBox.textContent = text;
  errorBox.hidden = false;
}

async function loadSetup() {
  try {
    const data = await api("/api/config");
    dialectWords = data.dialect_words || {};
    renderReferences();
    document.querySelector("#catalog-summary").textContent =
      `${number.format(data.catalog_count)} listings across ${data.department_count} departments`;
    for (const scenario of data.scenarios) {
      const button = element("button", undefined, "example");
      button.type = "button";
      button.dataset.id = scenario.id;
      button.setAttribute("aria-pressed", "false");
      const label = element("span");
      label.append(element("strong", scenario.title), element("small", scenario.label));
      const arrow = element("span", "↗", "example-arrow");
      arrow.setAttribute("aria-hidden", "true");
      button.append(label, arrow);
      button.addEventListener("click", () => {
        input.value = scenario.query;
        performSearch(scenario.id);
      });
      examples.append(button);
    }
  } catch {
    openError("The examples could not be loaded. Refresh the page to try again.");
  }
}

function renderItem(item) {
  const card = element("article", undefined, "result");
  const heading = element("div", undefined, "result-top");
  const title = element("h3");
  const detailsButton = element("button", item.title, "product-link");
  detailsButton.type = "button";
  detailsButton.addEventListener("click", () => showProduct(item.sku));
  title.append(detailsButton);
  heading.append(title);
  if (item.price && Number.isFinite(Number(item.price))) {
    heading.append(element("span", currency.format(Number(item.price)), "price"));
  }
  card.append(heading, element("p", `${item.category} · ${item.source || item.sku}`, "product-meta"));
  if (item.evidence?.length) {
    const evidence = element("div", undefined, "product-evidence");
    for (const field of item.evidence) {
      evidence.append(element("span", field.value, "chip"), element("small", field.source));
    }
    card.append(evidence);
  }
  return card;
}

function renderEmpty() {
  emptyState.replaceChildren(element("h3", "No verified matches"));
  if (current.note) emptyState.append(element("p", current.note));
  if (current.suggested_query) {
    const corrected = current.suggested_query;
    const retry = element("button", "Search with corrected number", "secondary-button");
    retry.type = "button";
    retry.addEventListener("click", () => {
      input.value = corrected;
      performSearch();
    });
    emptyState.append(retry);
  }
  if (current.review_error) {
    emptyState.append(element("p", "The review queue is temporarily unavailable."));
  } else if (current.review_id) {
    emptyState.append(element("p", `Logged for review as ${current.review_id}.`));
    const button = element("button", "View review queue", "secondary-button");
    button.type = "button";
    button.addEventListener("click", showReview);
    emptyState.append(button);
  }
}

function renderResults() {
  if (!current) return;
  const matchesPage = current.pilot;
  const filters = document.querySelector("#constraints");
  const items = expanded ? matchesPage.items : matchesPage.items.slice(0, 6);
  resultTitle.textContent = current.query;
  const chips = current.constraints.map(
    (field) => element("span", `${field.label} · ${field.value}`, "chip")
  );
  if (current.association) {
    chips.unshift(element("span", `Related · ${current.association}`, "chip"));
  }
  filters.replaceChildren(...chips);
  filters.hidden = !chips.length;
  const notice = items.length ? current.related_notice : null;
  relatedNotice.textContent = notice || "";
  relatedNotice.hidden = !notice;
  const matches = matchesPage.count === 1 ? "1 catalog match" : `${number.format(matchesPage.count)} catalog matches`;
  const details = [matches];
  if (matchesPage.count > items.length && items.length) {
    details.push(`showing ${number.format(current.offset + 1)}–${number.format(current.offset + items.length)}`);
  }
  if (current.suppressed_conflicts) {
    const count = current.suppressed_conflicts;
    details.push(`${number.format(count)} conflicting ${count === 1 ? "listing" : "listings"} withheld`);
  }
  document.querySelector("#results-meta").textContent = details.join(" · ");
  resultList.replaceChildren(...items.map(renderItem));
  emptyState.hidden = matchesPage.count !== 0;
  if (!matchesPage.count) renderEmpty();
  showAll.hidden = expanded || matchesPage.items.length <= items.length;
  showAll.textContent = `Show first ${matchesPage.items.length} matches`;

  const pages = Math.ceil(matchesPage.count / current.page_size);
  const page = current.offset / current.page_size + 1;
  resultPages.hidden = !expanded || pages < 2;
  previousPage.disabled = page <= 1;
  nextPage.disabled = page >= pages;
  const pageLabel = `Page ${number.format(page)} of ${number.format(pages)}`;
  document.querySelector("#page-number").textContent = pageLabel;
  results.hidden = false;
  statusText.textContent = `${matches}.`
    + (notice ? ` ${notice}` : "")
    + (resultPages.hidden ? "" : ` ${pageLabel}.`);
}

async function performSearch(exampleId = null, pageOffset = null) {
  const paging = pageOffset !== null;
  const query = paging ? current.query : input.value.trim();
  if (!query) {
    openError("Enter a product, brand, or item number to search.");
    input.focus();
    return;
  }
  if (request) request.abort();
  const controller = new AbortController();
  request = controller;
  submit.disabled = true;
  submit.textContent = "Searching";
  errorBox.hidden = true;
  try {
    const data = paging && pageOffset === 0 ? firstPage : await api("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, offset: pageOffset ?? 0 }),
      signal: controller.signal,
    });
    if (request !== controller) return;
    current = data;
    expanded = paging;
    if (!paging) {
      firstPage = data;
      markExample(exampleId);
      document.body.classList.add("has-results");
    }
    renderResults();
    if (paging) {
      resultTitle.focus({ preventScroll: true });
      resultTitle.scrollIntoView({ block: "start" });
    }
  } catch (error) {
    if (error.name !== "AbortError" && request === controller) {
      if (!paging) {
        results.hidden = true;
        statusText.textContent = "";
        current = firstPage = null;
        markExample(null);
        document.body.classList.remove("has-results");
      }
      openError(error instanceof TypeError ? "The search server is unavailable. Try again in a moment." : error.message);
    }
  } finally {
    if (request === controller) {
      submit.disabled = false;
      submit.textContent = "Search";
      request = null;
    }
  }
}

async function showReview() {
  if (!reviewDialog.open) reviewDialog.showModal();
  reviewEvents.replaceChildren(element("p", "Loading review queue…"));
  try {
    const data = await api("/api/review");
    if (!data.events.length) {
      reviewEvents.replaceChildren(element("p", "No searches have been logged for review."));
      return;
    }
    reviewEvents.replaceChildren(...data.events.map((event) => {
      const card = element("article", undefined, "review-event");
      const attempts = `${number.format(event.hits)} ${event.hits === 1 ? "attempt" : "attempts"}`;
      card.append(element("span", event.id, "chip"),
        element("h3", event.query),
        element("p", `${reasonLabels[event.reason] || event.reason} · ${attempts}`));
      return card;
    }));
  } catch {
    reviewEvents.replaceChildren(element("p", "The review queue is temporarily unavailable."));
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  performSearch();
});
input.addEventListener("input", () => {
  markExample(null);
});
showAll.addEventListener("click", () => {
  expanded = true;
  renderResults();
});
previousPage.addEventListener("click", () => performSearch(null, current.offset - current.page_size));
nextPage.addEventListener("click", () => performSearch(null, current.offset + current.page_size));
document.querySelector("#open-review").addEventListener("click", showReview);

const fieldLabels = {
  article: "Part number",
  sku: "SKU",
  tyre_size: "Tyre size",
  shoe_size: "Shoe size (EU)",
  us_shoe_size: "Shoe size (US)",
  seller_id: "Seller ID",
  length_mm: "Length (mm)",
  length_in: "Length",
  capacity_ah: "Capacity (Ah)",
  compat: "Vehicle compatibility",
  listed_at: "Listed on",
};

function attributeLabel(key) {
  if (fieldLabels[key]) return fieldLabels[key];
  return key[0].toUpperCase() + key.slice(1).replaceAll("_", " ");
}

function definitionList(entries) {
  const list = element("dl", undefined, "product-specs");
  for (const [label, value] of entries) {
    if (!value) continue;
    const row = element("div");
    row.append(element("dt", label), element("dd", value));
    list.append(row);
  }
  return list;
}

async function showProduct(sku) {
  activeProduct = sku;
  productTitle.textContent = "Product details";
  productDetails.replaceChildren(element("p", "Loading product…", "dialog-note"));
  if (!productDialog.open) productDialog.showModal();
  try {
    const item = await api(`/api/products/${encodeURIComponent(sku)}`);
    if (activeProduct !== sku || !productDialog.open) return;
    productTitle.textContent = item.title;
    const info = [
      ["Category", item.category],
      ["Source", item.source],
      [item.source_url ? "Reference ID" : "SKU", item.sku],
    ];
    if (item.price && Number.isFinite(Number(item.price))) {
      info.push(["Catalog price", currency.format(Number(item.price))]);
    }
    info.push(["Seller ID", item.seller_id], ["Listed on", item.listed_at]);
    if (item.seller_total_listings) {
      info.push(["Listings from this seller", number.format(Number(item.seller_total_listings))]);
    }
    const attributes = Object.entries(item.attributes).map(([key, value]) => [attributeLabel(key), value]);
    productDetails.replaceChildren(
      definitionList(info),
      element("h3", item.source_url ? "Published specifications" : "Seller-provided attributes", "detail-heading"),
      attributes.length ? definitionList(attributes) :
        element("p", "No seller-provided attributes in the snapshot.", "dialog-note")
    );
    if (item.source_url) {
      const link = element("a", `View listing at ${item.source}`, "source-link");
      link.href = item.source_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      productDetails.append(link);
    }
  } catch {
    if (activeProduct === sku && productDialog.open) {
      productDetails.replaceChildren(element("p", "Product details are temporarily unavailable.", "dialog-note"));
    }
  }
}

function referenceTokens(text) {
  const tokens = text.toLowerCase().normalize("NFKD")
    .replace(/\p{M}|['’]/gu, "")
    .replace(/(\d)([a-z])/g, "$1 $2")
    .replace(/([a-z])(\d)/g, "$1 $2")
    .match(/[\p{L}\p{N}]+/gu) || [];
  return tokens.map((word) => Object.hasOwn(dialectWords, word) ? dialectWords[word] : word);
}

function renderReferences() {
  if (!referenceProducts) return;
  const category = referenceCategory.value;
  const query = referenceTokens(referenceInput.value);
  const matching = referenceProducts.filter((item) => {
    if (category && category !== item.category) return false;
    const terms = new Set(referenceTokens(
      [item.sku, item.title, item.source, item.category, ...Object.values(item.attributes)].join(" ")
    ));
    return query.every((term) => terms.has(term));
  });
  referenceStatus.textContent = matching.length === 1 ? "1 product" : `${matching.length} products`;
  referenceResults.replaceChildren(...matching.map(renderItem));
  if (!matching.length) {
    referenceResults.append(element("p", "No matching products in this collection.", "dialog-note"));
  }
}

async function openReferences() {
  if (!referenceDialog.open) referenceDialog.showModal();
  if (!referenceProducts) {
    referenceStatus.textContent = "Loading reference catalog…";
    try {
      const data = await api("/api/reference");
      referenceProducts = data.products;
    } catch {
      referenceStatus.textContent = "The reference catalog is temporarily unavailable.";
      return;
    }
  }
  renderReferences();
}

document.querySelector("#open-reference").addEventListener("click", openReferences);
referenceInput.addEventListener("input", renderReferences);
referenceCategory.addEventListener("change", renderReferences);
loadSetup();
