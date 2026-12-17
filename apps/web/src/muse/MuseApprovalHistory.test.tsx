// @vitest-environment jsdom
import React from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { MuseApprovalHistory, type ApprovalRecord } from "./MuseApprovalHistory";

const rows: ApprovalRecord[] = [
  { id: "p", title: "حفظ نسخة QA-12", status: "waiting", when: "2026-12-18T09:00:00+03:00", whenLabel: "18/12/2026 09:00", detail: "مسودة اختبار بانتظار قرار." },
  { id: "u", title: "مراجعة QA-11", status: "unconfirmed", when: "2026-12-17T09:00:00+03:00", whenLabel: "17/12/2026 09:00", detail: "ما وصل تأكيد على الإجراء." },
  { id: "c", title: "حفظ مثال QA-10", status: "completed", when: "2026-12-16T09:00:00+03:00", whenLabel: "16/12/2026 09:00", detail: "النتيجة محفوظة بالاختبار." },
];
afterEach(cleanup);

it("shows the Arabic RTL queue without implying a record from history is waiting", () => {
  const { container } = render(<MuseApprovalHistory records={rows} />);
  expect(container.querySelector('[lang="ar"][dir="rtl"]')).toBeTruthy();
  expect(screen.getByRole("button", { name: "بانتظار قرار" }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByRole("heading", { name: rows[0].title })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: rows[1].title })).toBeNull();
  expect(screen.getByRole("status").textContent).toContain("1");
});

it("changes to history and separates outcomes with a labeled filter", () => {
  render(<MuseApprovalHistory records={[rows[0], rows[2], rows[1]]} />);
  fireEvent.click(screen.getByRole("button", { name: "السجل" }));
  expect(screen.getAllByRole("listitem").map(row => row.querySelector('h3')?.textContent)).toEqual([rows[1].title, rows[2].title]);
  expect(screen.getByText("غير مؤكّد")).toBeTruthy();
  expect(screen.getByText("تم التنفيذ")).toBeTruthy();
  fireEvent.change(screen.getByRole("combobox", { name: "حالة السجل" }), { target: { value: "unconfirmed" } });
  expect(screen.getByRole("heading", { name: rows[1].title })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: rows[2].title })).toBeNull();
  expect(screen.getByRole("status").textContent).toContain("1");
});

it("opens details without submitting an action, and links button to its expanded content", () => {
  const { container } = render(<MuseApprovalHistory records={rows} />);
  const button = screen.getByRole("button", { name: `التفاصيل: ${rows[0].title}` });
  expect(button.getAttribute("aria-expanded")).toBe("false");
  fireEvent.click(button);
  const detail = screen.getByText(rows[0].detail);
  expect(button.getAttribute("aria-expanded")).toBe("true");
  expect(detail.id).toBe(button.getAttribute("aria-controls"));
  const time = container.querySelector('time');
  expect(time?.getAttribute("datetime")).toBe(rows[0].when);
  expect(time?.querySelector('bdi')?.getAttribute("dir")).toBe("ltr");
  expect(screen.queryByRole("button", { name: "موافقة" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "السجل" }));
  expect(screen.queryByText(rows[0].detail)).toBeNull();
});

it("keeps an empty filtered result distinct from an unconfirmed action", () => {
  render(<MuseApprovalHistory records={rows} />);
  fireEvent.click(screen.getByRole("button", { name: "السجل" }));
  fireEvent.change(screen.getByRole("combobox", { name: "حالة السجل" }), { target: { value: "declined" } });
  expect(screen.getByText("ما في نتائج بهالحالة.")).toBeTruthy();
  expect(screen.getByRole("status").textContent).toContain("0");
});
