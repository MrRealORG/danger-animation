import { desc, eq, sql } from "drizzle-orm";
import { db } from "@/db";
import { projects, revisions } from "@/db/schema";
import { readId, readInput } from "@/lib/validate";

export const dynamic = "force-dynamic";
type Ctx = { params: Promise<{ id: string }> };
const missing = () => Response.json({ error: "Project not found" }, { status: 404 });

export async function GET(_: Request, { params }: Ctx) {
  const id = readId((await params).id);
  if (id === null) return missing();
  const [p] = await db.select().from(projects).where(eq(projects.id, id));
  if (!p) return missing();
  const history = await db.select({ revision: revisions.revision, source: revisions.source, createdAt: revisions.createdAt }).from(revisions).where(eq(revisions.projectId, id)).orderBy(desc(revisions.revision)).limit(30);
  return Response.json({ ...p, history });
}

export async function PUT(req: Request, { params }: Ctx) {
  const id = readId((await params).id);
  if (id === null) return missing();
  const v = await readInput(req);
  if (typeof v === "string") return Response.json({ error: v }, { status: 400 });
  const row = await db.transaction(async (tx) => {
    const [p] = await tx.update(projects).set({ ...v, revision: sql`${projects.revision} + 1`, updatedAt: new Date() }).where(eq(projects.id, id)).returning();
    if (p) await tx.insert(revisions).values({ projectId: id, revision: p.revision, source: v.source });
    return p;
  });
  return row ? Response.json(row) : missing();
}

export async function DELETE(_: Request, { params }: Ctx) {
  const id = readId((await params).id);
  if (id === null) return missing();
  const [p] = await db.delete(projects).where(eq(projects.id, id)).returning({ id: projects.id });
  return p ? Response.json({ ok: true }) : missing();
}
