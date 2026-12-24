// Gemeinsamer Zustand. Bereiche melden sich mit onChange an und zeichnen sich bei jeder Änderung neu.
export const state = { audiences: [], projects: [], project: null, audience: null, view: "page" };

const listeners = [];
export const onChange = (fn) => listeners.push(fn);
export function update(changes) {
  Object.assign(state, changes);
  listeners.forEach((fn) => fn());
}
