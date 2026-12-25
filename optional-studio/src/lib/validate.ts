export type ProjectInput = { name: string; source: string };
export async function readInput(req: Request): Promise<ProjectInput | string> {
  let b: unknown; try { b = await req.json(); } catch { return "Send JSON with name and source"; }
  const { name, source } = (b ?? {}) as Record<string, unknown>;
  if (typeof name !== "string" || !name.trim() || name.length > 120) return "Name must be 1 to 120 characters";
  if (typeof source !== "string" || !source.trim() || source.length > 200_000) return "Directions must be 1 to 200,000 characters";
  return { name: name.trim(), source };
}
export const readId = (v: string) => (/^\d{1,9}$/.test(v) ? Number(v) : null);
