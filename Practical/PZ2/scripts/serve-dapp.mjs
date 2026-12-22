import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { JsonRpcProvider, Interface } from "ethers";
import { createIndexer } from "../dapp/indexer.js";

const root = new URL("../dapp/", import.meta.url);

const deployment = JSON.parse(
  await readFile(new URL("deployments/31337.json", root), "utf8")
);

const provider = new JsonRpcProvider("http://127.0.0.1:8545");

const indexer = createIndexer(provider, deployment, Interface);

const allowed = new Set([
  "/index.html",
  "/style.css",
  "/app.js",
  "/indexer.js",
  "/vendor/ethers.min.js",
  "/deployments/31337.json",
  "/deployments/11155111.json"
]);

createServer(async (req, res) => {
  try {
    const url = new URL(req.url || "/", "http://localhost");

    if (url.pathname === "/api/events") {
      const report = await indexer.sync();
      res.setHeader("Content-Type", "application/json");
      res.end(JSON.stringify(report));
      return;
    }

    const path = url.pathname === "/" ? "/index.html" : url.pathname;

    if (!allowed.has(path)) {
      res.writeHead(404).end("Not found");
      return;
    }

    const data = await readFile(new URL("." + path, root));

    const type = path.endsWith(".html")
      ? "text/html"
      : path.endsWith(".css")
      ? "text/css"
      : path.endsWith(".json")
      ? "application/json"
      : "text/javascript";

    res.setHeader("Content-Type", type + "; charset=utf-8");
    res.end(data);
  } catch {
    res.writeHead(500).end("Service unavailable");
  }
}).listen(8080, "127.0.0.1", () => {
  console.log("dApp: http://localhost:8080");
  console.log("Indexer: http://localhost:8080/api/events");
});
