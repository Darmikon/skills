export type Role = "member" | "admin";
export interface IUser { id: string; teamId: string; role: Role; passwordHash: string }
export interface IInvoice { id: string; teamId: string; amountCents: number; paid: boolean }

export const users = new Map<string, IUser>();
export const invoices = new Map<string, IInvoice>();
export const sessions = new Map<string, { userId: string; expiresAt: number }>();
export const resetTokens = new Map<string, { userId: string; expiresAt: number }>();
