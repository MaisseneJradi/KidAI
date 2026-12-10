import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import {
  useAlerts,
  useMarkAlertsSeen,
  useChildren,
  useDeleteChild,
  useDeleteChildData,
  useFeedback,
  useHistory,
  useSaveChild,
  useSummary,
  useVerifyPin,
} from "../api/hooks";
import {
  ACTIONS,
  INTERESTS,
  NEEDS,
  SEXES,
  type CautionLevel,
  type Child,
  type ChildInput,
  type HistoryItem,
  type Sex,
  type Topic,
} from "../api/types";
import { Avatar } from "../components/Avatar";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { HomeButton } from "../components/HomeButton";
import { Icon } from "../components/Icon";
import { Notice } from "../components/Notice";
import { PinPad } from "../components/PinPad";
import { birthDateBounds } from "../lib/age";
import { AVATARS } from "../lib/avatars";
import { useAppStore } from "../store/useAppStore";

const GRADES = Array.from({ length: 9 }, (_, i) => `${i + 1}e_annee`);
const fieldClass =
  "min-h-12 w-full rounded-2xl border border-ligne bg-papier px-4 transition-colors duration-200 hover:border-ciel/50 focus:border-ciel-fonce focus:bg-white focus:outline-none";

const emptyChild: ChildInput = {
  first_name: "",
  avatar: AVATARS[0],
  birth_date: "",
  sex: "non_precise",
  grade: "3e_annee",
  caution_level: "standard",
  interests: [],
  needs: [],
};

function toInput(child: Child): ChildInput {
  const input: Partial<Child> = { ...child };
  delete input.id;
  delete input.age;
  return input as ChildInput;
}

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

