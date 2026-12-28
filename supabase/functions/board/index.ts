// Gives the design team's board to a signed-in person. Reads Trello only (GET), stores nothing.
// The gateway check is off because this function checks the sign-in itself: a real user, both steps passed, own password set.
import { shape } from "./logic.ts";

const env = (k: string) => Deno.env.get(k) ?? "";
const PAGE = "https://linus-labs.github.io";
const HEAD = {
  "Access-Control-Allow-Origin": PAGE, "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS", "Cache-Control": "no-store", "Content-Type": "application/json", "Vary": "Origin",
};
const say = (code: number, body: unknown) => new Response(JSON.stringify(body), { status: code, headers: HEAD });
let kept: { at: number; data: unknown } | null = null; // the last read, kept 10 seconds, so many open pages do not flood Trello

async function allowed(req: Request) {
  const auth = req.headers.get("Authorization") ?? "";
  if (!auth.startsWith("Bearer ")) return false;
  // Supabase itself says if the token is real and still good
  const r = await fetch(env("SUPABASE_URL") + "/auth/v1/user", { headers: { Authorization: auth, apikey: env("SUPABASE_ANON_KEY") } });
  if (r.status >= 500) throw new Error("Sign-in server answered " + r.status);
  if (!r.ok) return false;
  const user = await r.json();
  const part = auth.slice(7).split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  const claims = JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, "=")));
  return claims.aal === "aal2" && claims.role === "authenticated" && !user.user_metadata?.must_change_pw;
}

async function readTrello() {
  if (kept && Date.now() - kept.at < 10_000) return kept.data;
  const q = new URLSearchParams({
    fields: "name", lists: "all", list_fields: "name,closed", cards: "open",
    card_fields: "name,desc,idList,idMembers,labels,start,due,dueComplete,dateLastActivity,shortUrl",
    checklists: "all", members: "all", member_fields: "fullName,username",
  });
  const r = await fetch(`https://api.trello.com/1/boards/${encodeURIComponent(env("TRELLO_BOARD"))}?${q}`, {
    headers: { Authorization: `OAuth oauth_consumer_key="${env("TRELLO_KEY")}", oauth_token="${env("TRELLO_READ_TOKEN")}"` },
    signal: AbortSignal.timeout(20_000),
  });
  if (!r.ok) { await r.body?.cancel(); throw new Error("Trello answered " + r.status); }
  const data = shape(await r.json(), env("LEAVE_OUT").split(",").filter(Boolean));
  kept = { at: Date.now(), data };
  return data;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: HEAD });
  if (req.method !== "POST") return say(405, { error: "Not allowed" });
  try {
    if (!(await allowed(req))) return say(401, { error: "Please sign in" });
  } catch (e) { console.error(String(e)); return say(503, { error: "Sign-in could not be checked" }); }
  try { return say(200, await readTrello()); }
  catch (e) { console.error(String(e)); return say(502, { error: "Trello could not be read" }); }
});
