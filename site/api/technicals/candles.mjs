import '../../config.js';
import {createAuthorizer, createHandler} from '../../lib/chart-read.mjs';
import {loadShard} from '../../lib/chart-store.mjs';

export default {fetch: createHandler(createAuthorizer(globalThis.DASH_CONFIG, fetch, process.env), loadShard)};
