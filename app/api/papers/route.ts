import { authenticate, createPaper, listPapers, paperFailure, paperResponse, requestJson } from '@/lib/papers/server.mjs';
export const maxDuration = 30;
export async function POST(request: Request) {
  try { const uid = await authenticate(request); return paperResponse(await createPaper(await requestJson(request), uid)); }
  catch (error) { return paperFailure(error); }
}
export async function GET(request: Request) {
  try { const uid = await authenticate(request, true); return paperResponse(await listPapers(uid, new URL(request.url).searchParams.get('cursor'))); }
  catch (error) { return paperFailure(error); }
}
