'use client';

import {useEffect, useState} from 'react';
import {usePathname} from 'next/navigation';

export default function WakeOnVisit({children}: {children: React.ReactNode}) {
  const path = usePathname();
  const [attempt, retry] = useState(0);
  const [state, setState] = useState<'waiting'|'ready'|'failed'>('waiting');

  const ready = state === 'ready';
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const deadline = Date.now() + 90000;
    if (ready) return;
    setState('waiting');
    async function wake() {
      try {
        const response = await fetch('/api/v1/health', {
          cache: 'no-store', signal: controller.signal,
        });
        if (response.ok && (await response.json()).status === 'ok') {
          if (!controller.signal.aborted) setState('ready');
          return;
        }
      } catch {
        // The proxy can time out before a sleeping instance starts.
      }
      if (controller.signal.aborted) return;
      if (Date.now() >= deadline) setState('failed');
      else timer = setTimeout(wake, 4000);
    }
    void wake();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [attempt, path, ready]);

  if (path === '/' || state === 'ready') return children;
  return <main style={{padding:'12vh 6vw',textAlign:'center'}}>
    <h1>FindMyPark</h1>
    <p role="status">{state === 'failed'
      ? 'Parking services are temporarily unavailable.'
      : 'Connecting to parking services… This can take about a minute.'}</p>
    {state === 'failed' && <button onClick={() => retry(n => n + 1)}>Try again</button>}
  </main>;
}
