import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MessageProvider, useMessage } from "./message";

function Harness() {
  const message = useMessage();
  return (
    <div>
      <button onClick={() => message.success("保存成功")}>success</button>
      <button onClick={() => message.error("出错了", { duration: 0 })}>error-sticky</button>
      <button onClick={() => message.info("提示一下", { duration: 2000 })}>info-2s</button>
    </div>
  );
}

describe("MessageProvider", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows a message and auto-hides after the default duration", () => {
    render(
      <MessageProvider>
        <Harness />
      </MessageProvider>,
    );

    fireEvent.click(screen.getByText("success"));
    expect(screen.getByText("保存成功")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(screen.queryByText("保存成功")).not.toBeInTheDocument();
  });

  it("respects a custom duration", () => {
    render(
      <MessageProvider>
        <Harness />
      </MessageProvider>,
    );

    fireEvent.click(screen.getByText("info-2s"));
    expect(screen.getByText("提示一下")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(1999);
    });
    expect(screen.getByText("提示一下")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(screen.queryByText("提示一下")).not.toBeInTheDocument();
  });

  it("does not auto-hide when duration is 0", () => {
    render(
      <MessageProvider>
        <Harness />
      </MessageProvider>,
    );

    fireEvent.click(screen.getByText("error-sticky"));
    act(() => {
      vi.advanceTimersByTime(10000);
    });
    expect(screen.getByText("出错了")).toBeInTheDocument();
  });
});
