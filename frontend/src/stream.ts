export function createSseParser(
  onEvent: (event: string, data: unknown) => void,
  onError: (message: string) => void = () => {},
) {
  let buffer = '';
  let event = 'message';
  let dataLines: string[] = [];

  const dispatch = () => {
    if (dataLines.length) {
      try {
        onEvent(event, JSON.parse(dataLines.join('\n')));
      } catch {
        onError('收到无法解析的服务端响应');
      }
    }
    event = 'message';
    dataLines = [];
  };

  const processLine = (line: string) => {
    const clean = line.endsWith('\r') ? line.slice(0, -1) : line;
    if (!clean) return dispatch();
    if (clean.startsWith('event:')) event = clean.slice(6).trimStart();
    if (clean.startsWith('data:')) dataLines.push(clean.slice(5).trimStart());
  };

  return {
    push(chunk: string) {
      buffer += chunk;
      let newline = buffer.indexOf('\n');
      while (newline >= 0) {
        processLine(buffer.slice(0, newline));
        buffer = buffer.slice(newline + 1);
        newline = buffer.indexOf('\n');
      }
    },
    finish() {
      if (buffer) processLine(buffer);
      dispatch();
      buffer = '';
    },
  };
}
