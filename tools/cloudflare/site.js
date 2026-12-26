// [designed: owner, 2026-12-24 and 2026-12-25, #1130; T399] The web app's Worker (tools/deploy_web.py). Cloudflare serves the app's files itself; a request for
// anything else comes here. GOAL.DAT is in the owner's private bucket, where the owner put it: it is in no build, repository or release (CLAUDE.md rule 14).
export default {
  async fetch(request, env) {
    if (new URL(request.url).pathname === "/GOAL.DAT" && request.method === "GET") {
      const file = await env.DATA.get("GOAL.DAT");
      if (file) return new Response(file.body, { headers: { "Content-Type": "application/octet-stream", "Cache-Control": "no-cache", "ETag": file.httpEtag } });
    }
    return new Response("Not found", { status: 404, headers: { "Content-Type": "text/plain" } });
  },
};
