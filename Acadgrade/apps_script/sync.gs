/**
 * SW-12 Live Google Sheets -> Supabase Edge Function Sync
 *
 * Expected Sheet Tabs:
 *  1) "Attendance": institutional_id | subject_code | academic_term | period_key | period_date | classes_held | classes_attended
 *  2) "Marks":      institutional_id | subject_code | academic_term | assessment_type | marks_obtained | max_marks
 *
 * Script Properties required (Project Settings -> Script Properties):
 *  - EDGE_FUNCTION_URL:     https://<PROJECT_REF>.supabase.co/functions/v1/sheets-sync
 *  - SHEETS_WEBHOOK_SECRET: <same high-entropy secret set in Supabase Edge Function Secrets>
*/
const TARGET_TABS = {
  Attendance: "attendance",
  Marks: "marks",
};

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu("SW-12 Dashboard Sync")
    .addItem("Sync Active Tab Now", "syncActiveSheetNow")
    .addItem("Full Reconciliation Sweep", "reconcileAllTabs")
    .addToUi();
}

/**
 * Attach as an INSTALLABLE Trigger: Event source = From spreadsheet, Event type = On edit
 */
function handleSheetEdit(e) {
  if (!e || !e.range) return;
  const sheet = e.range.getSheet();
  const datasetType = TARGET_TABS[sheet.getName()];
  if (!datasetType) return;
  if (e.range.getRow() === 1) return; // Ignore header row

  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(30000);
    const startRow = Math.max(2, e.range.getRow());
    const numRows = e.range.getNumRows();
    const lastCol = sheet.getLastColumn();
    const headers = sheet.getRange(1, 1, 1, lastCol).getValues()[0].map(normalizeHeader_);
    const values = sheet.getRange(startRow, 1, numRows, lastCol).getValues();

    const rows = rowsToObjects_(headers, values);
    if (rows.length > 0) {
      postBatchToSupabase_(datasetType, rows);
    }
  } finally {
    lock.releaseLock();
  }
}

/**
 * Attach as an INSTALLABLE Time-Driven Trigger (every 15 minutes)
 */
function reconcileAllTabs() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(30000);
    Object.keys(TARGET_TABS).forEach((tabName) => {
      const sheet = ss.getSheetByName(tabName);
      if (sheet && sheet.getLastRow() > 1) {
        syncWholeSheet_(sheet, TARGET_TABS[tabName]);
      }
    });
  } finally {
    lock.releaseLock();
  }
}

function syncActiveSheetNow() {
  const sheet = SpreadsheetApp.getActiveSheet();
  const datasetType = TARGET_TABS[sheet.getName()];
  if (!datasetType) {
    SpreadsheetApp.getUi().alert("Switch to the 'Attendance' or 'Marks' tab first.");
    return;
  }
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(30000);
    const summary = syncWholeSheet_(sheet, datasetType);
    SpreadsheetApp.getUi().alert("Sync complete: " + JSON.stringify(summary));
  } finally {
    lock.releaseLock();
  }
}

function syncWholeSheet_(sheet, datasetType) {
  const data = sheet.getDataRange().getValues();
  if (data.length < 2) return { upserted: 0 };
  const headers = data[0].map(normalizeHeader_);
  const allRows = rowsToObjects_(headers, data.slice(1));

  // Chunk into batches of 250 rows to respect Edge Function 2s CPU limit
  const CHUNK_SIZE = 250;
  let totalUpserted = 0;
  let totalRejected = 0;

  for (let i = 0; i < allRows.length; i += CHUNK_SIZE) {
    const res = postBatchToSupabase_(datasetType, allRows.slice(i, i + CHUNK_SIZE));
    if (res && res.result) {
      totalUpserted += res.result.rows_upserted || 0;
      totalRejected += res.result.rows_rejected || 0;
    }
  }
  return { rows_upserted: totalUpserted, rows_rejected: totalRejected };
}

function postBatchToSupabase_(datasetType, rows) {
  const props = PropertiesService.getScriptProperties();
  const url = props.getProperty("EDGE_FUNCTION_URL");
  const secret = props.getProperty("SHEETS_WEBHOOK_SECRET");
  if (!url || !secret) {
    throw new Error("Missing EDGE_FUNCTION_URL or SHEETS_WEBHOOK_SECRET in Script Properties.");
  }

  const rawBody = JSON.stringify({ dataset_type: datasetType, rows: rows });
  const timestamp = String(Math.floor(Date.now() / 1000));
  const signatureBytes = Utilities.computeHmacSha256Signature(
    `${timestamp}.${rawBody}`,
    secret,
    Utilities.Charset.UTF_8
  );
  const signatureHex = signatureBytes
    .map((b) => ("0" + (b & 0xff).toString(16)).slice(-2))
    .join("");

  const response = UrlFetchApp.fetch(url, {
    method: "post",
    contentType: "application/json",
    headers: {
      "x-sw12-timestamp": timestamp,
      "x-sw12-signature": signatureHex,
    },
    payload: rawBody,
    muteHttpExceptions: true,
  });

  const code = response.getResponseCode();
  const text = response.getContentText();
  if (code < 200 || code >= 300) {
    console.error(`Supabase sync HTTP ${code}: ${text}`);
    throw new Error(`Sync failed (${code}): ${text}`);
  }
  return JSON.parse(text);
}

function normalizeHeader_(h) {
  return String(h || "").trim().toLowerCase().replace(/\s+/g, "_");
}

function rowsToObjects_(headers, matrix) {
  const nowIso = new Date().toISOString();
  const out = [];
  for (let r = 0; r < matrix.length; r++) {
    const row = matrix[r];
    if (!row[0]) continue; // Skip blank rows
    const obj = { source_updated_at: nowIso };
    for (let c = 0; c < headers.length; c++) {
      let val = row[c];
      if (val instanceof Date) {
        val = Utilities.formatDate(val, Session.getScriptTimeZone(), "yyyy-MM-dd");
      } else if (typeof val === "string") {
        val = val.trim().replace(/%$/, "");
      }
      obj[headers[c]] = val === "" ? null : val;
    }
    out.push(obj);
  }
  return out;
}