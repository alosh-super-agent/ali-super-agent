import React, { useId, useState } from "react";
import "./museApprovalHistory.css";

export type ApprovalStatus = "waiting" | "completed" | "declined" | "unconfirmed";
export type ApprovalRecord = Readonly<{
  id: string;
  title: string;
  status: ApprovalStatus;
  when: string;
  whenLabel: string;
  detail: string;
}>;

type View = "waiting" | "history";
type Filter = "all" | Exclude<ApprovalStatus, "waiting">;
const labels: Record<ApprovalStatus, string> = {
  waiting: "بانتظار قرار", completed: "تم التنفيذ", declined: "مرفوض", unconfirmed: "غير مؤكّد",
};

/** Read-only Arabic fixture; persisted approval and result state belong to the caller. */
export function MuseApprovalHistory({ records }: { records: readonly ApprovalRecord[] }) {
  const id = useId();
  const [view, setView] = useState<View>("waiting");
  const [filter, setFilter] = useState<Filter>("all");
  const [open, setOpen] = useState<string | null>(null);
  const visible = records.filter(record => view === "waiting" ? record.status === "waiting" :
    record.status !== "waiting" && (filter === "all" || record.status === filter))
    .sort((a, b) => (Date.parse(b.when) || 0) - (Date.parse(a.when) || 0));

  function show(next: View) {
    setView(next);
    setOpen(null);
    setFilter("all");
  }

  return <section className="muse-history" dir="rtl" lang="ar" aria-labelledby={`${id}-title`}>
    <header>
      <h1 id={`${id}-title`}>الموافقات والسجل</h1>
      <p>شوف شو ناطر قرار، وشو صار بالإجراءات السابقة.</p>
    </header>
    <div className="muse-history__views" role="group" aria-label="عرض الموافقات">
      <button type="button" aria-pressed={view === "waiting"} onClick={() => show("waiting")}>بانتظار قرار</button>
      <button type="button" aria-pressed={view === "history"} onClick={() => show("history")}>السجل</button>
    </div>
    <h2>{view === "waiting" ? "إجراءات ناطرة مراجعتك" : "سجل الإجراءات"}</h2>
    {view === "history" && <div className="muse-history__filter">
      <label htmlFor={`${id}-filter`}>حالة السجل</label>
      <select id={`${id}-filter`} value={filter} onChange={event => {
        const next = event.target.value;
        if (next === "all" || next === "completed" || next === "declined" || next === "unconfirmed") {
          setFilter(next);
          setOpen(null);
        }
      }}>
        <option value="all">كل الحالات</option>
        <option value="completed">المُنفّذة</option>
        <option value="declined">المرفوضة</option>
        <option value="unconfirmed">غير المؤكّدة</option>
      </select>
    </div>}
    <p role="status" aria-live="polite" className="muse-history__count">عدد النتائج: {visible.length}</p>
    {visible.length === 0 ? <p>ما في نتائج بهالحالة.</p> :
      <ul role="list">{visible.map((record, index) => {
        const detailId = `${id}-detail-${index}`;
        const expanded = open === record.id;
        return <li key={record.id}>
          <h3><bdi>{record.title}</bdi></h3>
          <p className="muse-history__metadata">
            <span className={`muse-history__badge muse-history__badge--${record.status}`}>{labels[record.status]}</span>
            <time dateTime={record.when}><bdi dir="ltr">{record.whenLabel}</bdi></time>
          </p>
          <button type="button" aria-expanded={expanded} aria-controls={detailId}
            aria-label={`التفاصيل: ${record.title}`} onClick={() => setOpen(expanded ? null : record.id)}>
            {expanded ? "اخفِ التفاصيل" : "التفاصيل"}
          </button>
          <p id={detailId} hidden={!expanded} className="muse-history__details">{record.detail}</p>
        </li>;
      })}</ul>}
  </section>;
}
