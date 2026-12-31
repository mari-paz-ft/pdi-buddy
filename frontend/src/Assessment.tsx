import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { api, type Assessment, type Idea } from "./api";
import { Field, num, planState, Problem, Signal, STATUS, useAction, useLoad } from "./ui";

const SCALE = ["Nunca", "Raramente", "Às vezes", "Quase sempre", "Sempre"];

export default function AssessmentPage() {
  const { id } = useParams();
  const { data: a, setData, error } = useLoad<Assessment>(`/assessments/${id}`);
  if (!a) return error ? <Problem text={error} /> : <p>Carregando…</p>;
  return (
    <>
      <header className="page-head">
        <h1>{a.status === "concluida" ? "PDI" : "Avaliação"} de {a.user.name}</h1>
        <p>{a.level}. {planState(a)}.</p>
      </header>
      {a.can_answer ? <Answer a={a} done={setData} /> : a.status === "concluida" ? <Plan a={a} update={setData} /> : (
        <section className="panel"><h2>{STATUS[a.status]}</h2>
          <p>O PDI com o semáforo aparece aqui quando as duas avaliações terminarem.</p></section>
      )}
      <Comments a={a} update={setData} />
    </>
  );
}

function Answer({ a, done }: { a: Assessment; done: (a: Assessment) => void }) {
  const [scores, setScores] = useState<Record<number, number>>({});
  const { busy, error, run } = useAction();
  const answered = Object.keys(scores).length;
  const groups = [...new Set(a.items.map((i) => i.competency))];
  const submit = (e: FormEvent) => {
    e.preventDefault();
    run(async () => { done(await api<Assessment>(`/assessments/${a.id}/answers`, "POST", { scores })); scrollTo(0, 0); });
  };
  return (
    <form onSubmit={submit}>
      <p>{a.status === "gestor"
        ? "Avalie com base no que você observou. A autoavaliação aparece depois do envio, para não influenciar suas notas."
        : "Responda pensando nos últimos meses. As notas do gestor aparecem quando as duas avaliações terminarem."}</p>
      {groups.map((g) => {
        const items = a.items.filter((i) => i.competency === g);
        return (
          <section className="panel" key={g}>
            <h2>{g}</h2>
            <p className="muted">Esperado para {a.level}: {items[0].rubric}</p>
            {items.map((i) => (
              <fieldset key={i.id}>
                <legend>{i.question}</legend>
                <div className="scale">
                  {SCALE.map((label, n) => (
                    <label key={n}>
                      <input type="radio" name={`q${i.id}`} required checked={scores[i.id] === n + 1}
                        onChange={() => setScores({ ...scores, [i.id]: n + 1 })} />
                      <span><b>{n + 1}</b>{label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            ))}
          </section>
        );
      })}
      <Problem text={error} />
      <div className="row"><button disabled={busy}>Enviar avaliação</button>
        <span className="muted">{answered} de {a.items.length} respondidas. Depois de enviar, não dá para alterar.</span></div>
    </form>
  );
}

function Plan({ a, update }: { a: Assessment; update: (a: Assessment) => void }) {
  const below = a.summary.filter((s) => s.light !== "verde").length;
  const action = useAction();
  return (
    <>
      <p className="lead">{below
        ? `${below} de ${a.summary.length} competências ainda não atingem o mínimo esperado. Comece por elas.`
        : a.next_level ? `Todas as competências atendem ao esperado. O foco agora é chegar a ${a.next_level}.`
          : "Todas as competências atendem ao esperado no nível mais alto deste cargo."}</p>
      <section className="skills" aria-label="Semáforo de competências">
        {a.summary.map((s) => (
          <article className={`skill ${s.light}`} key={s.competency}>
            <div className="skill-head"><h2>{s.competency}</h2><Signal light={s.light} /></div>
            <div className="meter" role="img" aria-label={`Nota ${num(s.score)}, mínimo esperado ${num(s.min_score)}, de 1 a 5`}>
              <div className="fill" style={{ width: `${((s.score - 1) / 4) * 100}%` }} />
              <div className="mark" style={{ left: `${((s.min_score - 1) / 4) * 100}%` }} />
            </div>
            <p className="scores"><b>{num(s.score)}</b> de 5, mínimo {num(s.min_score)}. Autoavaliação {num(s.self_score)}, gestor {num(s.manager_score)}.</p>
            {s.divergent && <p className="note">As duas avaliações estão distantes. Vale conversar sobre exemplos concretos.</p>}
            <h3>{s.target === "minimo_esperado" ? "Para atingir o mínimo esperado" : s.next_rubric ? `Para chegar a ${a.next_level}` : "Para manter"}</h3>
            <p>{s.focus}</p>
          </article>
        ))}
      </section>
      <section>
        <div className="row spread"><h2>Metas e ações</h2>
          {a.can_approve && <button disabled={action.busy} onClick={() => action.run(async () => update(await api(`/assessments/${a.id}/approve`, "POST")))}>Aprovar PDI</button>}
        </div>
        <Problem text={action.error} />
        {!a.goals.length && <p className="muted">Nenhuma meta ainda.{a.can_edit && " Escreva a primeira ou peça sugestões abaixo."}</p>}
        {a.goals.map((g) => (
          <article className="panel" key={g.id}>
            <div className="row spread"><div><p className="muted">{g.competency}</p><h3>{g.title}</h3></div>
              {a.can_edit && <button className="quiet" disabled={action.busy} aria-label={`Remover meta: ${g.title}`}
                onClick={() => action.run(async () => update(await api(`/goals/${g.id}`, "DELETE")))}>Remover</button>}</div>
            <ul className="actions">
              {g.actions.map((x) => (
                <li key={x.id}><label>
                  <input type="checkbox" checked={x.done} disabled={!a.can_edit || action.busy}
                    onChange={() => action.run(async () => update(await api(`/actions/${x.id}`, "PATCH", { done: !x.done })))} />
                  <span>{x.title}{x.due_date && <small> até {x.due_date.split("-").reverse().join("/")}</small>}</span>
                </label></li>
              ))}
            </ul>
          </article>
        ))}
        {a.can_edit && <GoalForms a={a} update={update} />}
      </section>
    </>
  );
}

function GoalForms({ a, update }: { a: Assessment; update: (a: Assessment) => void }) {
  const [objective, setObjective] = useState("");
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [source, setSource] = useState("");
  const blank = { competency: a.summary[0].competency, title: "", actions: "", due: "" };
  const [form, setForm] = useState(blank);
  const { busy, error, run } = useAction();
  const add = async (competency: string, title: string, actions: string[], due: string) =>
    update(await api(`/assessments/${a.id}/goals`, "POST", {
      competency, title, actions: actions.map((t) => t.trim()).filter(Boolean).map((t) => ({ title: t, due_date: due || null })),
    }));
  return (
    <>
      <div className="two">
        <form className="panel" onSubmit={(e) => { e.preventDefault(); run(async () => {
          const r = await api<{ source: string; goals: Idea[] }>(`/assessments/${a.id}/suggestions`, "POST", { objective });
          setIdeas(r.goals); setSource(r.source);
        }); }}>
          <h3>Pedir sugestões</h3>
          <Field label="Objetivo de carreira (opcional)"><textarea rows={3} maxLength={500} value={objective} onChange={(e) => setObjective(e.target.value)} /></Field>
          <button disabled={busy}>{busy ? "Aguarde…" : "Sugerir metas"}</button>
        </form>
        <form className="panel" onSubmit={(e) => { e.preventDefault(); run(async () => {
          await add(form.competency, form.title, form.actions.split("\n"), form.due); setForm(blank);
        }); }}>
          <h3>Escrever meta</h3>
          <Field label="Competência"><select value={form.competency} onChange={(e) => setForm({ ...form, competency: e.target.value })}>
            {a.summary.map((s) => <option key={s.competency}>{s.competency}</option>)}</select></Field>
          <Field label="Meta"><input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          <Field label="Ações, uma por linha"><textarea required rows={3} value={form.actions} onChange={(e) => setForm({ ...form, actions: e.target.value })} /></Field>
          <Field label="Prazo (opcional)"><input type="date" value={form.due} onChange={(e) => setForm({ ...form, due: e.target.value })} /></Field>
          <button disabled={busy}>Adicionar meta</button>
        </form>
      </div>
      <Problem text={error} />
      {ideas.length > 0 && <p className="muted">{source === "ia" ? "Sugestões geradas por IA. Revise antes de adicionar." : "Sugestões de um modelo pronto, sem IA. Ajuste ao seu contexto."}</p>}
      {ideas.map((i) => (
        <article className="panel idea" key={i.competency + i.title}>
          <p className="muted">{i.competency}</p><h3>{i.title}</h3>
          <ul>{i.actions.map((t) => <li key={t}>{t}</li>)}</ul>
          <button className="secondary" disabled={busy} onClick={() => run(async () => { await add(i.competency, i.title, i.actions, ""); setIdeas(ideas.filter((x) => x !== i)); })}>Adicionar ao PDI</button>
        </article>
      ))}
    </>
  );
}

function Comments({ a, update }: { a: Assessment; update: (a: Assessment) => void }) {
  const [text, setText] = useState("");
  const { busy, error, run } = useAction();
  return (
    <section>
      <h2>Comentários</h2>
      {a.comments.map((c) => <p className="comment" key={c.id}><b>{c.author}</b> <small>{new Date(c.created_at + "Z").toLocaleDateString("pt-BR")}</small><br />{c.text}</p>)}
      <form onSubmit={(e) => { e.preventDefault(); run(async () => { update(await api(`/assessments/${a.id}/comments`, "POST", { text })); setText(""); }); }}>
        <Field label="Novo comentário"><textarea required rows={2} value={text} onChange={(e) => setText(e.target.value)} /></Field>
        <Problem text={error} />
        <button className="secondary" disabled={busy}>Comentar</button>
      </form>
    </section>
  );
}
