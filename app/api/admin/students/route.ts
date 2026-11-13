import {
  requireAdmin,
  listStudents,
  adminResponse,
} from '@/lib/admin/server.mjs';

export async function GET(request: Request) {
  const access = await requireAdmin(request);

  if ('error' in access) {
    return adminResponse({ error: access.error }, access.status);
  }

  try {
    const url = new URL(request.url);
    const pageToken = url.searchParams.get('pageToken');

    if (pageToken && (pageToken.length > 2048 || !/^[A-Za-z0-9_-]+$/.test(pageToken))) {
      return adminResponse({ error: 'Invalid page token' }, 400);
    }

    const students = await listStudents(pageToken);
    return adminResponse(students);
  } catch (error) {
    console.error('Admin student directory failed:', error);
    return adminResponse(
      { error: 'Could not load student accounts.' },
      503
    );
  }
}
