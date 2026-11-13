import { authenticate, updateScore, paperFailure, paperResponse, requestJson } from '@/lib/papers/server.mjs';
export async function PATCH(request: Request, context: { params: Promise<{ id: string }> }) {
  try { const uid = await authenticate(request, true); const { id } = await context.params; const { score } = await requestJson(request); return paperResponse(await updateScore(uid, id, score)); }
  catch (error) { return paperFailure(error); }
}