function ChildForm({
  initial,
  onSubmit,
  onCancel,
  saving,
}: {
  initial: ChildInput;
  onSubmit: (input: ChildInput) => void;
  onCancel: () => void;
  saving: boolean;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState(initial);
  const set = <K extends keyof ChildInput>(key: K, value: ChildInput[K]) =>
    setForm((f) => ({ ...f, [key]: value }));
  const bounds = birthDateBounds();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (form.first_name.trim()) onSubmit({ ...form, first_name: form.first_name.trim() });
  };

  return (
    <form onSubmit={submit} className="mt-3 grid gap-3 sm:grid-cols-2">
      <label className="flex flex-col gap-1">
        {t("parent.firstName")}
        <input
          required
          maxLength={30}
          value={form.first_name}
          onChange={(e) => set("first_name", e.target.value)}
          className={fieldClass}
        />
      </label>
      <label className="flex flex-col gap-1">
        {t("parent.birthDate")}
        <input
          type="date"
          required
          min={bounds.min}
          max={bounds.max}
          value={form.birth_date}
          onChange={(e) => set("birth_date", e.target.value)}
          className={fieldClass}
        />
      </label>
      <div className="flex flex-col gap-1">
        <label htmlFor="child-sex">{t("parent.sex")}</label>
        <select
          id="child-sex"
          value={form.sex}
          onChange={(e) => set("sex", e.target.value as Sex)}
          className={fieldClass}
          aria-describedby="sex-help"
        >
          {SEXES.map((s) => (
            <option key={s} value={s}>
              {t(`parent.sexes.${s}`)}
            </option>
          ))}
        </select>
        <span id="sex-help" className="text-sm text-encre/80">
          {t("parent.sexHelp")}
        </span>
      </div>
      <label className="flex flex-col gap-1">
        {t("parent.grade")}
        <select
          value={form.grade}
          onChange={(e) => set("grade", e.target.value)}
          className={fieldClass}
        >
          {GRADES.map((g) => (
            <option key={g} value={g}>
              {t(`grades.${g}`)}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        {t("parent.caution")}
        <select
          value={form.caution_level}
          onChange={(e) => set("caution_level", e.target.value as CautionLevel)}
          className={fieldClass}
        >
          <option value="standard">{t("parent.cautionLevels.standard")}</option>
          <option value="renforce">{t("parent.cautionLevels.renforce")}</option>
        </select>
      </label>
      <fieldset className="flex flex-col gap-1">
        <legend>{t("parent.avatar")}</legend>
        <div className="flex flex-wrap gap-1">
          {AVATARS.map((a) => (
            <button
              key={a}
              type="button"
              aria-pressed={form.avatar === a}
              onClick={() => set("avatar", a)}
              className={`rounded-full border-2 p-0.5 transition-colors duration-200 ${form.avatar === a ? "border-ciel-fonce" : "border-transparent"}`}
            >
              <Avatar emoji={a} />
            </button>
          ))}
        </div>
      </fieldset>
      <fieldset className="flex flex-col gap-2 sm:col-span-2">
        <legend>{t("parent.interests")}</legend>
        <p className="text-sm text-encre/80">{t("parent.interestsHelp")}</p>
        <div className="flex flex-wrap gap-2">
          {INTERESTS.map((i) => (
            <button
              key={i}
              type="button"
              aria-pressed={form.interests.includes(i)}
              onClick={() => set("interests", toggle(form.interests, i))}
              className={`min-h-12 rounded-full border px-4 font-bold transition-colors duration-200 ${
                form.interests.includes(i)
                  ? "border-ciel-fonce bg-ciel-fonce text-white"
                  : "border-ligne bg-white hover:border-ciel/50"
              }`}
            >
              {form.interests.includes(i) && "✓ "}
              {t(`interests.${i}`)}
            </button>
          ))}
        </div>
      </fieldset>
      <fieldset className="flex flex-col gap-2 sm:col-span-2">
        <legend>{t("parent.needs")}</legend>
        <p className="flex items-center gap-1.5 text-sm text-encre-doux">
          <Icon name="lock" size={16} />
          {t("parent.needsHelp")}
        </p>
        {NEEDS.map((n) => (
          <label key={n} className="flex min-h-12 cursor-pointer items-center gap-3">
            <input
              type="checkbox"
              checked={form.needs.includes(n)}
              onChange={() => set("needs", toggle(form.needs, n))}
              className="h-6 w-6 shrink-0 accent-ciel-fonce"
            />
            <span>
              <span className="font-semibold">{t(`parent.needsList.${n}.name`)}</span>
              <span className="text-sm text-encre/80"> — {t(`parent.needsList.${n}.desc`)}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <div className="flex gap-2 sm:col-span-2">
        <Button type="submit" disabled={saving}>
          {t("parent.save")}
        </Button>
        <Button variant="soft" onClick={onCancel}>
          {t("parent.cancel")}
        </Button>
      </div>
    </form>
  );
}

function ChildrenSection({ children }: { children: Child[] }) {
  const { t } = useTranslation();
  const save = useSaveChild();
  const remove = useDeleteChild();
  // /parent?ajouter=1 (tuile « Ajouter un enfant » des profils) : formulaire déjà ouvert.
  const [params] = useSearchParams();
  const [editing, setEditing] = useState<string | "new" | null>(
    params.has("ajouter") ? "new" : null,
  );
  useEffect(() => {
    if (params.has("ajouter"))
      document.getElementById("p-children")?.scrollIntoView?.({ behavior: "smooth" });
  }, [params]);

  const submit = (input: ChildInput, id?: string) =>
    save.mutate({ id, input }, { onSuccess: () => setEditing(null) });

  return (
    <Card aria-labelledby="p-children">
      <h2 id="p-children" className="text-xl font-semibold">
        {t("parent.children")}
      </h2>
      <ul className="mt-3 flex flex-col gap-3">
        {children.map((c) => (
          <li key={c.id} className="rounded-2xl border border-ligne/70 bg-papier p-3">
            <div className="flex flex-wrap items-center gap-3">
              <Avatar emoji={c.avatar} />
              <span className="flex-1">
                <span className="block font-semibold">{c.first_name}</span>
                <span className="text-sm text-encre-doux">
                  {t("age", { count: c.age })} · {t(`parent.sexes.${c.sex}`)} ·{" "}
                  {t(`grades.${c.grade}`)}
                </span>
              </span>
              <Button variant="soft" className="text-sm" onClick={() => setEditing(c.id)}>
                <Icon name="edit" size={16} />
                {t("parent.edit")}
              </Button>
              <Button
                variant="soft"
                className="text-sm"
                onClick={() => {
                  if (window.confirm(t("parent.confirmRemoveChild", { name: c.first_name })))
                    remove.mutate(c.id);
                }}
              >
                <Icon name="trash" size={16} />
                {t("parent.remove")}
              </Button>
            </div>
            {editing === c.id && (
              <ChildForm
                initial={toInput(c)}
                saving={save.isPending}
                onSubmit={(input) => submit(input, c.id)}
                onCancel={() => setEditing(null)}
              />
            )}
          </li>
        ))}
      </ul>
      {save.isError && (
        <Notice tone="danger" role="alert" important className="mt-3">
          {t("parent.saveError")}
        </Notice>
      )}
      {editing === "new" ? (
        <ChildForm
          initial={emptyChild}
          saving={save.isPending}
          onSubmit={(input) => submit(input)}
          onCancel={() => setEditing(null)}
        />
      ) : (
        <Button variant="secondary" className="mt-3" onClick={() => setEditing("new")}>
          <Icon name="plus" size={18} />
          {t("parent.addChild")}
        </Button>
      )}
    </Card>
  );
}

function FeedbackRow({ item }: { item: HistoryItem }) {
  const { t } = useTranslation();
  const feedback = useFeedback();
  const [comment, setComment] = useState("");

  return (
    <li className="rounded-2xl border border-ligne/70 bg-papier p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="font-bold">{item.question}</p>
        <span className="rounded-full bg-brume px-2.5 py-0.5 text-xs font-bold text-ciel-fonce">
          {t(`parent.actions.${item.action}`)}
        </span>
      </div>
      <p className="mt-1 text-sm text-encre-doux">{item.answer}</p>
      {feedback.isSuccess ? (
        <Notice tone="success" className="mt-3 text-sm font-semibold">
          {t("parent.feedbackThanks")}
        </Notice>
      ) : (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder={t("parent.feedbackComment")}
            aria-label={t("parent.feedbackComment")}
            className={`${fieldClass} flex-1`}
          />
          {(["up", "down"] as const).map((rating) => (
            <Button
              key={rating}
              variant="soft"
              aria-label={t(rating === "up" ? "parent.feedbackUp" : "parent.feedbackDown")}
              disabled={feedback.isPending}
              onClick={() =>
                feedback.mutate({
                  message_id: item.message_id,
                  rating,
                  comment: comment || undefined,
                })
              }
            >
              <Icon name={rating === "up" ? "thumbUp" : "thumbDown"} size={18} />
            </Button>
          ))}
        </div>
      )}
    </li>
  );
}

/** Petites barres horizontales, étiquetées (valeur écrite, pas seulement la longueur). */
function Bars({ title, rows }: { title: string; rows: { label: string; value: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <div>
      <dt className="text-sm font-bold text-encre-doux">{title}</dt>
      <dd>
        <ul className="mt-2 flex flex-col gap-2">
          {rows.map((r) => (
            <li
              key={r.label}
              className="grid grid-cols-[minmax(0,8rem)_1fr_auto] items-center gap-2 text-sm"
            >
              <span className="truncate">{r.label}</span>
              <span className="h-2 overflow-hidden rounded-full bg-ligne/60">
                <span
                  className="block h-full rounded-full bg-ciel transition-[width] duration-700 ease-(--ease-doux)"
                  style={{ width: `${(r.value / max) * 100}%` }}
                />
              </span>
              <span className="font-bold tabular-nums">{r.value}</span>
            </li>
          ))}
        </ul>
      </dd>
    </div>
  );
}

function ChildActivity({ child }: { child: Child }) {
  const { t } = useTranslation();
  const { data: summary } = useSummary(child.id);
  const { data: history } = useHistory(child.id);
  const deleteData = useDeleteChildData();

  return (
    <>
      <Card aria-labelledby="p-summary">
        <h2 id="p-summary" className="text-xl font-semibold">
          {t("parent.summary")}
        </h2>
        {summary && (
          <dl className="mt-4 grid gap-6 sm:grid-cols-[auto_1fr_1fr]">
            <div className="self-start rounded-2xl bg-brume p-4 text-ciel-fonce">
              <dt className="text-sm font-bold">{t("parent.totalQuestions")}</dt>
              <dd className="text-4xl font-extrabold tabular-nums">{summary.total_questions}</dd>
            </div>
            <Bars
              title={t("parent.byTopic")}
              rows={Object.entries(summary.by_topic).map(([topic, n]) => ({
                label: t(`topics.${topic as Topic}`),
                value: n,
              }))}
            />
            <Bars
              title={t("parent.byAction")}
              rows={ACTIONS.map((a) => ({
                label: t(`parent.actions.${a}`),
                value: summary.by_action[a],
              }))}
            />
          </dl>
        )}
      </Card>

      <Card aria-labelledby="p-recent">
        <h2 id="p-recent" className="text-xl font-semibold">
          {t("parent.recent")}
        </h2>
        {history?.length === 0 && <p className="mt-2">{t("parent.noHistory")}</p>}
        <ul className="mt-3 flex flex-col gap-3">
          {history?.slice(0, 10).map((item) => (
            <FeedbackRow key={item.message_id} item={item} />
          ))}
        </ul>
        {deleteData.isSuccess ? (
          <Notice tone="success" className="mt-4">
            {t("parent.deleted")}
          </Notice>
        ) : (
          <Button
            variant="danger"
            className="mt-4"
            disabled={deleteData.isPending}
            onClick={() => {
              if (window.confirm(t("parent.deleteConfirm", { name: child.first_name })))
                deleteData.mutate(child.id);
            }}
          >
            <Icon name="trash" size={18} />
            {t("parent.deleteData", { name: child.first_name })}
          </Button>
        )}
      </Card>
    </>
  );
}

function Dashboard() {
  const { t } = useTranslation();
  const lock = useAppStore((s) => s.setParentUnlocked);
  const logout = useAppStore((s) => s.logout);
  const { data: children = [] } = useChildren();
  const { data: alerts = [], isSuccess: alertsLoaded } = useAlerts(true);
  const { mutate: markSeen } = useMarkAlertsSeen();
  // Alertes nouvelles à l'ouverture : gardées pour l'étiquette « Nouvelle », puis marquées vues
  // (le badge du lien vers l'espace parent disparaît).
  const [fresh, setFresh] = useState<Set<string> | null>(null);
  useEffect(() => {
    if (!alertsLoaded || fresh !== null) return;
    const unseen = new Set(alerts.filter((a) => !a.seen).map((a) => a.id));
    setFresh(unseen);
    if (unseen.size > 0) markSeen();
  }, [alertsLoaded, alerts, fresh, markSeen]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = children.find((c) => c.id === selectedId) ?? children[0];
  const nameOf = (id: string) => children.find((c) => c.id === id)?.first_name ?? "";

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-extrabold tracking-tight">{t("parent.title")}</h1>
        <div className="flex flex-wrap gap-2">
          <Button variant="soft" onClick={() => lock(false)}>
            <Icon name="lock" size={18} />
            {t("parent.lock")}
          </Button>
          <Button variant="soft" onClick={logout}>
            <Icon name="logout" size={18} />
            {t("parent.logout")}
          </Button>
        </div>
      </div>

      <Card aria-labelledby="p-alerts">
        <h2 id="p-alerts" className="flex items-center gap-2 text-xl font-bold">
          <Icon name="bell" size={22} className="text-attention" />
          {t("parent.alerts")} {alerts.length > 0 && `(${alerts.length})`}
        </h2>
        {alerts.length === 0 && (
          <Notice tone="success" title={t("parent.alertsCalmTitle")} className="mt-3">
            {t("parent.noAlerts")}
          </Notice>
        )}
        <ul className="mt-3 flex flex-col gap-2">
          {alerts.map((a) => {
            const isNew = fresh?.has(a.id) ?? false;
            return (
              <li key={a.id}>
                <Notice
                  tone={a.type === "BLOCK" || isNew ? "danger" : "warning"}
                  icon={a.type === "BLOCK" ? "shield" : "bell"}
                  important={isNew}
                >
                  {isNew && (
                    <span className="me-2 inline-block rounded-full bg-alerte px-2 text-sm font-extrabold text-white">
                      {t("parent.newAlert")}
                    </span>
                  )}
                  <span className="text-encre">
                    {t(a.type === "BLOCK" ? "parent.alertTextBlock" : "parent.alertText", {
                      name: nameOf(a.child_id),
                      question: a.question,
                    })}
                  </span>
                </Notice>
              </li>
            );
          })}
        </ul>
      </Card>

      <ChildrenSection children={children} />

      {selected && (
        <>
          <label className="flex flex-col gap-1 font-semibold">
            {t("parent.child")}
            <select
              value={selected.id}
              onChange={(e) => setSelectedId(e.target.value)}
              className={fieldClass}
            >
              {children.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.first_name}
                </option>
              ))}
            </select>
          </label>
          <ChildActivity key={selected.id} child={selected} />
        </>
      )}
    </div>
  );
}

export default function Parent() {
  const { t } = useTranslation();
  const unlocked = useAppStore((s) => s.parentUnlocked);
  const setUnlocked = useAppStore((s) => s.setParentUnlocked);
  const verify = useVerifyPin();

  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-4 px-4 py-5">
      <div className="flex items-center justify-between gap-2">
        <Link
          to="/profils"
          className="flex min-h-11 items-center gap-2 rounded-full px-3 font-bold transition-colors duration-200 hover:bg-white"
        >
          <Icon name="back" size={18} className="rtl:-scale-x-100" />
          {t("common.back")}
        </Link>
        <HomeButton />
      </div>
      {unlocked ? (
        <Dashboard />
      ) : (
        <div className="mx-auto flex w-full max-w-sm flex-col items-center gap-4 rounded-[2rem] border border-ligne/70 bg-white px-6 py-8 shadow-haut">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-brume text-ciel-fonce">
            <Icon name="lock" size={26} />
          </span>
          <h1 className="text-3xl font-extrabold">{t("parent.title")}</h1>
          <p className="text-lg text-encre-doux">{t("parent.pinPrompt")}</p>
          <PinPad
            error={verify.isError}
            disabled={verify.isPending}
            onComplete={(pin) => verify.mutate(pin, { onSuccess: () => setUnlocked(true) })}
          />
          <p className="text-sm text-encre-doux">{t("parent.pinHint")}</p>
        </div>
      )}
    </main>
  );
}
