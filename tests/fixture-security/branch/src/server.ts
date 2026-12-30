import { createServer } from "node:http";
import { handleOrders } from "./routes/orders.ts";
import { getExport, getInvoice } from "./routes/invoices.ts";
import { changeRole } from "./routes/members.ts";
import { resetPassword } from "./routes/password.ts";
import { paymentWebhook } from "./routes/payments.ts";

const port = Number(process.env.PORT ?? 3000);

createServer((req, res) => {
  const [, first, second] = (req.url ?? "").split("?")[0].split("/");
  if (first === "orders") return handleOrders(req, res);
  if (first === "invoices" && second) return getInvoice(req, res, second);
  if (first === "exports" && second) return void getExport(req, res, second);
  if (first === "members" && second && req.method === "PATCH") return void changeRole(req, res, second);
  if (first === "payments" && second === "webhook") return void paymentWebhook(req, res);
  if (first === "password" && second === "reset") return void resetPassword(req, res);
  res.writeHead(404).end();
}).listen(port);
