import { readFile, realpath } from 'node:fs/promises';
import path from 'node:path';
import { localP1Enabled } from '@/lib/qualifications';
export async function GET(request: Request, context: { params: Promise<{ asset: string[] }> }) {
  // Deny in every production build, even when local staging files are present.
  const host = request.headers.get('host')?.split(':')[0];
  if (!localP1Enabled() || !['localhost', '127.0.0.1'].includes(host ?? '')) return new Response(null, { status: 404 });
  const { asset } = await context.params;
  if (asset.length !== 2 || !/^wma11-[a-z0-9-]+$/.test(asset[0]) || !/^(compact|question-\d+|mark-scheme-\d+)\.svg$/.test(asset[1])) return new Response(null, { status: 404 });
  try {
    const root = await realpath(path.join(process.cwd(), 'data/output/ial-p1/assets'));
    const file = await realpath(path.join(root, ...asset));
    if (!file.startsWith(root + path.sep)) return new Response(null, { status: 404 });
    return new Response(await readFile(file, 'utf8'), { headers: { 'Content-Type': 'image/svg+xml', 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox" } });
  } catch { return new Response(null, { status: 404 }); }
}
