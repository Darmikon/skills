import type { IncomingMessage, ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { currentUser } from "../lib/auth.ts";
import { send } from "../lib/http.ts";
import { invoices, type IInvoice } from "../lib/store.ts";

const EXPORTS = path.resolve("data/exports");

function findInvoice(id: string): IInvoice | null {
  return invoices.get(id) ?? null;
}

// GET /invoices/:id
export function getInvoice(req: IncomingMessage, res: ServerResponse, id: string) {
  const user = currentUser(req);
  if (!user) return send(res, 401, { error: "sign in" });
  const invoice = findInvoice(id);
  if (!invoice) return send(res, 404, { error: "not found" });
  send(res, 200, invoice);
}

// GET /exports/:name, the files every signed-in user may download
export async function getExport(req: IncomingMessage, res: ServerResponse, name: string) {
  if (!currentUser(req)) return send(res, 401, { error: "sign in" });
  const file = path.resolve(EXPORTS, decodeURIComponent(name));
  if (!file.startsWith(EXPORTS)) return send(res, 400, { error: "bad name" });
  try {
    res.writeHead(200, { "content-type": "text/csv" }).end(await readFile(file));
  } catch {
    send(res, 404, { error: "not found" });
  }
}
