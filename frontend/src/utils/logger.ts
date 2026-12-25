type Level = "info" | "warn" | "error";
type Fields = Record<string, unknown>;

/** One place for browser logs, so that they share a format and could later be sent to a server. */
class Logger {
  info = (message: string, fields?: Fields) => this.write("info", message, fields);
  warn = (message: string, fields?: Fields) => this.write("warn", message, fields);
  error = (message: string, fields?: Fields) => this.write("error", message, fields);

  private write(level: Level, message: string, fields: Fields = {}) {
    console[level](`[openhealth] ${message}`, fields);
  }
}

export const logger = new Logger();
