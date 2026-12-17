// @vitest-environment jsdom
import React from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MuseApprovalCard } from "./MuseApprovalCard";

const original = "حفظ نسخة اختبار رقم QA-12";
const edited = "حفظ نسخة اختبار رقم QA-13";
afterEach(cleanup);

it("exposes an Arabic RTL review with stable order and says nothing has run", () => {
  const run = vi.fn();
  const { container } = render(<MuseApprovalCard initialPreview={original} onApprove={run} />);
  expect(container.querySelector('[lang="ar"][dir="rtl"]')).not.toBeNull();
  expect(screen.getByRole("heading", { name: "مراجعة الإجراء" })).toBeTruthy();
  expect(screen.getByRole("status").textContent).toContain("لسه ما تنفّذ شي");
  expect(screen.getAllByRole("button").map(b => b.textContent)).toEqual(["تعديل", "رفض", "موافقة"]);
  expect(run).not.toHaveBeenCalled();
});

it("only invokes one approval while pending and announces the recorded outcome", async () => {
  let settle!: (value: "completed") => void;
  const run = vi.fn(() => new Promise<"completed">(r => { settle = r; }));
  render(<MuseApprovalCard initialPreview={original} onApprove={run} />);
  const approve = screen.getByRole("button", { name: "موافقة" });
  fireEvent.click(approve);
  fireEvent.click(approve);
  expect(run).toHaveBeenCalledTimes(1);
  expect(run).toHaveBeenCalledWith({ preview: original, revision: 1 });
  expect(screen.getByRole("status").textContent).toContain("عم نتأكد");
  await act(async () => { settle("completed"); });
  const status = screen.getByRole("status");
  expect(status.textContent).toContain("تنفّذ الإجراء وتم تسجيل النتيجة");
  expect(document.activeElement).toBe(status);
  expect(screen.queryByRole("button", { name: "موافقة" })).toBeNull();
});

it("declines without invoking the action", () => {
  const run = vi.fn();
  render(<MuseApprovalCard initialPreview={original} onApprove={run} />);
  fireEvent.click(screen.getByRole("button", { name: "رفض" }));
  expect(screen.getByRole("status").textContent).toContain("رفضت الإجراء");
  expect(run).not.toHaveBeenCalled();
});

it("editing cancels the old preview and requires a fresh explicit approval", async () => {
  const run = vi.fn(async () => "completed" as const);
  render(<MuseApprovalCard initialPreview={original} onApprove={run} />);
  fireEvent.click(screen.getByRole("button", { name: "تعديل" }));
  const editor = screen.getByRole("textbox", { name: "وصف الإجراء" });
  expect(document.activeElement).toBe(editor);
  expect(screen.queryByRole("button", { name: "موافقة" })).toBeNull();
  fireEvent.change(editor, { target: { value: edited } });
  fireEvent.click(screen.getByRole("button", { name: "راجع التعديل" }));
  expect(screen.getByText(edited)).toBeTruthy();
  expect(screen.getByRole("status").textContent).toContain("راجع التعديل");
  expect(run).not.toHaveBeenCalled();
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "موافقة" })); });
  expect(run).toHaveBeenCalledWith({ preview: edited, revision: 2 });
});

it("reports an unconfirmed outcome without advertising safe retry", async () => {
  const run = vi.fn(async () => { throw new Error("Fixture failure detail"); });
  render(<MuseApprovalCard initialPreview={original} onApprove={run} />);
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "موافقة" })); });
  expect(screen.getByRole("status").textContent).toContain("ما تأكدنا من النتيجة");
  expect(screen.queryByText("Fixture failure detail")).toBeNull();
  expect(screen.queryByRole("button", { name: "موافقة" })).toBeNull();
  expect(run).toHaveBeenCalledTimes(1);
});
