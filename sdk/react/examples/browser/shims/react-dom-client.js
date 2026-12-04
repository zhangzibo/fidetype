// react-dom/client on top of the ReactDOM UMD build (window.ReactDOM).
const D = globalThis.ReactDOM;
export const createRoot = D.createRoot;
export const hydrateRoot = D.hydrateRoot;
export default { createRoot, hydrateRoot };
