import React from "react";
import { createRoot } from "react-dom/client";
import { MuseApprovalCard } from "../../../src/muse/MuseApprovalCard";

createRoot(document.getElementById("fixture")!).render(<MuseApprovalCard
  initialPreview="حفظ نسخة اختبار باسم QA-12، بدون إرسالها لأي شخص."
  onApprove={async () => "completed"}
/>);
