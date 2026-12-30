import { scryptSync, randomBytes } from "node:crypto";
import type { IncomingMessage, ServerResponse } from "node:http";
import { readBody, send } from "../lib/http.ts";
import { resetTokens, users } from "../lib/store.ts";

function hash(password: string): string {
  const salt = randomBytes(16);
  return `${salt.toString("hex")}:${scryptSync(password, salt, 64).toString("hex")}`;
}

// POST /password/reset { token, password }
export async function resetPassword(req: IncomingMessage, res: ServerResponse) {
  const { token, password } = JSON.parse(await readBody(req));
  const entry = resetTokens.get(String(token));
  if (!entry || entry.expiresAt < Date.now()) return send(res, 400, { error: "link expired" });
  const user = users.get(entry.userId);
  if (!user) return send(res, 400, { error: "link expired" });
  if (String(password).length < 12) return send(res, 400, { error: "password too short" });
  user.passwordHash = hash(String(password));
  send(res, 200, { ok: true });
}
