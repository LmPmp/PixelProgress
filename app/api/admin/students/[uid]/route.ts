import {
  requireAdmin,
  getStudent,
  adminResponse,
} from '@/lib/admin/server.mjs';

export async function GET(
  request: Request,
  context: { params: Promise<{ uid: string }> }
) {
  const access = await requireAdmin(request);

  if ('error' in access) {
    return adminResponse({ error: access.error }, access.status);
  }

  const { uid } = await context.params;

  if (!/^[A-Za-z0-9_-]{1,128}$/.test(uid)) {
    return adminResponse({ error: 'Invalid user ID.' }, 400);
  }

  try {
    const student = await getStudent(uid);
    return adminResponse(student);
  } catch (error) {
    if (
      typeof error === 'object' &&
      error !== null &&
      'code' in error &&
      error.code === 'auth/user-not-found'
    ) {
      return adminResponse({ error: 'Student not found.' }, 404);
    }

    console.error('Admin student lookup failed:', error);
    return adminResponse(
      { error: 'Could not load student information.' },
      503
    );
  }
}
