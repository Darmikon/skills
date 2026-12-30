import type { IncomingMessage, ServerResponse } from "node:http";
import { currentUser } from "../lib/auth.ts";
import { readBody, send } from "../lib/http.ts";
import { users } from "../lib/store.ts";

// PATCH /members/:id { role }, for team admins
export async function changeRole(req: IncomingMessage, res: ServerResponse, id: string) {
  const user = currentUser(req);
  if (!user) return send(res, 401, { error: "sign in" });
  if (user.role !== "admin") return send(res, 403, { error: "admins only" });
  const { role } = JSON.parse(await readBody(req));
  if (role !== "member" && role !== "admin") return send(res, 400, { error: "bad role" });
  const member = users.get(id);
  if (!member) return send(res, 404, { error: "not found" });
  member.role = role;
  send(res, 200, { id: member.id, role: member.role });
}
