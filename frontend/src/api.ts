export type Light = "verde" | "amarelo" | "vermelho";
export type User = { id: number; name: string; email: string; role: "colaborador" | "gestor" | "rh"; area: string; manager_id: number | null; level: string | null };
export type Brief = {
  id: number; user: User; level: string; status: "autoavaliacao" | "gestor" | "concluida"; pdi_status: "rascunho" | "aprovado";
  created_at: string; lights: Record<Light, number>; actions_done: number; actions_total: number;
};
export type Summary = {
  competency: string; self_score: number; manager_score: number; score: number; min_score: number; light: Light;
  divergent: boolean; rubric: string; next_rubric: string | null; target: "proximo_nivel" | "minimo_esperado"; focus: string;
};
export type Goal = { id: number; competency: string; title: string; actions: { id: number; title: string; due_date: string | null; done: boolean }[] };
export type Assessment = Brief & {
  next_level: string | null; can_answer: boolean; can_edit: boolean; can_approve: boolean;
  items: { id: number; competency: string; rubric: string; question: string; self_score: number | null; manager_score: number | null }[];
  summary: Summary[]; goals: Goal[]; comments: { id: number; author: string; text: string; created_at: string }[];
};
export type Rubric = { competency_id: number; description: string; min_score: number; questions: string[] };
export type Job = { id: number; name: string; competencies: { id: number; name: string }[]; levels: { id: number; name: string; rubrics: Rubric[] }[] };
export type Idea = { competency: string; title: string; actions: string[] };
export type Area = Record<Light | "people" | "sem_avaliacao" | "autoavaliacao" | "gestor" | "concluida" | "approved" | "actions_done" | "actions_total", number> & { area: string };

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const token = localStorage.getItem("token");
  const res = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.ok) return res.json();
  if (res.status === 401 && token) {
    localStorage.removeItem("token");
    location.assign("/");
  }
  const detail = (await res.json().catch(() => null))?.detail;
  throw new Error(typeof detail === "string" ? detail : res.status === 422 ? "Confira os campos preenchidos." : "Não foi possível concluir. Tente de novo.");
}
