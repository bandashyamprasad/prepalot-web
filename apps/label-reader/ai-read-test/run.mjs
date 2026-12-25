// Test only: reads public Open Food Facts label photos with Cloudflare Workers AI. Results are printed as @@ lines.
// It keeps its own count of neurons and stops before BUDGET, so a run stays inside the free daily amount.
import sharp from 'sharp'; import zlib from 'node:zlib';
const E = process.env, acc = E.CLOUDFLARE_ACCOUNT_ID, api = `https://api.cloudflare.com/client/v4/accounts/${acc}`;
const RATE = { 'google/gemma-4-26b-a4b-it': [9091, 27273], 'qwen/qwen3.8-27b': [40909, 290909], 'meta/llama-4-scout-17b-16e-instruct': [24545, 77273], 'mistralai/mistral-small-3.1-24b-instruct': [31876, 50488], 'meta/llama-3.2-11b-vision-instruct': [4410, 61493], 'moondream/moondream3.1-9B-A2B': [27273, 90909], 'thinkingmachines/inkling-2-small': [27273, 90909] };
const PROMPT = `Copy the ingredient list from this product label, exactly as printed: same words, spelling, order, brackets, numbers, percentages and commas. Start with the heading as printed (for example "Ingredients:"). If a "Contains" or "May contain" allergy line is printed, copy it on its own line after the list. Do not translate, correct, explain or add anything. Never guess: write [?] in place of any word you cannot read. If no ingredient list can be seen, write only NONE.`;
let token = '';
for (const [n, t] of [['1', E.T1], ['2', E.T2], ['3', E.T3]]) { if (!t) { console.log('token', n, 'not set'); continue; } const r = await fetch(`${api}/ai/models/search?per_page=1`, { headers: { authorization: 'Bearer ' + t } }); console.log('token', n, 'models list', r.status); if (r.ok) token ||= t; 
  const day = new Date().toISOString().slice(0, 10), q = await fetch('https://api.cloudflare.com/client/v4/graphql', { method: 'POST', headers: { authorization: 'Bearer ' + t, 'content-type': 'application/json' }, body: JSON.stringify({ query: `{viewer{accounts(filter:{accountTag:"${acc}"}){aiInferenceAdaptiveGroups(limit:50,filter:{date_geq:"${day}"}){dimensions{modelId} sum{totalNeurons}}}}}` }) }); const j = await q.json().catch(() => ({})); console.log('  used today', j.errors ? j.errors[0].message.replaceAll(acc, '***') : JSON.stringify(j.data?.viewer?.accounts?.[0]?.aiInferenceAdaptiveGroups)); }
if (!token) { console.log('No token can use Workers AI'); process.exit(1); }
const side = Number(E.SIDE || 1600), budget = Number(E.BUDGET || 500), out = []; let spent = 0;
const photos = E.PHOTOS.trim().split(/[\s,]+/).map((x) => x.split('=')), models = E.MODELS.trim().split(/[\s,]+/);
const jobs = photos.flatMap(([i, k]) => models.map((m) => [i, k, m])), pics = new Map();
const pic = (k) => { if (!pics.has(k)) pics.set(k, (async () => { const r = await fetch('https://openfoodfacts-images.s3.eu-west-3.amazonaws.com/data/' + k); if (!r.ok) throw Error('photo ' + r.status); return sharp(Buffer.from(await r.arrayBuffer())).rotate().resize(side, side, { fit: 'inside', withoutEnlargement: true }).jpeg({ quality: 85 }).toBuffer(); })()); return pics.get(k); };
async function one([i, k, m]) {
  if (spent > budget) return; const t0 = Date.now(), row = { i, m, side };
  try {
    const url = 'data:image/jpeg;base64,' + (await pic(k)).toString('base64');
    const body = m.startsWith('moondream') ? { task: 'query', image: url, question: PROMPT, reasoning: false, temperature: 0, max_tokens: 1200 } : { messages: [{ role: 'user', content: [{ type: 'text', text: PROMPT }, { type: 'image_url', image_url: { url } }] }], temperature: 0, max_tokens: 1200, ...(/gemma-4|qwen|inkling/.test(m) ? { chat_template_kwargs: { enable_thinking: false } } : {}) };
    const r = await fetch(`${api}/ai/run/@cf/${m}`, { method: 'POST', headers: { authorization: 'Bearer ' + token, 'content-type': 'application/json' }, body: JSON.stringify(body) });
    row.status = r.status; row.hdr = Number(r.headers.get('cf-ai-neurons')) || undefined; const j = await r.json(), q = j.result ?? {}, u = q.usage ?? j.usage ?? {};
    row.in = u.prompt_tokens ?? u.input_tokens; row.out = u.completion_tokens ?? u.output_tokens; const R = RATE[m] ?? [60000, 300000];
    row.neurons = row.hdr ?? (((row.in ?? 5000) * R[0] + (row.out ?? 1200) * R[1]) / 1e6); spent += r.ok ? row.neurons : 0;
    const c = q.choices?.[0]?.message; row.text = c?.content ?? q.response ?? q.answer ?? q.description ?? q.output?.answer; if (typeof row.text !== 'string') row.odd = JSON.stringify(j).slice(0, 400).replaceAll(acc, '***');
    if (c?.reasoning || c?.reasoning_content) row.thought = (c.reasoning ?? c.reasoning_content).length;
  } catch (e) { row.err = String(e.message).replaceAll(acc, '***'); }
  row.ms = Date.now() - t0; out.push(row); if (E.SHOW) console.log(JSON.stringify(row));
}
const q = [...jobs]; await Promise.all(Array.from({ length: 6 }, async () => { for (let j; (j = q.shift()); ) await one(j); }));
console.log(`calls ${out.length}/${jobs.length} neurons ${spent.toFixed(1)}`);
console.log(zlib.gzipSync(out.map((x) => JSON.stringify(x)).join('\n')).toString('base64').replace(/.{1,4000}/g, '@@$&\n'));
