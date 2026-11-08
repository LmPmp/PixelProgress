# Accounts and private progress

Pixel Progress uses Firebase Email/Password Authentication and Cloud Firestore (default database, Standard edition). No custom password storage, application server, Cloud Functions, analytics, names, birth dates, schools, public profiles or leaderboards are added. The public question bank works without Firebase configuration. Accounts display an honest unavailable state until configured.

## Activate a real project

1. Create/select your Firebase project in https://console.firebase.google.com/. Register a **Web app**; Analytics is not needed. Copy its `apiKey`, `authDomain`, `projectId` and `appId`.
2. Enable **Authentication → Sign-in method → Email/Password** (not email-link sign-in). In Authentication settings, configure a **required minimum password length of 12** and enable email enumeration protection. The signup form enforces 12 characters too; the managed service is the trusted enforcement layer. Add your production domain and your local development host to Authorized domains. Review the password-reset email sender and template. Use Firebase's default hosted password-action handler: the app sends reset emails, and the Firebase-hosted link lets the student set a new password. Do not point the email action URL at this app's `/reset-password` request form.
3. Create the **default Cloud Firestore database** in production mode; select a region appropriate to your deployment. Do not enable open/test rules.
4. Copy `.env.example` to `.env.local` and fill the four `NEXT_PUBLIC_FIREBASE_*` web configuration values. Set `NEXT_PUBLIC_FIREBASE_USE_EMULATORS=false`. Add the same variables to your hosting build environment. These web identifiers are public by design; authorization comes from Firebase Authentication and Firestore rules. Never put an Admin SDK key in a `NEXT_PUBLIC_*` variable.
5. Install Firebase CLI if needed (`npm install -g firebase-tools`), run `firebase login`, then deploy only the rules:
   ```sh
   firebase deploy --only firestore:rules --project YOUR_PROJECT_ID
   ```
6. Publish trusted maximum marks from the existing bank. This is an explicit setup command, not a change to the question importer. Authenticate the Admin SDK using Application Default Credentials (for example `gcloud auth application-default login` with a project-authorized administrator), then run:
   ```sh
   npm run sync:progress-catalog -- YOUR_PROJECT_ID
   ```
   Alternatively set `GOOGLE_APPLICATION_CREDENTIALS` to an administrator service-account JSON file **outside the repository**. This setup-only credential is never used by the web app. The command upserts `questionCatalog/{questionId}` with the actual maximum mark from `data/website/question-index.json`; it creates no student records. It does not delete retired questions or their saved results. Re-run after approved question-bank changes, before serving new questions. A missing/mismatched catalogue record causes saves to fail closed.
7. Run `npm run build`, deploy with the public environment values, and verify signup, login, logout, reset-email delivery and a saved mark on the real domain. `NEXT_PUBLIC_*` values are embedded at build time, so rebuild after changing them.

No live project is provisioned or connected by committing this code. Real email delivery, authorized domains and production rules/catalogue deployment require the steps above.

## Data and security

Each mark is one document at `users/{firebaseUid}/progress/{stableQuestionId}`:

- `userId`, `questionId`
- `marksAwarded`, `maximumMarks` (integers)
- `firstAttemptedAt`, `updatedAt` (Firestore timestamps)

The save transaction reads the existing document, preserves the first-attempt timestamp and replaces that document. Concurrent first saves retry safely. Server timestamps are required by the rules. No document is created by opening a question, revealing its mark scheme or leaving an input blank; an explicitly submitted zero is a valid attempt. A save confirmation only appears after the transaction succeeds online.

Rules deny every unspecified path. Owners alone can read/list/write/delete their progress. Rules independently check the UID, document/question ID, exact field set, integer marks, trusted catalogue maximum and timestamps. Browser users cannot modify or read the trusted catalogue. Percentages are derived from validated awarded/maximum marks, never stored or accepted from the browser. Security does not rely on hiding buttons or protecting a route.

