import { describe, expect, it } from "vitest";
import { promptCopy } from "./TastePromptCard";

describe("promptCopy", () => {
  it("asks for likes when someone has only passed, however many photos they rated", () => {
    const c = promptCopy(732, 0, 732);
    expect(c.text).toContain("liked none");
    expect(c.text).not.toContain("Swipe a few more");
    expect(c.button).toBe("Like a few photos");
    expect(promptCopy(732, 2, 730).text).toContain("only 2");
  });
  it("asks for passes when someone has only liked", () => {
    const c = promptCopy(500, 499, 1);
    expect(c.text).toContain("passed on only 1");
    expect(c.button).toBe("Pass on a few photos");
  });
  it("keeps the generic wording when both counts are fine or nothing is rated yet", () => {
    expect(promptCopy(12, 5, 7).text).toContain("Swipe a few more");
    expect(promptCopy(0, 0, 0).button).toBe("Swipe a few photos");
    expect(promptCopy(1, 1, 0).text).toContain("liked only 1");
  });
});
