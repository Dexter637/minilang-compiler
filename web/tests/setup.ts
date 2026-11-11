import "@testing-library/jest-dom/vitest";

Object.defineProperty(Range.prototype, "getClientRects", {
  configurable: true,
  value: () => [] as unknown as DOMRectList,
});
Range.prototype.getBoundingClientRect = () => new DOMRect(0, 0, 0, 0);
