import { describe, expect, it } from "vitest";
import {
  formatBytes,
  formatCompact,
  formatDuration,
  formatNumber,
  languageColor,
  percent,
} from "../utils";

describe("utils", () => {
  it("formats numbers and compact counts", () => {
    expect(formatNumber(null)).toBe("0");
    expect(formatNumber(420)).toBe("420");
    expect(formatNumber(12_500)).toBe("12.5k");
    expect(formatNumber(2_500_000)).toBe("2.5m");

    expect(formatCompact(0)).toBe("0");
    expect(formatCompact(999)).toBe("999");
    expect(formatCompact(1_500)).toBe("1.5K");
    expect(formatCompact(3_000_000)).toBe("3.0M");
  });

  it("formats byte sizes and durations", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(2 * 1024 * 1024)).toBe("2.0 MB");

    expect(formatDuration(null)).toBe("—");
    expect(formatDuration(250)).toBe("250ms");
    expect(formatDuration(2_500)).toBe("2.5s");
    expect(formatDuration(90_000)).toBe("1.5m");
  });

  it("computes percentages and resolves language colors", () => {
    expect(percent(0, 0)).toBe(0);
    expect(percent(1, 3)).toBe(33.3);
    expect(languageColor("Python")).toBe("#4b8bbe");
    expect(languageColor("unknown-lang")).toBe("#5b6672");
  });
});
