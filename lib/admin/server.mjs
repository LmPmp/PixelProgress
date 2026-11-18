import { applicationDefault, cert, getApps, initializeApp } from 'firebase-admin/app';
import { getAuth } from 'firebase-admin/auth';
import { getFirestore } from 'firebase-admin/firestore';

function adminApp() {
  const projectId = process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID;
  if (!projectId) throw new Error('Firebase project is not configured');

  const existing = getApps().find(app => app.name === 'pixel-admin');
  if (existing) return existing;

  return initializeApp({
    projectId,
    credential: process.env.FIREBASE_SERVICE_ACCOUNT_JSON
      ? cert(JSON.parse(process.env.FIREBASE_SERVICE_ACCOUNT_JSON))
      : applicationDefault(),
  }, 'pixel-admin');
}

export async function requireAdmin(request) {
  const header = request.headers.get('authorization') ?? '';
  if (!/^Bearer \S+$/.test(header)) {
    return { error: 'Authentication required', status: 401 };
  }

  try {
    const token = await getAuth(adminApp()).verifyIdToken(header.slice(7), true);
    if (token.admin !== true) {
      return { error: 'Administrator access required', status: 403 };
    }
    return { uid: token.uid };
  } catch {
    return { error: 'Invalid or expired session', status: 401 };
  }
}

export async function listStudents(pageToken) {
  const auth = getAuth(adminApp());
  const result = await auth.listUsers(100, pageToken || undefined);

  return {
    users: result.users.map(user => ({
      uid: user.uid,
      email: user.email ?? null,
      displayName: user.displayName ?? null,
      createdAt: user.metadata.creationTime,
      lastSignInAt: user.metadata.lastSignInTime ?? null,
      admin: user.customClaims?.admin === true,
    })),
    nextPageToken: result.pageToken ?? null,
  };
}

export async function getStudent(uid) {
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(uid)) {
    throw new Error('Invalid user ID');
  }

  const auth = getAuth(adminApp());
  const user = await auth.getUser(uid);
  const db = getFirestore(adminApp());

  const [progress, papers] = await Promise.all([
    db.collection('users').doc(uid).collection('progress').get(),
    db.collection('users').doc(uid).collection('papers')
      .orderBy('generatedAt', 'desc').limit(100).get(),
  ]);

  return {
    user: {
      uid: user.uid,
      email: user.email ?? null,
      displayName: user.displayName ?? null,
    },
    progress: progress.docs.map(doc => ({
      id: doc.id,
      questionId: doc.data().questionId ?? doc.id,
      marksAwarded: doc.data().marksAwarded,
      maximumMarks: doc.data().maximumMarks,
      firstAttemptedAt: doc.data().firstAttemptedAt?.toDate?.().toISOString() ?? null,
      updatedAt: doc.data().updatedAt?.toDate?.().toISOString() ?? null,
    })),
    papers: papers.docs.map(doc => ({
      id: doc.id,
      module: doc.data().module ?? 'wma11',
      difficulty: doc.data().difficulty,
      totalMarks: doc.data().totalMarks,
      generatedAt: doc.data().generatedAt,
      score: doc.data().score ?? null,
    })),
  };
}

export function adminResponse(data, status = 200) {
  return Response.json(data, {
    status,
    headers: { 'Cache-Control': 'private, no-store' },
  });
}
