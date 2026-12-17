import React from "react";
import { createRoot } from "react-dom/client";
import { MuseApprovalHistory, type ApprovalRecord } from "../../../src/muse/MuseApprovalHistory";

const records: ApprovalRecord[] = [
  { id: "demo-a", title: "حفظ نسخة اختبار QA-12", status: "waiting", when: "2026-12-18T10:30:00+03:00", whenLabel: "18/12/2026 10:30", detail: "بانتظار قرار. لسه ما تنفّذ شي." },
  { id: "demo-b", title: "حفظ نتيجة اختبار QA-11", status: "unconfirmed", when: "2026-12-18T09:45:00+03:00", whenLabel: "18/12/2026 09:45", detail: "ما تأكدنا من النتيجة، وما كرّرنا الإجراء." },
  { id: "demo-c", title: "حفظ نتيجة اختبار QA-10", status: "completed", when: "2026-12-18T09:30:00+03:00", whenLabel: "18/12/2026 09:30", detail: "تنفّذ الإجراء وتم تسجيل النتيجة بالاختبار المحلي." },
];
createRoot(document.getElementById("fixture")!).render(<MuseApprovalHistory records={records} />);
