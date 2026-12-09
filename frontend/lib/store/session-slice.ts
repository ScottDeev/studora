import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

/** A plain snapshot of the Firebase user (the User object itself isn't serializable, so it stays out of Redux). */
export type SessionUser = {
  uid: string;
  email: string | null;
  displayName: string | null;
  photoURL: string | null;
};

export type SessionState =
  { status: "loading"; user: null } | { status: "signedIn"; user: SessionUser } | { status: "signedOut"; user: null };

const initialState = { status: "loading", user: null } as SessionState;

export const sessionSlice = createSlice({
  name: "session",
  initialState,
  reducers: {
    signedIn: (_state, action: PayloadAction<SessionUser>): SessionState => ({
      status: "signedIn",
      user: action.payload,
    }),
    signedOut: (): SessionState => ({ status: "signedOut", user: null }),
  },
});

export const { signedIn, signedOut } = sessionSlice.actions;

export function toSessionUser(user: SessionUser): SessionUser {
  return { uid: user.uid, email: user.email, displayName: user.displayName, photoURL: user.photoURL };
}
