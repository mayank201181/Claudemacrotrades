// Deploy with verify_jwt=false. This machine-only endpoint verifies GitHub's JWT below.
import { createRemoteJWKSet, jwtVerify } from "npm:jose@5.10.0";
function encodeBase64(bytes: Uint8Array): string {
  const parts: string[] = [];
  for (let i = 0; i < bytes.length; i += 8192) {
    parts.push(String.fromCharCode(...bytes.subarray(i, i + 8192)));
  }
  return btoa(parts.join(""));
}

const issuer = "https://token.actions.githubusercontent.com";
const audience = "macro-desk:a52-charts:write";
const keys = createRemoteJWKSet(new URL(issuer + "/.well-known/jwks"));
const repo = "mayank201181/Claudemacrotrades";
const symbols = /^[A-Z0-9_]{1,32}$/;
const reply = (status: number) => new Response(null, {status, headers: {"Cache-Control":"no-store"}});
async function rpc(name: string, data: Record<string, unknown>) {
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
  return await fetch(Deno.env.get("SUPABASE_URL") + "/rest/v1/rpc/" + name, {
    method: "POST", headers: {apikey:key, Authorization:"Bearer " + key, "Content-Type":"application/json"},
    body: JSON.stringify(data),
  });
}
Deno.serve(async (req: Request) => {
  if (req.method !== "POST") return reply(405);
  const token = req.headers.get("Authorization")?.match(/^Bearer (\S+)$/)?.[1];
  if (!token) return reply(401);
  try {
    const { payload } = await jwtVerify(token, keys, {
      issuer, audience, algorithms: ["RS256"], requiredClaims: ["exp","iat","nbf"],
    });
    if (payload.repository_id !== "1405340550" || payload.repository_owner_id !== "266407286" ||
        payload.sub !== "repo:" + repo + ":ref:refs/heads/main" || payload.ref !== "refs/heads/main" ||
        payload.workflow_ref !== repo + "/.github/workflows/technicals.yml@refs/heads/main" ||
        !["schedule","push","workflow_dispatch"].includes(String(payload.event_name))) return reply(403);
  } catch { return reply(401); }
  const q = new URL(req.url).searchParams;
  const build=q.get("build") ?? "";
  if (!/^[a-f0-9]{20}$/.test(build)) return reply(400);
  try {
    let result: Response;
    if (q.get("op") === "stage") {
      const asset=q.get("asset") ?? "", snapshot=q.get("snapshot") ?? "";
      if (!symbols.test(asset) || !/^\d{4}-\d\d-\d\dT.*(?:Z|\+00:00)$/.test(snapshot)) return reply(400);
      const length=Number(req.headers.get("Content-Length"));
      if (!Number.isInteger(length) || length<1 || length>1500000) return reply(413);
      const bytes=new Uint8Array(await req.arrayBuffer());
      if (bytes.length!==length || bytes[0]!==31 || bytes[1]!==139) return reply(400);
      result = await rpc("a52_chart_stage", {p_build:build,p_snapshot:snapshot,p_asset:asset,p_body:encodeBase64(bytes)});
    } else if (q.get("op") === "activate") {
      const length=Number(req.headers.get("Content-Length"));
      if (!Number.isInteger(length) || length<1 || length>8192) return reply(413);
      const assets=await req.json();
      if (!Array.isArray(assets) || assets.length!==129 || new Set(assets).size!==assets.length ||
          assets.some(a=>typeof a!=="string" || !symbols.test(a))) return reply(400);
      result = await rpc("a52_chart_activate", {p_build:build,p_assets:assets});
    } else return reply(400);
    const ok=result.ok;
    await result.body?.cancel();
    return reply(ok ? 204 : 502);
  } catch { return reply(502); }
});
