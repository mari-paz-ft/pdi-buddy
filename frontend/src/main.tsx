import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import { api, type User } from "./api";
import AssessmentPage from "./Assessment";
import { Dashboard, Mine, Team } from "./People";
import Rubrics from "./Rubrics";
import { Field, Problem, useAction } from "./ui";
import "./style.css";

function Login({ enter }: { enter: (u: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run } = useAction();
  return (
    <main className="login">
      <h1>PDI Buddy</h1>
      <p>Entenda onde você está no seu cargo e o que desenvolver a seguir.</p>
      <form onSubmit={(e) => { e.preventDefault(); run(async () => {
        const r = await api<{ token: string; user: User }>("/login", "POST", { email, password });
        localStorage.setItem("token", r.token); enter(r.user);
      }); }}>
        <Field label="E-mail"><input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Senha"><input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <Problem text={error} /><button disabled={busy}>Entrar</button>
      </form>
    </main>
  );
}

function App() {
  const [me, setMe] = useState<User | null>();
  useEffect(() => {
    if (!localStorage.getItem("token")) return setMe(null);
    api<User>("/me").then(setMe, () => setMe(null));
  }, []);
  if (me === undefined) return null;
  if (!me) return <Login enter={setMe} />;
  const lead = me.role !== "colaborador";
  return (
    <>
      <nav aria-label="Principal"><strong>PDI Buddy</strong>
        <NavLink to="/" end>{me.role === "rh" ? "Painel" : me.role === "gestor" ? "Time" : "Meu PDI"}</NavLink>
        {lead && <NavLink to="/rubricas">Rubricas</NavLink>}
        {lead && me.level && <NavLink to="/meu">Meu PDI</NavLink>}
        <span className="who">{me.name}</span>
        <button className="quiet" onClick={() => { localStorage.removeItem("token"); history.replaceState(null, "", "/"); setMe(null); }}>Sair</button></nav>
      <main>
        <Routes>
          <Route path="/" element={me.role === "rh" ? <Dashboard /> : me.role === "gestor" ? <Team /> : <Mine me={me} />} />
          <Route path="/meu" element={<Mine me={me} />} />
          <Route path="/avaliacoes/:id" element={<AssessmentPage />} />
          {lead && <Route path="/rubricas" element={<Rubrics me={me} />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>);
