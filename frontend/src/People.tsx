import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type Area, type Brief, type Job, type User } from "./api";
import { Field, LightCount, planState, Problem, useAction, useLoad } from "./ui";

export function Mine({ me }: { me: User }) {
  const { data, error } = useLoad<Brief[]>("/assessments");
  const mine = data?.filter((a) => a.user.id === me.id);
  return (
    <>
      <header className="page-head"><h1>Meu desenvolvimento</h1><p>{me.level ?? "Seu cargo ainda não foi definido."}</p></header>
      <Problem text={error} />
      {mine?.length === 0 && <p>Nenhuma avaliação aberta. Seu gestor ou o RH inicia a primeira.</p>}
      {mine?.map((a) => (
        <Link className="panel link" to={`/avaliacoes/${a.id}`} key={a.id}>
          <h2>{a.status === "autoavaliacao" ? "Fazer autoavaliação" : a.status === "gestor" ? "Avaliação enviada" : "Ver meu PDI"}</h2>
          <p>{a.level}. {planState(a)}.</p>{a.status === "concluida" && <LightCount lights={a.lights} />}
        </Link>
      ))}
    </>
  );
}

function PeopleTable({ people, latest, started }: { people: User[]; latest: Map<number, Brief>; started: () => void }) {
  const { busy, error, run } = useAction();
  return (
    <>
      <Problem text={error} />
      <div className="scroll"><table>
        <thead><tr><th>Pessoa</th><th>Cargo</th><th>Situação</th><th>Semáforo</th><th>Ações concluídas</th><th><span className="sr">Opções</span></th></tr></thead>
        <tbody>{people.map((p) => {
          const a = latest.get(p.id);
          return (
            <tr key={p.id}><td><b>{p.name}</b><br /><small>{p.area}</small></td><td>{p.level ?? "Não definido"}</td>
              <td>{a ? planState(a) : "Sem avaliação"}</td><td>{a?.status === "concluida" ? <LightCount lights={a.lights} /> : "–"}</td>
              <td>{a?.actions_total ? `${a.actions_done} de ${a.actions_total}` : "–"}</td>
              <td className="options">{a && <Link to={`/avaliacoes/${a.id}`}>Abrir</Link>}
                {(!a || a.status === "concluida") && <button className="quiet" disabled={busy} onClick={() => run(async () => { await api("/assessments", "POST", { user_id: p.id }); started(); })}>Nova avaliação</button>}</td></tr>
          );
        })}</tbody>
      </table></div>
    </>
  );
}

const byUser = (list: Brief[]) => new Map([...list].sort((a, b) => a.id - b.id).map((a) => [a.user.id, a]));

export function Team() {
  const people = useLoad<User[]>("/users");
  const list = useLoad<Brief[]>("/assessments");
  const waiting = list.data?.filter((a) => a.status === "gestor").length ?? 0;
  return (
    <>
      <header className="page-head"><h1>Meu time</h1><p>{waiting ? `${waiting} ${waiting === 1 ? "avaliação espera" : "avaliações esperam"} por você.` : "Nenhuma avaliação esperando por você."}</p></header>
      <Problem text={people.error || list.error} />
      {people.data && list.data && <PeopleTable people={people.data} latest={byUser(list.data)} started={list.reload} />}
    </>
  );
}

export function Dashboard() {
  const dash = useLoad<{ areas: Area[]; people: Brief[] }>("/dashboard");
  const users = useLoad<User[]>("/users");
  return (
    <>
      <header className="page-head"><h1>Painel do RH</h1><p>Andamento da avaliação mais recente de cada pessoa.</p></header>
      <Problem text={dash.error || users.error} />
      {dash.data && (
        <div className="scroll"><table>
          <caption>Por área</caption>
          <thead><tr><th>Área</th><th>Pessoas</th><th>Sem avaliação</th><th>Autoavaliação</th><th>Com o gestor</th><th>Concluídas</th><th>PDIs aprovados</th><th>Competências</th><th>Ações concluídas</th></tr></thead>
          <tbody>{dash.data.areas.map((r) => (
            <tr key={r.area}><td><b>{r.area}</b></td><td>{r.people}</td><td>{r.sem_avaliacao}</td><td>{r.autoavaliacao}</td><td>{r.gestor}</td><td>{r.concluida}</td><td>{r.approved}</td>
              <td><LightCount lights={r} /></td><td>{r.actions_total ? `${r.actions_done} de ${r.actions_total}` : "–"}</td></tr>
          ))}</tbody>
        </table></div>
      )}
      <h2>Por colaborador</h2>
      {dash.data && users.data && <PeopleTable people={users.data.filter((u) => u.role === "colaborador")} latest={byUser(dash.data.people)} started={dash.reload} />}
      {users.data && <NewPerson managers={users.data.filter((u) => u.role === "gestor")} created={() => { users.reload(); dash.reload(); }} />}
    </>
  );
}

function NewPerson({ managers, created }: { managers: User[]; created: () => void }) {
  const jobs = useLoad<Job[]>("/jobs");
  const blank = { name: "", email: "", password: "", role: "colaborador", area: "", manager_id: "", level_id: "" };
  const [f, setF] = useState(blank);
  const { busy, error, run } = useAction();
  const set = (k: keyof typeof blank) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <form className="panel" onSubmit={(e) => { e.preventDefault(); run(async () => {
      await api("/users", "POST", { ...f, manager_id: +f.manager_id || null, level_id: +f.level_id || null }); setF(blank); created();
    }); }}>
      <h2>Cadastrar pessoa</h2>
      <div className="grid">
        <Field label="Nome"><input required value={f.name} onChange={set("name")} /></Field>
        <Field label="E-mail"><input required type="email" value={f.email} onChange={set("email")} /></Field>
        <Field label="Senha inicial (mínimo 8 caracteres)"><input required minLength={8} type="password" autoComplete="new-password" value={f.password} onChange={set("password")} /></Field>
        <Field label="Área"><input required value={f.area} onChange={set("area")} /></Field>
        <Field label="Perfil"><select value={f.role} onChange={set("role")}><option value="colaborador">Colaborador</option><option value="gestor">Gestor</option><option value="rh">RH</option></select></Field>
        <Field label="Gestor"><select value={f.manager_id} onChange={set("manager_id")}><option value="">Nenhum</option>{managers.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></Field>
        <Field label="Cargo e senioridade"><select value={f.level_id} onChange={set("level_id")}><option value="">Não definido</option>{jobs.data?.flatMap((j) => j.levels.map((l) => <option key={l.id} value={l.id}>{j.name} · {l.name}</option>))}</select></Field>
      </div>
      <Problem text={error} /><button disabled={busy}>Cadastrar</button>
    </form>
  );
}
