import React, { useId, useEffect, useRef, useState } from "react";
import "./museApprovalCard.css";

type Mode = "review" | "editing" | "submitted" | "completed" | "declined" | "unconfirmed";

/** Arabic UI proof. The caller owns review identity and actual authorization. */
export function MuseApprovalCard({ initialPreview, onApprove }: {
  initialPreview: string;
  onApprove: (review: { preview: string; revision: number }) => Promise<"completed" | "unconfirmed">;
}) {
  const id = useId();
  const [mode, setMode] = useState<Mode>("review");
  const [revision, setRevision] = useState(1);
  const [preview, setPreview] = useState(initialPreview);
  const [draft, setDraft] = useState(initialPreview);
  const submitted = useRef(false);
  const hydrated = useRef(false);
  const editor = useRef<HTMLTextAreaElement>(null);
  const status = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (!hydrated.current) { hydrated.current = true; return; }
    (mode === "editing" ? editor.current : status.current)?.focus();
  }, [mode]);

  const message = {
    review: revision > 1 ? "راجع التعديل. لسه ما تنفّذ شي." : "بانتظار موافقتك. لسه ما تنفّذ شي.",
    editing: "عم تعدّل الوصف. لسه ما تنفّذ شي.",
    submitted: "وصلت الموافقة. عم نتأكد من النتيجة.",
    completed: "تنفّذ الإجراء وتم تسجيل النتيجة.",
    declined: "رفضت الإجراء. ما تنفّذ شي.",
    unconfirmed: "ما تأكدنا من النتيجة. ما رح نعيد الإجراء تلقائيًا.",
  }[mode];

  async function approve() {
    if (submitted.current || mode !== "review") return;
    submitted.current = true;
    setMode("submitted");
    try {
      setMode(await onApprove({ preview, revision }) === "completed" ? "completed" : "unconfirmed");
    } catch {
      setMode("unconfirmed");
    }
  }

  return <section className="muse-review" dir="rtl" lang="ar" aria-labelledby={`${id}-title`}>
    <header>
      <h2 id={`${id}-title`}>مراجعة الإجراء</h2>
      <p>تأكّد من الوصف قبل ما تختار شو بدك تعمل.</p>
    </header>
    <p className="muse-review__status" role="status" aria-live="polite" aria-atomic="true" tabIndex={-1} ref={status}>
      {message}
    </p>
    {mode === "editing" ? <form onSubmit={event => {
      event.preventDefault();
      if (!draft.trim()) return;
      setRevision(value => value + 1);
      setPreview(draft.trim());
      setMode("review");
    }}>
      <label htmlFor={`${id}-editor`}>وصف الإجراء</label>
      <textarea id={`${id}-editor`} ref={editor} dir="auto" value={draft} required maxLength={512}
        onChange={event => setDraft(event.target.value)} />
      <div className="muse-review__actions">
        <button type="button" onClick={() => setMode("review")}>ارجع بلا تعديل</button>
        <button type="submit" className="muse-review__primary" disabled={!draft.trim()}>راجع التعديل</button>
      </div>
    </form> : <p className="muse-review__preview"><bdi>{preview}</bdi></p>}
    {mode === "review" && <div className="muse-review__actions">
      <button type="button" onClick={() => { setDraft(preview); setMode("editing"); }}>تعديل</button>
      <button type="button" onClick={() => setMode("declined")}>رفض</button>
      <button type="button" className="muse-review__primary" onClick={approve}>موافقة</button>
    </div>}
  </section>;
}
