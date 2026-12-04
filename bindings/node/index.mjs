import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { PurpleDB } = require('./index.cjs');

export { PurpleDB };
export default PurpleDB;
