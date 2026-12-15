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

export const firebaseConfigError =
  !firebaseConfig.apiKey || !firebaseConfig.authDomain || !firebaseConfig.projectId
    ? "Firebase sign-in is not configured on this deployment. Please contact support."
    : "";

// Keep the module loadable during a deployment that is missing its public
// Firebase variables. EnterpriseAccess displays firebaseConfigError instead
// of crashing the entire page; a configured deployment uses the real values.
const runtimeConfig = {
  apiKey: firebaseConfig.apiKey || "not-configured",
  authDomain: firebaseConfig.authDomain || "not-configured.firebaseapp.com",
  projectId: firebaseConfig.projectId || "not-configured",
};

const app = getApps().length ? getApp() : initializeApp(runtimeConfig);
export const firebaseAuth = getAuth(app);

