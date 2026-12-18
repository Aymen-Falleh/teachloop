import { useCallback, useEffect, useRef, useState } from "react";

/** Load data, reload on demand, and keep reloading every few seconds while `poll` says so. */
export function useData<T>(load: () => Promise<T>, key: unknown, poll?: (data: T) => boolean) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const latest = useRef(load);
  latest.current = load;
  const request = useRef(0);

  const reload = useCallback(async () => {
    const id = ++request.current;
    try {
      const result = await latest.current();
      // Ignore answers that arrive after a newer request or after changing task.
      if (id !== request.current) return;
      setData(result);
      setError(undefined);
    } catch (problem) {
      if (id === request.current) setError((problem as Error).message);
    }
  }, []);

  useEffect(() => {
    setData(undefined);
    setError(undefined);
    void reload();
    return () => {
      request.current++;
    };
  }, [key, reload]);

  const polling = data !== undefined && poll?.(data);
  useEffect(() => {
    if (!polling) return;
    const timer = setInterval(reload, 5000);
    return () => clearInterval(timer);
  }, [polling, reload]);

  return { data, error, reload };
}

/** Run an action once at a time and keep its error for display. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const run = async (action: () => Promise<unknown>) => {
    if (busy) return;
    setBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (problem) {
      setError((problem as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, run };
}

export function useHash(): string {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const update = () => setHash(location.hash);
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  return hash;
}
