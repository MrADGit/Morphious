// Puts the orb in Morphious's window. app.js calls window.ORB.set(state).
import { createRoot } from 'react-dom/client';
import { ParticlesOrb } from './orbe/particles-orb';
import type { OrbState } from './lib/orb-state';

const host = document.getElementById('orbstage');
if (host) {
  const root = createRoot(host);
  let current: OrbState = 'idle';
  // planet-sized: most of the window, in steps of 20 px so resizing doesn't rebuild it constantly
  const fit = () => Math.round(Math.min(1060, Math.max(260, Math.min(window.innerWidth, window.innerHeight) * 1.0)) / 20) * 20;
  const set = (state: OrbState) => {
    current = state;
    const size = fit();
    host.dataset.size = String(size);
    root.render(
      <ParticlesOrb state={state} size={size} speed={2} colorFrom="#631CEF" colorTo="#450457" label="Morphious" />,
    );
  };
  window.addEventListener('resize', () => set(current));
  (window as unknown as { ORB: { set: typeof set } }).ORB = { set };
  set('idle');
}
