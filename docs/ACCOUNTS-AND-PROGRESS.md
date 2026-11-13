# Accounts and private progress

Pixel Progress uses Firebase Email/Password and Google Authentication and Cloud Firestore (default database, Standard edition). No custom password storage, application server, Cloud Functions, analytics, names, birth dates, schools, public profiles or leaderboards are added. The public question bank works without Firebase configuration. Account services display a temporary-unavailable message if configuration is missing. Google login uses Firebase’s popup flow, with cancellation and blocked-popup guidance.

## Activate a real project

1. Create/select your Firebase project in https://console.firebase.google.com/. Register a **Web app**; Analytics is not needed. Copy its `apiKey`, `authDomain`, `projectId` and `appId`.
2. Enable **Authentication → Sign-in method → Email/Password** (not email-link sign-in) and **Google**. In Authentication settings, configure a **required minimum password length of 12** and enable email enumeration protection. The signup form enforces 12 characters too; the managed service is the trusted enforcement layer. Add your production domain and your local development host to Authorized domains. Review the password-reset email sender and template. Use Firebase's default hosted password-action handler: the app sends reset emails, and the Firebase-hosted link lets the student set a new password. The app also supports `/reset-password?mode=resetPassword&oobCode=…` as a custom reset handler. It verifies the code before accepting a new password, and handles invalid, expired and already-used codes. The existing Firebase-hosted handler remains the default; no template change is required.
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
   Alternatively set `GOOGLE_APPLICATION_CREDENTIALS` to an administrator service-account JSON file **outside the repository**. This setup-only credential is never used by the web app. The command upserts `questionCatalog/{questionId}` with the actual maximum mark from both published indexes: `data/website/question-index.json` (IGCSE) and `data/website/p1-question-index.json` (IAL Pure 1); it creates no student records. It does not delete retired questions or their saved results. Re-run after approved question-bank changes, before serving new questions. A missing/mismatched catalogue record causes saves to fail closed. Add `--dry-run` to validate and print the catalogue without connecting to Firebase.
7. Run `npm run build`, deploy with the public environment values, and verify signup, login, logout, reset-email delivery and a saved mark on the real domain. `NEXT_PUBLIC_*` values are embedded at build time, so rebuild after changing them.

The existing project `pixel-progress-40c78` is connected through local `.env.local`. On 8 November 2026 the owner-only rules were deployed with Firebase CLI, and all 726 catalogue maxima were published and read back using the existing CLI administrator login. Email/Password and Google providers were verified enabled. Authorized domains currently include `localhost`, `pixel-progress-40c78.firebaseapp.com`, and `pixel-progress-40c78.web.app`. Add the actual website hostname before deploying on another domain, and provide the public environment variables at build time. No project or database was recreated.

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

## Activation validation (8 November 2026)

- Passed: 8 question-bank/theme tests, 4 importer tests, 4 progress tests, and 5 Firebase emulator authentication/security tests. The authentication test now also exercises Google credentials, independent Google-account progress, cross-account denial and Google logout/login persistence.
- Passed: lint and production build using the real `.env.local` (emulators disabled).
- Passed browser checks: signup; marks at 0%, 25%, 50% and 100%; matching pixel colours and counts; question revisits; refresh and logout/login persistence; desktop and mobile layouts; topic selection, next question and mark scheme. Production-build browser checks confirmed real Firebase initialization, active login/Google controls and logged-out practice.
- Production rules retain owner-only access, trusted maximum-mark validation, exact fields, integer bounds and server timestamps. The catalogue remains inaccessible to browser clients.
- Passed Google popup browser check against the emulator: button opens the provider selector, selecting the synthetic Google account signs in and redirects to the profile.
- Real Google consent and password-reset email delivery require a human check; emulator credentials do not prove external OAuth consent or email delivery.

Google implementation reference: [Firebase Google sign-in](https://firebase.google.com/docs/auth/web/google-signin).

## My Account and password management

`/account` waits for authentication, then shows the signed-in user's display name, email, friendly provider names and available creation date. Signed-out visitors are redirected to `/login?next=%2Faccount`; both login methods and signup preserve this allowlisted destination. No UID is rendered. Name changes use Firebase `updateProfile` on the current authenticated user only; names are optional, trimmed and limited to 80 characters by the UI. No Firestore profile records are added.

Email/Password users can request a reset email from My Account; Google-only users see no password controls. Linked Google/password accounts display both methods and retain reset access. Sign out is on My Account. The header shows Home, Choose a Topic, My Progress and My Account for signed-in users, and Home, Choose a Topic and Log in for guests. Mobile navigation occupies its own wrapping row with 44px link targets.

Forgot password is directly below the login password field. Public reset requests use the same success message for existing and unknown addresses. The completion form uses Firebase `verifyPasswordResetCode` and `confirmPasswordReset`, requires matching passwords, and offers a fresh request link for invalid/expired codes. It ignores external continue URLs and uses the configured Firebase project, never a caller-supplied API key. The emailed code authorizes password reset; a signed-in session is deliberately not required. Real email delivery still requires an inbox check.

Official references: [Firebase profile and password management](https://firebase.google.com/docs/auth/web/manage-users), [Firebase email action handlers](https://firebase.google.com/docs/auth/custom-email-handler).

Validation for account management: lint, production build, all 21 existing automated tests (including expanded authentication coverage), and browser checks passed. Browser coverage includes signed-out `/account` redirects and return URLs, Google and Email/Password account details, name edits and refresh persistence, provider-specific reset controls, reset requests, password mismatch, successful completion, rejected reused/invalid links, login with the new password, sign out and navigation at 320/390/800/1440px. Firebase project settings, Firestore rules, question data and progress logic were not changed for this account-management addition.
