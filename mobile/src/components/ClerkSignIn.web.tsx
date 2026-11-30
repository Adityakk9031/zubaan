import { SignIn } from '@clerk/expo/web';

/**
 * Website (Render): Clerk's own sign-in box. It shows exactly the methods enabled in the Clerk
 * dashboard — phone + code, email + code, Google — and lets new people sign up in the same box.
 */
export function ClerkSignIn() {
  return <SignIn routing="hash" withSignUp />;
}
