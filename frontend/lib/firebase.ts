import { getApps, initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";

// These values are public by design: they only say which Firebase project to use.
// The administrator key is a secret and stays on the backend.
const config = {
  apiKey: "AIzaSyBPP0oJjheNEpiWP6dtLUqhIx09E4cbjHY",
  authDomain: "student-learning-test.firebaseapp.com",
  projectId: "student-learning-test",
  appId: "1:289154395155:web:0eeb8257c58adc617ba3e6",
};

/** Call this in the browser only: from an event or an effect. */
export function auth() {
  return getAuth(getApps()[0] ?? initializeApp(config));
}
