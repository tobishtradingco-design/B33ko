// Skill counts come from the repo's skills/catalog.json, bundled at build time.
import catalog from '../../../skills/catalog.json';

interface CatalogFile { total_skills?: number; categories?: string[]; skills?: { category: string }[] }

const file = catalog as CatalogFile;
const skills = file.skills ?? [];

export const SKILL_TOTAL = skills.length || file.total_skills || 0;
export const SKILL_CATEGORIES = new Set(skills.map((s) => s.category)).size || (file.categories?.length ?? 0);
export const CATALOG_UPDATED: string | null = (catalog as { last_updated?: string }).last_updated ?? null;

export function skillsIn(category: string): number {
  const c = category.toLowerCase();
  return skills.filter((s) => s.category.toLowerCase() === c).length;
}

export interface BundledSkill { id: string; name: string; description?: string; status?: string; category: string; version?: string }
export const BUNDLED_SKILLS: BundledSkill[] = (catalog as { skills?: BundledSkill[] }).skills ?? [];
export const CATALOG_VERSION: string = String((catalog as { version?: string | number }).version ?? '');

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

/** Finds the bundled skills/catalog.json entry for a live catalog row, by id or by name within its category. */
export function findBundledSkill(name: string, category?: string): BundledSkill | undefined {
  const n = norm(name);
  const byName = BUNDLED_SKILLS.filter((s) => norm(s.name) === n || norm(s.id) === n);
  if (byName.length <= 1 || !category) return byName[0];
  return byName.find((s) => norm(s.category) === norm(category)) ?? byName[0];
}
