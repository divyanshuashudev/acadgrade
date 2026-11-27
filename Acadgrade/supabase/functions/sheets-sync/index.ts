import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "npm:@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SUPABASE_SECRET_KEY =
  Deno.env.get("SUPABASE_SECRET_KEY") ??
  Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const WEBHOOK_SECRET = Deno.env.get("SHEETS_WEBHOOK_SECRET")!;

const supabaseAdmin = createClient(SUPABASE_URL, SUPABASE_SECRET_KEY, {
  auth: { persistSession: false, autoRefreshToken: false },
});

async function verifyHmac(
  rawBody: string,
  timestamp: string,
  signatureHex: string,
): Promise<boolean> {
  if (!WEBHOOK_SECRET || !timestamp || !signatureHex) return false;

  const tsNum = Number(timestamp);
  if (Number.isNaN(tsNum) || Math.abs(Date.now() / 1000 - tsNum) > 300) {
    return false; // Reject replays older than 5 minutes
  }

  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(WEBHOOK_SECRET),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );

  const signed = await crypto.subtle.sign(
    "HMAC",
    key,
    encoder.encode(`${timestamp}.${rawBody}`),
  );
  const expectedHex = Array.from(new Uint8Array(signed))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");

  if (expectedHex.length !== signatureHex.length) return false;
  let diff = 0;
  for (let i = 0; i < expectedHex.length; i++) {
    diff |= expectedHex.charCodeAt(i) ^ signatureHex.charCodeAt(i);
  }
  return diff === 0;
}

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), {
      status: 405,
      headers: { "Content-Type": "application/json" },
    });
  }

  try {
    const rawBody = await req.text();
    const timestamp = req.headers.get("x-sw12-timestamp") ?? "";
    const signature = req.headers.get("x-sw12-signature") ?? "";

    const valid = await verifyHmac(rawBody, timestamp, signature);
    if (!valid) {
      console.error("Invalid HMAC signature or expired timestamp");
      return new Response(JSON.stringify({ error: "Bad signature" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    const payload = JSON.parse(rawBody);
    const kind = payload.dataset_type; // "attendance" | "marks"
    const rows = Array.isArray(payload.rows) ? payload.rows : [];

    if (!rows.length || !["attendance", "marks"].includes(kind)) {
      return new Response(JSON.stringify({ error: "Invalid payload" }), {
        status: 422,
        headers: { "Content-Type": "application/json" },
      });
    }

    const rpcName =
      kind === "attendance" ? "upsert_attendance_batch" : "upsert_marks_batch";

    const { data, error } = await supabaseAdmin.rpc(rpcName, {
      p_rows: rows,
      p_source_system: "google_sheets",
    });

    if (error) {
      console.error("RPC error:", error);
      return new Response(JSON.stringify({ error: error.message }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }

    await supabaseAdmin.from("ingestion_logs").insert({
      source: "google_sheets",
      rows_received: rows.length,
      rows_upserted: data?.rows_upserted ?? 0,
      rows_rejected: data?.rows_rejected ?? 0,
      error_summary: data?.rejected ?? [],
    });

    return new Response(JSON.stringify({ ok: true, result: data }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  } catch (err) {
    console.error("Sync failure:", err);
    return new Response(JSON.stringify({ error: String(err) }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
});