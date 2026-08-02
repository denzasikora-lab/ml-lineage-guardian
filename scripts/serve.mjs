import { createReadStream } from "node:fs";
import { access } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";

const root = join(process.cwd(), "site");
const port = Number(process.env.PORT || 4173);
const types = { ".css": "text/css", ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml" };

const server = createServer(async (req, res) => {
  const requested = new URL(req.url || "/", `http://${req.headers.host}`).pathname;
  const file = normalize(join(root, requested === "/" ? "index.html" : requested));
  if (!file.startsWith(root)) return res.writeHead(403).end("Forbidden");
  try {
    await access(file);
    res.writeHead(200, { "Content-Type": types[extname(file)] || "application/octet-stream", "Cache-Control": "no-store" });
    createReadStream(file).pipe(res);
  } catch {
    res.writeHead(404, { "Content-Type": "text/plain" }).end("Not found");
  }
});

server.listen(port, () => console.log(`ML Lineage Guardian: http://localhost:${port}`));
