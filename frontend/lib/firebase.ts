import { getApp, getApps, initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";

// Keep Firebase configuration in deployment environment variables. These are
// browser-visible client settings, but they should still be restricted to the
// LipiTranslate domains in Google Cloud and must not be committed to Git.
const firebaseConfig = {
  // NEXT_PUBLIC_* is the canonical spelling. Keep the NXT_PUBLIC_* aliases
  // temporarily so deployments that were saved with that dashboard typo can
  // still build while the environment variables are corrected.
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY || process.env.NXT_PUBLIC_FIREBASE_API_KEY || "",
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN || process.env.NXT_PUBLIC_FIREBASE_AUTH_DOMAIN || "",
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID || process.env.NXT_PUBLIC_FIREBASE_PROJECT_ID || "",
};

if (!firebaseConfig.apiKey || !firebaseConfig.authDomain || !firebaseConfig.projectId) {
  throw new Error("Firebase configuration is missing. Set NEXT_PUBLIC_FIREBASE_API_KEY, NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN, and NEXT_PUBLIC_FIREBASE_PROJECT_ID.");
}

const app = getApps().length ? getApp() : initializeApp(firebaseConfig);
export const firebaseAuth = getAuth(app);

