import { useState } from "react";
import { api, type Job, type User } from "./api";
import { Field, Problem, useAction, useLoad } from "./ui";

export default function Rubrics({ me }: { me: User }) {
  const { data: jobs, error, reload } = useLoad<Job[]>("/jobs");
  const [jobId, setJobId] = useState(0);
  const [levelId, setLevelId] = useState(0);
  const [name, setName] = useState("");
  const [newJob, setNewJob] = useState({ name: "", levels: "Júnior, Pleno, Sênior" });
  const action = useAction();
  if (!jobs) return error ? <Problem text={error} /> : <p>Carregando…</p>;
  const job = jobs.find((j) => j.id === jobId) ?? jobs[0];
  const level = job?.levels.find((l) => l.id === levelId) ?? job?.levels[0];
  return (
    <>
      <header className="page-head"><h1>Rubricas</h1>
        <p>Defina o que se espera em cada senioridade. As mudanças valem para as próximas avaliações.</p></header>
      {!job && <p>Nenhum cargo disponível ainda.</p>}
      {job && level && (
        <>
          <div className="row">
            <Field label="Cargo"><select value={job.id} onChange={(e) => setJobId(+e.target.value)}>{jobs.map((j) => <option key={j.id} value={j.id}>{j.name}</option>)}</select></Field>
            <Field label="Senioridade"><select value={level.id} onChange={(e) => setLevelId(+e.target.value)}>{job.levels.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}</select></Field>
          </div>
          {job.competencies.map((c) => <Editor key={`${level.id}-${c.id}`} levelId={level.id} competency={c}
            rubric={level.rubrics.find((r) => r.competency_id === c.id)} saved={reload} />)}
          <form className="panel" onSubmit={(e) => { e.preventDefault(); action.run(async () => { await api(`/jobs/${job.id}/competencies`, "POST", { name }); setName(""); reload(); }); }}>
            <Field label={`Nova competência em ${job.name}`}><input required value={name} onChange={(e) => setName(e.target.value)} /></Field>
            <button className="secondary" disabled={action.busy}>Adicionar competência</button>
          </form>
        </>
      )}
      {me.role === "rh" && (
        <form className="panel" onSubmit={(e) => { e.preventDefault(); action.run(async () => {
          const j = await api<Job>("/jobs", "POST", { name: newJob.name, levels: newJob.levels.split(",").map((s) => s.trim()).filter(Boolean) });
          setNewJob({ ...newJob, name: "" }); setJobId(j.id); reload();
        }); }}>
          <h2>Novo cargo</h2>
          <Field label="Nome do cargo"><input required value={newJob.name} onChange={(e) => setNewJob({ ...newJob, name: e.target.value })} /></Field>
          <Field label="Senioridades, da menor para a maior, separadas por vírgula"><input required value={newJob.levels} onChange={(e) => setNewJob({ ...newJob, levels: e.target.value })} /></Field>
          <button className="secondary" disabled={action.busy}>Criar cargo</button>
        </form>
      )}
      <Problem text={action.error} />
    </>
  );
}

function Editor({ levelId, competency, rubric, saved }: { levelId: number; competency: { id: number; name: string }; rubric?: Job["levels"][0]["rubrics"][0]; saved: () => void }) {
  const [description, setDescription] = useState(rubric?.description ?? "");
  const [min, setMin] = useState(rubric?.min_score ?? 3.5);
  const [questions, setQuestions] = useState(rubric?.questions.join("\n") ?? "");
  const [note, setNote] = useState("");
  const { busy, error, run } = useAction();
  const url = `/levels/${levelId}/rubrics/${competency.id}`;
  return (
    <form className="panel" onChange={() => setNote("")} onSubmit={(e) => { e.preventDefault(); run(async () => {
      await api(url, "PUT", { description, min_score: min, questions: questions.split("\n").map((q) => q.trim()).filter(Boolean) });
      setNote("Rubrica salva."); saved();
    }); }}>
      <h2>{competency.name}</h2>
      <Field label="O que se espera"><textarea required rows={3} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
      <Field label="Questões da avaliação, uma por linha"><textarea required rows={4} value={questions} onChange={(e) => setQuestions(e.target.value)} /></Field>
      <Field label="Nota mínima esperada (1 a 5)"><input className="short" type="number" min={1} max={5} step={0.1} required value={min} onChange={(e) => setMin(+e.target.value)} /></Field>
      <Problem text={error} />
      <div className="row"><button disabled={busy}>Salvar</button>
        <button type="button" className="secondary" disabled={busy || !description.trim()} onClick={() => run(async () => {
          const r = await api<{ source: string; questions: string[] }>(`${url}/questions`, "POST", { description });
          setQuestions(r.questions.join("\n"));
          setNote(r.source === "ia" ? "Questões geradas por IA. Revise e salve." : "Questões montadas a partir do texto, sem IA. Revise e salve.");
        })}>Transformar em questões</button>
        <span className="muted" role="status">{note}</span></div>
    </form>
  );
}
