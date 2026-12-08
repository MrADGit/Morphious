// Puts the orb in Morphious's window. app.js calls window.ORB.set(state).
import { createRoot } from 'react-dom/client';
import { ParticlesOrb } from './orbe/particles-orb';
import type { OrbState } from './lib/orb-state';

const host = document.getElementById('orbstage');
if (host) {
  const root = createRoot(host);
  const set = (state: OrbState) =>
    root.render(
      <ParticlesOrb state={state} size={212} speed={2} colorFrom="#631CEF" colorTo="#450457" label="Morphious" />,
    );
  (window as unknown as { ORB: { set: typeof set } }).ORB = { set };
  set('idle');
}
