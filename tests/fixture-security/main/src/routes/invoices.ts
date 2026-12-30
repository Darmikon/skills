import type { IncomingMessage, ServerResponse } from "node:http";
import { currentUser } from "../lib/auth.ts";
import { send } from "../lib/http.ts";
import { invoices } from "../lib/store.ts";

// GET /invoices/:id
export function getInvoice(req: IncomingMessage, res: ServerResponse, id: string) {
  const user = currentUser(req);
  if (!user) return send(res, 401, { error: "sign in" });
  const invoice = invoices.get(id);
  if (!invoice || invoice.teamId !== user.teamId) return send(res, 404, { error: "not found" });
  send(res, 200, invoice);
}
