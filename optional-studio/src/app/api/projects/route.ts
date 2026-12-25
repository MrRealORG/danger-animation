import { desc } from "drizzle-orm";
import { db } from "@/db";
import { projects, revisions } from "@/db/schema";
import { readInput } from "@/lib/validate";

export const dynamic = "force-dynamic";

export async function GET() {
  const rows = await db.select({ id: projects.id, name: projects.name, revision: projects.revision, updatedAt: projects.updatedAt }).from(projects).orderBy(desc(projects.updatedAt)).limit(100);
  return Response.json(rows);
}

export async function POST(req: Request) {
  const v = await readInput(req);
  if (typeof v === "string") return Response.json({ error: v }, { status: 400 });
  const row = await db.transaction(async (tx) => {
    const [p] = await tx.insert(projects).values(v).returning();
    await tx.insert(revisions).values({ projectId: p.id, revision: 1, source: v.source });
    return p;
  });
  return Response.json(row, { status: 201 });
}
