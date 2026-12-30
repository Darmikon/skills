import { createServer } from "node:http";
import { handleOrders } from "./routes/orders.ts";
import { getInvoice } from "./routes/invoices.ts";
import { resetPassword } from "./routes/password.ts";

const port = Number(process.env.PORT ?? 3000);

createServer((req, res) => {
  const [, first, second] = (req.url ?? "").split("?")[0].split("/");
  if (first === "orders") return handleOrders(req, res);
  if (first === "invoices" && second) return getInvoice(req, res, second);
  if (first === "password" && second === "reset") return void resetPassword(req, res);
  res.writeHead(404).end();
}).listen(port);
