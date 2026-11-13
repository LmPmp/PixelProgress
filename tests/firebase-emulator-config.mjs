// Respect Firebase CLI's emulator ports so isolated test runs need not occupy 8080.
function endpoint(value) {
  if (!/^(127\.0\.0\.1|localhost):\d+$/.test(value)) throw new Error('Tests require a localhost emulator.');
  const [host, port] = value.split(':');
  return { host, port: Number(port) };
}
export const firestoreEndpoint = endpoint(process.env.FIRESTORE_EMULATOR_HOST ?? '127.0.0.1:8080');
export const authUrl = `http://${process.env.FIREBASE_AUTH_EMULATOR_HOST ?? '127.0.0.1:9099'}`;
endpoint(authUrl.slice(7));
export const firestoreAddress = `${firestoreEndpoint.host}:${firestoreEndpoint.port}`;
