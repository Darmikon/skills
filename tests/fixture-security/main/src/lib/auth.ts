import type { IncomingMessage } from "node:http";
import { sessions, users, type IUser } from "./store.ts";

export function currentUser(req: IncomingMessage): IUser | null {
  const token = req.headers.authorization?.replace(/^Bearer /, "");
  const session = token ? sessions.get(token) : undefined;
  if (!session || session.expiresAt < Date.now()) return null;
  return users.get(session.userId) ?? null;
}
