import { createHmac, timingSafeEqual } from "node:crypto";
import type { IncomingMessage, ServerResponse } from "node:http";
import { readBody, send } from "../lib/http.ts";
import { invoices } from "../lib/store.ts";

const SECRET = process.env.PAYMENTS_WEBHOOK_SECRET ?? "";

function validSignature(body: string, signature: string): boolean {
  const expected = createHmac("sha256", SECRET).update(body).digest();
  const given = Buffer.from(signature, "hex");
  return given.length === expected.length && timingSafeEqual(given, expected);
}

// POST /payments/webhook, called by the payment provider
export async function paymentWebhook(req: IncomingMessage, res: ServerResponse) {
  const body = await readBody(req);
  const signature = req.headers["x-signature"];
  if (typeof signature === "string" && !validSignature(body, signature)) {
    return send(res, 401, { error: "bad signature" });
  }
  const event = JSON.parse(body);
  const invoice = invoices.get(String(event.invoiceId));
  if (invoice && event.type === "paid") invoice.paid = true;
  send(res, 200, { ok: true });
}
