/**
 * Text formats do not have a binary magic signature. Infer only inert document
 * types from a small extension list after validating a UTF-8 sample. Never use
 * the browser's claimed MIME as a fallback for arbitrary files.
 */
const TEXT_MIME_TYPES: Record<string, string> = {
  txt: "text/plain",
  log: "text/plain",
  md: "text/markdown",
  csv: "text/csv",
  json: "application/json",
};

export const detectTextFileMimeType = async (file: File): Promise<string> => {
  const match = /^[^.].*\.([^.]+)$/.exec(file.name);
  const mime = match ? TEXT_MIME_TYPES[match[1].toLowerCase()] : undefined;
  if (!mime) return "";
  try {
    const sample = await file.slice(0, 4096).arrayBuffer();
    const text = new TextDecoder("utf-8", { fatal: true }).decode(sample, {
      stream: file.size > sample.byteLength,
    });
    if (/[\u0000-\u0008\u000b\u000e-\u001f\u007f]/.test(text)) return "";
    return mime;
  } catch {
    return "";
  }
};
