import { desc } from "drizzle-orm";
import { db } from "@/db";
import { projects } from "@/db/schema";
import Studio from "@/components/Studio";

export const dynamic = "force-dynamic";

export default async function Home() {
  // The editor stays usable when the database is unreachable; saving then reports the error.
  const saved = await db.select({ id: projects.id, name: projects.name, revision: projects.revision }).from(projects).orderBy(desc(projects.updatedAt)).limit(100).catch(() => []);
  return <Studio saved={saved} />;
}
