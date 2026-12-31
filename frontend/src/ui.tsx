import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, type Brief, type Light } from "./api";

export const STATUS = { autoavaliacao: "Aguardando autoavaliação", gestor: "Aguardando gestor", concluida: "Avaliação concluída" };
const LIGHT: Record<Light, string> = { verde: "Atende ao esperado", amarelo: "Perto do esperado", vermelho: "Abaixo do esperado" };
export const num = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: 2 });

export function useLoad<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const reload = useCallback(() => {
    api<T>(path).then((d) => { setData(d); setError(""); }, (e) => setError(e.message));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, setData, error, reload };
}

/** Executa uma ação, trava o botão e guarda a mensagem de erro. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  return { busy, error, run };
}

export const Problem = ({ text }: { text: string }) => (text ? <p className="problem" role="alert">{text}</p> : null);

export function Signal({ light }: { light: Light }) {
  return (
    <span className={`signal ${light}`}>
      <span className="lamps" aria-hidden="true">
        {(["vermelho", "amarelo", "verde"] as Light[]).map((l) => <i key={l} className={l === light ? "on" : ""} />)}
      </span>
      {LIGHT[light]}
    </span>
  );
}

export function LightCount({ lights }: { lights: Record<Light, number> }) {
  return (
    <span className="counts">
      {(["verde", "amarelo", "vermelho"] as Light[]).map((l) => (
        <span key={l} className={l} title={LIGHT[l]}><i aria-hidden="true" />{lights[l]}<span className="sr"> {LIGHT[l]}</span></span>
      ))}
    </span>
  );
}

export function planState(a: Brief) {
  if (a.status !== "concluida") return STATUS[a.status];
  return a.pdi_status === "aprovado" ? "PDI aprovado" : a.actions_total ? "PDI aguardando aprovação" : "PDI sem metas";
}

export const Field = ({ label, children }: { label: string; children: ReactNode }) => <label className="field"><span>{label}</span>{children}</label>;
