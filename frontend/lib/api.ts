import type { User } from "firebase/auth";
import { API_URL } from "./config";

export type Account = {
  id: number;
  name: string;
  role: "student" | "faculty" | "admin";
};

/** A problem with a message that is safe to show. Status 0 means there was no answer. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

const NO_ANSWER = "The study server can't be reached. Check your connection and try again.";

/** Ask the backend something as the signed-in person. */
export async function api<T>(user: User, path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    // Firebase renews the token by itself when it is about to expire.
    // The time limit leaves room for a sleeping server to wake up.
    const token = await user.getIdToken();
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${token}`);
    response = await fetch(API_URL + path, {
      ...options,
      headers,
      cache: "no-store",
      signal: options.signal ?? AbortSignal.timeout(90_000),
    });
  } catch (error) {
    const code = (error as { code?: string }).code ?? "";
    // Firebase refuses to renew the token of an account that was switched off or changed
    if (code.startsWith("auth/") && code !== "auth/network-request-failed") {
      throw new ApiError(401, "Sign in again");
    }
    throw new ApiError(0, NO_ANSWER);
  }
  if (response.ok) {
    return response.status === 204 ? (undefined as T) : await response.json();
  }
  const detail = await response.json().then(
    (body) => body?.detail,
    () => null,
  );
  throw new ApiError(
    response.status,
    typeof detail === "string" ? detail : "Something went wrong. Try again.",
  );
}