Authentication uses local persistent sessions, cleared by logout. Firestore uses memory caching, not persistent browser storage. Account changes remount the private progress subscription and clear the previous user's view. Personal marks are fetched only on the client under Firebase rules and are not embedded in server-rendered pages or shared caches. Network/read errors are shown instead of presenting an empty profile as if it were confirmed data.

Saved results retain their original maximum if the bank changes; the pixel shows the submitted result's percentage and marks. Updating that result uses the current trusted maximum. Dashboard counts and grids cover the current unique question bank; retired-question records are retained but excluded from current totals and lists. Primary topic alone assigns a question to an area; secondary tags cannot duplicate pixels. IDs sort lexically for deterministic ordering. Colours use exact integer comparisons (including 25%); displayed percentages are rounded labels only.

Firebase stores the email and manages passwords. Progress has no email copy. Before opening registration to students, publish your privacy/support information and configure your operational retention/deletion process. An administrator can delete a student's `users/{uid}/progress` documents and Firebase Authentication user on request; deleting an Auth user alone does not automatically delete Firestore documents. No public student data is exposed by this implementation.

## Local tests (no production credentials)

Use a current Node LTS compatible with Next.js, Java 21+, and Firebase CLI. The SDK is pinned to Firebase 12, matching `@firebase/rules-unit-testing`'s peer range. `@firebase/app` and `@firebase/app-compat` overrides keep the app registries aligned with that SDK; otherwise npm can hoist incompatible newer peer versions.

```sh
npm ci
npm run test:question-bank
npm run test:progress
npm run test:security
npm run build
```

`test:security` starts isolated Auth and Firestore emulators with project `demo-pixel-progress`, loads the real rules, creates disposable test-only accounts, and shuts down afterward. It tests signup, login, password reset, persistence across fresh clients/logout/login, update-without-duplicate, timestamps, bounds, spoofed maxima/percentage fields, and cross-user/anonymous access denial. The records are fixtures in the emulator only, never demonstration records in the app or production.

For manual browser testing, start:

```sh
firebase emulators:start --only auth,firestore --project demo-pixel-progress
```

In another terminal, publish the real public catalogue locally:

```sh
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 npm run sync:progress-catalog -- demo-pixel-progress
```

Use these temporary local environment values (never on the production domain):

```dotenv
NEXT_PUBLIC_FIREBASE_API_KEY=demo-api-key
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=demo-pixel-progress.firebaseapp.com
NEXT_PUBLIC_FIREBASE_PROJECT_ID=demo-pixel-progress
NEXT_PUBLIC_FIREBASE_APP_ID=demo-app
NEXT_PUBLIC_FIREBASE_USE_EMULATORS=true
```

Run `npm run dev` and open localhost. Create a temporary test account, save 0, 25%, above 25% and full marks, refresh, log out/in, and use the profile links to revisit. Check a second account has no access to the first account's marks. Emulator reset links are printed locally instead of emailed. Emulator mode refuses non-localhost hosts or non-`demo-` projects. Stop emulators and remove temporary variables before rebuilding for real deployment.

Relevant official documentation: [password accounts](https://firebase.google.com/docs/auth/web/password-auth), [session persistence](https://firebase.google.com/docs/auth/web/auth-state-persistence), [password reset emails](https://firebase.google.com/docs/auth/web/manage-users#send_a_password_reset_email), [Firestore rule validation](https://firebase.google.com/docs/firestore/security/rules-conditions), and [emulator security tests](https://firebase.google.com/docs/firestore/security/test-rules-emulator).

## Validation recorded for this implementation

- Passed: 8 existing question-bank/theme tests, 4 existing importer tests, 4 progress logic tests and 5 Firebase emulator authentication/security tests.
- Passed: production build with and without emulator configuration.
- Browser checks passed signup, saving/updating 0/25%/50%/100% marks, no duplicate totals, pixel counts/neutral questions, saved-question links and refresh persistence.
- Browser logout/login verification hit a Firestore emulator connection timeout. The SDK-level logout/login/password-reset persistence test passed, but the remaining browser reconnect and mobile-layout checks are not complete. Recheck these against a configured project before student rollout.
- No live Firebase project, live student records or real reset-email delivery were used.
