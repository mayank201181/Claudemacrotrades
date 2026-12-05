// All authorization decisions precede the in-isolate cache and private database read.
import {createHandler} from './read.mjs';

Deno.serve(createHandler({
  base: Deno.env.get('SUPABASE_URL')!,
  anon: Deno.env.get('SUPABASE_ANON_KEY')!,
  service: Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!,
}));
