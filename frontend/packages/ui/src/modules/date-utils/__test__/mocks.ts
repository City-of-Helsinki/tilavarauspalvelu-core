/** Runs the callback with `process.env.TZ` set to the given zone. Node reads `TZ` again on each change. */
export function withTimeZone(timeZone: string, callback: () => void) {
  const originalTz = process.env.TZ;
  process.env.TZ = timeZone;
  try {
    callback();
  } finally {
    // Assigning undefined stores the string "undefined", which Node reads as UTC.
    if (originalTz === undefined) delete process.env.TZ;
    else process.env.TZ = originalTz;
  }
}
