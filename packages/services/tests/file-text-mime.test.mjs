/* eslint-disable no-await-in-loop -- tiny sequential file-validation assertions */
import assert from "node:assert/strict";
import { test } from "vitest";
import { File } from "node:buffer";
import { detectTextFileMimeType } from "../src/file/text-mime.ts";

for (const [name, mime] of [
  ["notes.txt", "text/plain"],
  ["NOTES.TXT", "text/plain"],
  ["readme.md", "text/markdown"],
  ["events.log", "text/plain"],
  ["table.csv", "text/csv"],
  ["data.json", "application/json"],
]) {
  test(`UTF-8 ${name} keeps a useful MIME without a magic signature`, async () => {
    assert.equal(await detectTextFileMimeType(new File(["Перевірка\nhello\tworld"], name)), mime);
  });
}
test("an incomplete UTF-8 character at the sample boundary is not a binary file", async () => {
  assert.equal(await detectTextFileMimeType(new File(["a".repeat(4095) + "ї\n"], "large.txt")), "text/plain");
});
test("binary bytes and NUL do not become text just because of the extension", async () => {
  for (const bytes of [
    [0, 1, 2],
    [0xff, 0xfe, 0x00],
    [0xc3, 0x28],
    [65, 127],
  ]) {
    assert.equal(await detectTextFileMimeType(new File([new Uint8Array(bytes)], "binary.txt")), "");
  }
});
test("HTML, executables, missing extensions and browser-declared MIME are not trusted", async () => {
  for (const name of ["page.html", "run.exe", "unknown", ".txt", "script.js", "data.svg"]) {
    assert.equal(await detectTextFileMimeType(new File(["some text"], name, { type: "text/plain" })), "");
  }
});
test("empty and BOM-prefixed UTF-8 text are accepted", async () => {
  assert.equal(await detectTextFileMimeType(new File([""], "empty.txt")), "text/plain");
  assert.equal(await detectTextFileMimeType(new File(["\ufeffhello"], "bom.txt")), "text/plain");
});
