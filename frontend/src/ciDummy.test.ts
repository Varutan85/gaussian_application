// T-007 の CI 動作確認用のダミー（マージしない）。わざと型とテストを失敗させる。
import { expect, test } from "vitest";

const n: number = "not a number";

test("dummy failure", () => {
  expect(n).toBe(1);
});
