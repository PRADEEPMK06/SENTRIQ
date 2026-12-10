import { useState } from "react";
import { changePassword } from "../api/client";

export function ChangePassword() {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");

  return (
    <main className="panel password-panel">
      <h1>Change your initial password</h1>
      <p>Your administrator account must use a new password before continuing.</p>
      <form onSubmit={async (event) => {
        event.preventDefault();
        setMessage("");
        try {
          await changePassword(currentPassword, newPassword);
          location.href = "/";
        } catch {
          setMessage("Password change failed. Confirm the current password and use at least 12 characters.");
        }
      }}>
        <label>Initial password<input type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} required /></label>
        <label>New password<input type="password" autoComplete="new-password" minLength={12} value={newPassword} onChange={(event) => setNewPassword(event.target.value)} required /></label>
        <button type="submit">Update password</button>
      </form>
      {message && <p role="alert">{message}</p>}
    </main>
  );
}
