// react/jsx-runtime on top of the React UMD build, which has no JSX runtime. Children go to createElement as
// arguments: jsx() gets one child (an array from .map() is checked for keys), jsxs() gets a static list (spread,
// so it is not checked for keys, as with the real runtime).
const R = globalThis.React;
export const Fragment = R.Fragment;
function make(type, props, key, many) {
  const { children, ...rest } = props;
  if (key !== undefined) rest.key = key;
  if (children === undefined) return R.createElement(type, rest);
  return many ? R.createElement(type, rest, ...children) : R.createElement(type, rest, children);
}
export const jsx = (type, props, key) => make(type, props, key, false);
export const jsxs = (type, props, key) => make(type, props, key, true);
